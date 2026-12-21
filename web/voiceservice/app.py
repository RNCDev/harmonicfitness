"""The voice service: the hosted site's private machine on Fly (fly.voice.toml, Dockerfile.voice), which speaks the
stock local coaches with Phonon and runs the take check, so the site's worker needs neither model.

It answers the engine's own client (tools/voiceclient.py), in its wire format:
    POST /render, Authorization: Bearer <HARMONICFITNESS_VOICE_TOKEN>
    {"coach": slug, "slow": float, "check": bool, "key": str (optional),
     "clips": [{"text": str, "seed": int, "cues": str (optional)}]}
    -> {"runtime": str, "busy_s": float, "clips": [{"text", "seed", "pcm_b64", "verdict", "speech_s"}]}
    GET /healthz -> {"ok": bool, "runtime": str, "problems": [str]}, a 503 while ok is false

Each clip is spoken and checked as a local build does it: the first take with its seed, then render.best_take (the
take check's own loop, up to render.CHECK_TAKES takes, the best one kept), its verdict exactly what check_one caches.
A coach is named by its stock folder (coaches/<slug>/), never a path, and only a shipped local coach speaks. The
model loads at the first request and stays for the machine's life, with one voice per coach (a different pace
replaces it); one batch renders at a time, its clips SPEAKERS at once on as many Phonon models, each heard by one of
HEARERS recognizers while the next is spoken (the Fly bench, 2026-12-20, on a performance-4x: a 30-minute workout's
245 clips in 267 s, against 530 s one clip at a time on the performance-2x, with the same take check results). Each
clip is still spoken and checked by render.best_take, as one at a time; only how many run at once changed. Phonon runs
on one thread a stream (RAYON_NUM_THREADS, set here before it loads): streams sharing the processor's threads ran
slower than one alone. `key` is the client's clip key for the coach (personas.clip_key, the hash of
its voice file and pace): a key that isn't this machine's is a 409, so no clip is cached under a voice it wasn't
spoken in; a request without one (an older client) is spoken as before. A batch whose client has gone (it timed out
and may be sending it again) is skipped if it hasn't started, and stops between clips if it has, so its retry doesn't
queue behind a render nobody will read. A clip's `cues` is its coaching, sent when the line carries a story
(render.clip_cues): the take check hears a story's numbers for clarity, never as cues; without it, every cue word counts.

The token is compared in constant time and never logged; a missing or wrong one is a 401 before anything in the
request is read. A refusal is a 4xx, so the client never sends it twice (a 422, a line that came out empty, names the line: the
client passes it on as the script's to fix); a 5xx (the model wouldn't load) is tried once
more. At its start the service checks its ptts and model files against the pins (engines.pinned_problems): while
any is off, /healthz says ok false and /render answers 503, so no clip is cached under a key it doesn't match.

Run: uvicorn voiceservice.app:create_app --factory, from web/ (as webapp runs). Named voiceservice, never `voice`,
which would shadow tools/voice.py for any `import voice` made from web/. HARMONICFITNESS_VOICE_URL must not be set
here: this machine is the voice service.
"""
import base64
import asyncio
import concurrent.futures
import hmac
import json
import math
import os
import queue
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

os.environ.setdefault("RAYON_NUM_THREADS", "1")   # read once, when Phonon first loads: one thread a speech stream

from webapp import enginelib, log

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TOKEN_VAR = "HARMONICFITNESS_VOICE_TOKEN"

(clipcache, engines, errors, net, paths, personas, render, verify, voiceclient, voices) = enginelib.modules(
    ROOT, "clipcache", "engines", "errors", "net", "paths", "personas", "render", "verify", "voiceclient", "voices")

BATCH, MAX_CHARS = voiceclient.BATCH, voiceclient.MAX_CHARS   # the client's limits are the service's
MAX_BODY = 256 * 1024   # bytes a request may run: a full batch of the longest lines, every character escaped, fits
SLOW_RANGE = (0.0, 2.0)  # what a coach's [local] slow may be
SLOW_DIGITS = 3          # a pace is told apart to this many decimals when a loaded voice is reused
GONE_POLL = 1.0          # seconds between looks at whether a batch's client is still there
GONE = 499               # the status a batch whose client left is answered with (nobody reads it)
SPEAKERS = 2             # Phonon models speaking a batch's clips at once (performance-4x, 4 CPUs: fly.voice.toml)
HEARERS = 2              # take-check recognizers hearing them at once, each on CHECK_THREADS
CHECK_THREADS = 1


