"""The voice service: the hosted site's private machine on Fly (fly.voice.toml, Dockerfile.voice), which speaks the
stock local coaches with Phonon and runs the take check, so the site's worker needs neither model.

It answers the engine's own client (tools/voiceclient.py), in its wire format:
    POST /render, Authorization: Bearer <HARMONICFITNESS_VOICE_TOKEN>
    {"coach": slug, "slow": float, "check": bool, "clips": [{"text": str, "seed": int}]}
    -> {"runtime": str, "busy_s": float, "clips": [{"text", "seed", "pcm_b64", "verdict", "speech_s"}]}
    GET /healthz -> {"ok": bool, "runtime": str, "problems": [str]}, a 503 while ok is false

Each clip is spoken and checked as a local build does it: the first take with its seed, then render.best_take (the
take check's own loop, up to render.CHECK_TAKES takes, the best one kept), its verdict exactly what check_one caches.
A coach is named by its stock folder (coaches/<slug>/), never a path, and only a shipped local coach speaks. The
model loads at the first request and stays for the machine's life; one batch renders at a time.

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
import hmac
import json
import logging
import math
import os
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from webapp import enginelib

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TOKEN_VAR = "HARMONICFITNESS_VOICE_TOKEN"

(clipcache, engines, errors, net, paths, personas, render, verify, voiceclient, voices) = enginelib.modules(
    ROOT, "clipcache", "engines", "errors", "net", "paths", "personas", "render", "verify", "voiceclient", "voices")

BATCH, MAX_CHARS = voiceclient.BATCH, voiceclient.MAX_CHARS   # the client's limits are the service's
MAX_BODY = 256 * 1024   # bytes a request may run: a full batch of the longest lines, every character escaped, fits
SLOW_RANGE = (0.0, 2.0)  # what a coach's [local] slow may be
log = logging.getLogger("harmonicfitness.voice")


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
    """(slug, slow, check, [(text, seed)]) from a request's bytes, or Refused naming what doesn't fit."""
    try:
        req = json.loads(raw)
    except ValueError:
        raise Refused(400, "the request isn't JSON") from None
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
        out.append((text, seed))
    return slug, float(slow), check, out


class Voices:
    """The loaded model and recognizer, kept for the machine's life, and one batch at a time through them."""

    def __init__(self, coaches):
        self.coaches = coaches
        self.lock = threading.Lock()
        self.loaded = {}   # the Phonon model, once loaded (engines.speaker's `loaded`)
        self.says = {}     # (slug, slow) -> say, each a voice added to that one model
        self.hear = None

    def voice(self, slug, slow):
        """The coach's voice dict as a local build takes it, at `slow`: spoken here, never sent on."""
        return dict(personas.voice_for(self.coaches[slug], "local"), backend="phonon", slow=slow)

    def warm(self, slug, slow):
        """Load the model, this coach's voice at `slow` and the recognizer before the first batch, so a recording
        doesn't wait for them (a cold first batch took about 38 s of loading). Under the render's lock: a batch that
        comes in meanwhile waits for the load it would have done itself."""
        with self.lock:
            started = time.monotonic()
            if (slug, slow) not in self.says:
                self.says[(slug, slow)] = engines.speaker(self.voice(slug, slow), loaded=self.loaded)
            if self.hear is None:
                self.hear = engines.listener()
        log.info("warmed %s in %.1fs", slug, time.monotonic() - started)

    def render(self, slug, slow, check, todo):
        with self.lock:
            started = time.monotonic()
            voice = self.voice(slug, slow)
            say = self.says.get((slug, slow))
            if say is None:
                say = self.says[(slug, slow)] = engines.speaker(voice, loaded=self.loaded)
            if check and self.hear is None:
                self.hear = engines.listener()
            rate = voices.pace(voice)[0]
            clips = []
            for text, seed in todo:
                pcm = say(text, seed)
                if len(pcm) < clipcache.MIN_BYTES:
                    words = " ".join(text.split()[:6])
                    raise Refused(422, f'a line came out empty ("{words}..."): reword it')
                verdict = None
                if check:
                    predicted = voices.clip_seconds(text, voice, rate)
                    verdict, pcm, _, _ = render.best_take(voice, text, seed, pcm, self.hear(pcm), say, self.hear,
                                                          predicted)
                    seed = verdict["seed"]
                clips.append({"text": text, "seed": seed, "pcm_b64": base64.b64encode(pcm).decode("ascii"),
                              "verdict": verdict, "speech_s": round(len(pcm) / 2 / engines.SR, 3)})
            busy = time.monotonic() - started
        log.info("rendered %d clip(s) in %.1fs", len(clips), busy)
        # The pinned runtime: the service won't render unless its ptts is the pin (pinned_problems), so this is the
        # string the client keys its cache on.
        return {"runtime": engines.runtime(dict(voice, backend="remote")), "busy_s": round(busy, 3), "clips": clips}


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
            req = json.loads(await _body(request))
        except Refused as e:
            return JSONResponse({"error": e.why}, status_code=e.status)
        except ValueError:
            return JSONResponse({"error": "the request isn't JSON"}, status_code=400)
        slug = req.get("coach") if isinstance(req, dict) else None
        slow = req.get("slow", voices.SLOW) if isinstance(req, dict) else None
        if not isinstance(slug, str) or slug not in state.coaches:
            return JSONResponse({"error": "not a shipped local coach"}, status_code=404)
        if not _number(slow) or not SLOW_RANGE[0] <= slow <= SLOW_RANGE[1]:
            return JSONResponse({"error": "slow isn't a coach's pace"}, status_code=400)

        def load():
            try:
                state.warm(slug, slow)
            except errors.PROBLEMS as e:   # the first batch loads it again and says why it can't
                log.error("warm failed: %s", e)
        threading.Thread(target=load, daemon=True).start()
        return JSONResponse({"warming": slug}, status_code=202)

    @app.post("/render")
    async def render_batch(request: Request):
        if not _authorized(settings, request.headers.get("authorization")):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if problems:
            return JSONResponse({"error": "the voice service isn't at the pinned runtime"}, status_code=503)
        try:
            slug, slow, check, todo = _request(await _body(request), state.coaches)
            answer = await run_in_threadpool(state.render, slug, slow, check, todo)
        except Refused as e:
            return JSONResponse({"error": e.why}, status_code=e.status)
        except errors.PROBLEMS as e:   # the model wouldn't load, or a line wouldn't speak: worth one more try
            log.error("render failed: %s", e)
            return JSONResponse({"error": "the voice couldn't render that batch"}, status_code=500)
        return Response(json.dumps(answer).encode("utf-8"), media_type="application/json")

    return app