@dataclass(frozen=True)
class Settings:
    token: str
    pins: Optional[Callable[[], list]] = None   # what's off against the pins; engines.pinned_problems unless a test says

    @classmethod
    def from_env(cls):
        return cls(token=(os.environ.get(TOKEN_VAR) or "").strip())


class Refused(Exception):
    def __init__(self, status, why):
        super().__init__(why)
        self.status, self.why = status, why


def _json(raw):
    """A request's JSON, or Refused(400): nesting too deep to parse (a RecursionError) is a bad request, not a 500
    the client would send again."""
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "the request isn't JSON") from None


def _authorized(settings, header):
    """Whether `header` carries the service's token: compared in constant time, and never with no token set."""
    if not settings.token:
        return False
    return hmac.compare_digest((header or "").encode("utf-8"), f"Bearer {settings.token}".encode("utf-8"))


async def _body(request):
    """The request's bytes, at most MAX_BODY of them (a 413 past that)."""
    size = request.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_BODY:
        raise Refused(413, "the request is too long")
    chunks, total = [], 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_BODY:
            raise Refused(413, "the request is too long")
        chunks.append(chunk)
    return b"".join(chunks)


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _request(raw, coaches):
    """(slug, slow, check, key or None, [(text, seed, cues or None)]) from a request's bytes, or Refused naming what
    doesn't fit."""
    req = _json(raw)
    if not isinstance(req, dict):
        raise Refused(400, "the request isn't an object")
    slug = req.get("coach")
    if not isinstance(slug, str) or slug not in coaches:   # an exact stock folder name: never a path or an alias
        raise Refused(404, "not a shipped local coach")
    slow = req.get("slow", voices.SLOW)
    if not _number(slow) or not SLOW_RANGE[0] <= slow <= SLOW_RANGE[1]:
        raise Refused(400, "slow isn't a coach's pace")
    check = req.get("check", True)
    if not isinstance(check, bool):
        raise Refused(400, "check isn't true or false")
    key = req.get("key")
    if key is not None and not isinstance(key, str):
        raise Refused(400, "key isn't a clip key")
    clips = req.get("clips")
    if not isinstance(clips, list) or not clips:
        raise Refused(400, "no clips")
    if len(clips) > BATCH:
        raise Refused(413, f"over {BATCH} clips")
    out = []
    for clip in clips:
        text = clip.get("text") if isinstance(clip, dict) else None
        seed = clip.get("seed") if isinstance(clip, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise Refused(400, "a clip with no line")
        if len(text) > MAX_CHARS:
            raise Refused(413, f"a line over {MAX_CHARS} characters")
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2 ** 31:
            raise Refused(400, "a clip with no seed")
        cues = clip.get("cues")
        if cues is not None and (not isinstance(cues, str) or len(cues) > len(text)):
            raise Refused(400, "a clip's cues aren't part of its line")
        out.append((text, seed, cues))
    return slug, float(slow), check, key, out


class _Pool:
    """Loaded engines handed out one caller at a time: `call(*args)` waits for a free one and runs it. `gone`, once set,
    stops a call before it starts (Refused(GONE)), so a batch whose client left speaks or hears nothing more."""

    def __init__(self, items, gone=None):
        self.free, self.gone = queue.Queue(), gone
        for item in items:
            self.free.put(item)

    def __call__(self, *args):
        item = self.free.get()
        try:
            if self.gone is not None and self.gone.is_set():
                raise Refused(GONE, "the client left")
            return item(*args)
        finally:
            self.free.put(item)


class Voices:
    """The loaded models and recognizers, kept for the machine's life, and one batch at a time through them."""

    def __init__(self, coaches):
        self.coaches = coaches
        self.lock = threading.Lock()
        self.loaded = [{} for _ in range(SPEAKERS)]   # each speech stream's Phonon model (engines.speaker's `loaded`)
        self.says = {}     # slug -> (its pace, rounded, [say per stream]): one voice per coach, replaced at another pace
        self.hears = []    # the recognizers, once loaded
        self.warming = set()          # slugs a warm is loading or waiting to load
        self.warming_lock = threading.Lock()

    def voice(self, slug, slow):
        """The coach's voice dict as a local build takes it, at `slow`: spoken here, never sent on."""
        return dict(personas.voice_for(self.coaches[slug], "local"), backend="phonon", slow=slow)

    def key(self, slug):
        """The coach's clip key here (personas.clip_key): the client keys its cache on the same."""
        return personas.clip_key(self.coaches[slug])[0]

    def _say(self, slug, slow, voice=None):
        """The coach's loaded voice at `slow` on every stream, loaded now when it isn't (under the lock). Loaded one
        after another: engines.speaker quiets stdout while it loads, which two loads at once would leave quieted."""
        pace = round(slow, SLOW_DIGITS)
        got = self.says.get(slug)
        if got is None or got[0] != pace:
            voice = voice or self.voice(slug, slow)
            got = self.says[slug] = (pace, [engines.speaker(voice, loaded=loaded) for loaded in self.loaded])
        return got[1]

    def _hear(self):
        """The recognizers, loaded now when they aren't (under the lock)."""
        if not self.hears:
            self.hears = [engines.listener(threads=CHECK_THREADS) for _ in range(HEARERS)]
        return self.hears

    def ready(self, slug, slow):
        """Whether a warm would load nothing: the coach's voice at `slow` and the recognizers are loaded."""
        got = self.says.get(slug)
        return bool(self.hears) and got is not None and got[0] == round(slow, SLOW_DIGITS)

    def start_warm(self, slug, slow):
        """Whether a warm for `slug` should start: not when it would load nothing, nor while one for it is pending."""
        with self.warming_lock:
            if slug in self.warming or self.ready(slug, slow):
                return False
            self.warming.add(slug)
            return True

    def warm(self, slug, slow):
        """Load the models, this coach's voice at `slow` and the recognizers before the first batch, so a recording
        doesn't wait for them (a cold first batch took about 38 s of loading). Under the render's lock: a batch that
        comes in meanwhile waits for the load it would have done itself."""
        try:
            with self.lock:
                started = time.monotonic()
                self._say(slug, slow)
                self._hear()
            log.event(f"voice: warmed {slug} in {time.monotonic() - started:.1f}s")
        finally:
            with self.warming_lock:
                self.warming.discard(slug)

    def render(self, slug, slow, check, todo, gone=None):
        """The batch's answer. `gone`, a threading.Event set once the client has left, is looked at before the
        batch starts and before each take is spoken or heard: once set, nothing more is (Refused(GONE))."""
        with self.lock:
            started = time.monotonic()
            voice = self.voice(slug, slow)
            if gone is not None and gone.is_set():
                raise Refused(GONE, "the client left before the batch started")
            say = _Pool(self._say(slug, slow, voice), gone)
            hear = _Pool(self._hear(), gone) if check else None
            rate = voices.pace(voice)[0]
            stop = threading.Event()   # set at the first clip that fails: the clips not started yet aren't

            def one(text, seed, cues):
                if stop.is_set():
                    return None
                pcm = say(text, seed)
                if len(pcm) < clipcache.MIN_BYTES:
                    words = " ".join(text.split()[:6])
                    raise Refused(422, f'a line came out empty ("{words}..."): reword it')
                verdict = None
                if check:
                    predicted = voices.clip_seconds(text, voice, rate)
                    verdict, pcm, _, _ = render.best_take(voice, text, seed, pcm, hear(pcm), say, hear, predicted,
                                                          cues)
                    seed = verdict["seed"]
                return {"text": text, "seed": seed, "pcm_b64": base64.b64encode(pcm).decode("ascii"),
                        "verdict": verdict, "speech_s": round(len(pcm) / 2 / engines.SR, 3)}

            # SPEAKERS + HEARERS workers, so the streams speak while the recognizers hear the takes before
            with concurrent.futures.ThreadPoolExecutor(SPEAKERS + (HEARERS if check else 0)) as pool:
                futures = [pool.submit(one, *clip) for clip in todo]
                concurrent.futures.wait(futures, return_when=concurrent.futures.FIRST_EXCEPTION)
                stop.set()
                failed = [f for f in futures if f.done() and f.exception() is not None]
            if failed:
                clips_done = sum(1 for f in futures if f.done() and f.exception() is None and f.result())
                if any(isinstance(f.exception(), Refused) and f.exception().status == GONE for f in failed):
                    log.event(f"voice: client left: stopped after {clips_done} of {len(todo)} clip(s)")
                raise failed[0].exception()
            clips = [f.result() for f in futures]
            busy = time.monotonic() - started
        log.event(f"voice: rendered {len(clips)} clip(s) in {busy:.1f}s")
        # The pinned runtime: the service won't render unless its ptts is the pin (pinned_problems), so this is the
        # string the client keys its cache on.
        return {"runtime": engines.runtime(dict(voice, backend="remote")), "busy_s": round(busy, 3), "clips": clips}


async def _watch(request, gone):
    """Set `gone` once `request`'s client has disconnected, looking every GONE_POLL seconds until cancelled."""
    while not gone.is_set():
        if await request.is_disconnected():
            gone.set()
            return
        await asyncio.sleep(GONE_POLL)


def _local_coaches():
    """{slug: persona} for the shipped local coaches, by their folder names."""
    out = {}
    for p in personas.load_all(paths.SHIPPED):
        try:
            if p.shipped and not p.is_web and p.kind == "local" and p.has_voice:
                out[p.slug] = p
        except errors.PROBLEMS:   # a coach file the tools can't read speaks nothing
            continue
    return out


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or Settings.from_env()
    problems = list((settings.pins or engines.pinned_problems)())   # checked once, at the start
    if not settings.token:
        problems.append(f"{TOKEN_VAR} isn't set: every request is refused")
    runtime = engines.runtime({"backend": "phonon"})
    state = Voices(_local_coaches())
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(log.Failures, prefix="voice")   # never a traceback, nor a line it was given, in a 500
    app.add_middleware(log.RequestIds)   # the engine sends "job-<id>": a batch's lines name the job that sent it

    @app.get("/healthz")
    def healthz():   # a 503 while anything is off, so Fly's check marks the machine unhealthy
        return JSONResponse({"ok": not problems, "runtime": runtime, "problems": problems},
                            status_code=503 if problems else 200)

    @app.post("/warm", status_code=202)
    async def warm(request: Request):
        """Load what the coach's first batch needs, in the background, and answer at once: the site sends it as the
        writers start, so the machine is warm by the time the script is ready. It renders nothing and bills nothing
        beyond the machine's seconds; a second one while the first loads waits on the same lock and does nothing."""
        if not _authorized(settings, request.headers.get("authorization")):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if problems:
            return JSONResponse({"error": "the voice service isn't at the pinned runtime"}, status_code=503)
        try:
            req = _json(await _body(request))
        except Refused as e:
            return JSONResponse({"error": e.why}, status_code=e.status)
        slug = req.get("coach") if isinstance(req, dict) else None
        slow = req.get("slow", voices.SLOW) if isinstance(req, dict) else None
        if not isinstance(slug, str) or slug not in state.coaches:
            return JSONResponse({"error": "not a shipped local coach"}, status_code=404)
        if not _number(slow) or not SLOW_RANGE[0] <= slow <= SLOW_RANGE[1]:
            return JSONResponse({"error": "slow isn't a coach's pace"}, status_code=400)

        if not state.start_warm(slug, float(slow)):   # loaded already, or a warm for it is on its way
            return JSONResponse({"warming": slug}, status_code=202)

        def load():
            try:
                state.warm(slug, float(slow))
            except errors.PROBLEMS as e:   # the first batch loads it again and says why it can't
                log.failure("warm failed", e, prefix="voice")   # its type and frames: never a line it was given
        threading.Thread(target=load, daemon=True).start()
        return JSONResponse({"warming": slug}, status_code=202)

    @app.post("/render")
    async def render_batch(request: Request):
        if not _authorized(settings, request.headers.get("authorization")):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if problems:
            return JSONResponse({"error": "the voice service isn't at the pinned runtime"}, status_code=503)
        gone = threading.Event()   # set once the client has left: the batch stops between clips
        watcher = None
        try:
            slug, slow, check, key, todo = _request(await _body(request), state.coaches)
            if key is not None and key != state.key(slug):   # clips the client would cache under another voice
                raise Refused(409, "the coach's voice here isn't the one the client keys its cache on: deploy both "
                                   "at the same version")
            if await request.is_disconnected():   # it timed out waiting, and may be sending this batch again
                raise Refused(GONE, "the client left before the batch started")
            watcher = asyncio.create_task(_watch(request, gone))
            answer = await run_in_threadpool(state.render, slug, slow, check, todo, gone)
        except Refused as e:
            if e.status == GONE:
                log.event(f"voice: batch skipped: {e.why}")
            return JSONResponse({"error": e.why}, status_code=e.status)
        except errors.PROBLEMS as e:   # the model wouldn't load, or a line wouldn't speak: worth one more try
            log.failure("render failed", e, prefix="voice")
            return JSONResponse({"error": "the voice couldn't render that batch"}, status_code=500)
        finally:
            if watcher is not None:
                watcher.cancel()
        return Response(json.dumps(answer).encode("utf-8"), media_type="application/json")

    return app
