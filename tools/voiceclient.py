"""A stock local coach spoken by the voice service (HARMONICFITNESS_VOICE_URL) instead of this computer's engine: the
site's private machine on Fly, which runs Phonon and the take check and sleeps between recordings.

render.run hands over the clips it still needs; they go in batches (BATCH clips at most, each line at most MAX_CHARS,
and a batch closes before its predicted speech passes BATCH_SECONDS, so no one request runs long), each answered with every clip's PCM and the take check's verdict, which land in the clip cache exactly where the local
path leaves them (clipcache.cache_path, clipcache.check_path). Assembly, loudness and the encode stay here.

The wire format, which the voice service answers:
    POST {VOICE_URL}/render, Authorization: Bearer <HARMONICFITNESS_VOICE_TOKEN>
    {"coach": slug, "slow": float, "check": bool, "key": str, "clips": [{"text": str, "seed": int}]}
    -> {"runtime": str, "busy_s": float, "clips": [{"text", "seed", "pcm_b64", "verdict": {...}, "speech_s"}]}

A batch that finds the service cold, or loses it mid-answer (a dropped connection, a timeout, a 5xx), is sent once
more, after RETRY_WAIT seconds: its compute isn't billed by the clip. A second failure, a refused token, any other
answer, or a redirect stops the render with a VoiceServiceError (an EngineError, exit 1, whose message the web app
reads as "isn't answering"); the batches already answered stay cached, so a rerun sends only the rest. A 422 is the
one refusal that is the script's, not the service's (a line that came out empty): it stops the render with a
RenderStopped carrying the service's reason, which the web app passes on as it is, so the line is reworded rather than
the listener told to try later. `key` is the voice's clip key (personas.clip_key), which the clips are cached under:
the service refuses a key that isn't its own voice's with a 409, a VoiceServiceError that caches nothing, and is never
asked to echo it (a service older than the key ignores it).
"""
import base64
import binascii
import contextlib
import http.client
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clipcache  # noqa: E402
import engines  # noqa: E402
import errors  # noqa: E402
import fileio  # noqa: E402
import net  # noqa: E402
import paths  # noqa: E402
import verify  # noqa: E402
import voices  # noqa: E402

TOKEN_VAR = "HARMONICFITNESS_VOICE_TOKEN"
BATCH = 24                     # clips a request carries at most
MAX_CHARS = 600                # characters a line may run, as the service takes it
BATCH_SECONDS = 120            # predicted seconds of speech a batch closes before (voices.clip_seconds); a longer line goes alone
# Seconds a request may wait on the service: a cold start (about 38 s of model loading, measured on Fly 2026-11-29),
# then a batch of at most BATCH_SECONDS of speech at about 0.33 s a second with the take check (some 40 s), a few
# lines taking up to four takes, and a batch waiting behind another recording's on the service's lock, with room to
# spare. Fly's proxy holds a silent request longer than this (fly.voice.toml, idle_timeout). The site's shortest
# recording limit (webapp agent.tools.BUILD_TIMEOUT, 900 s) holds a short workout's batches and one batch tried twice
# (2 x TIMEOUT + RETRY_WAIT), so a service that stops answering fails the build here, with its failed line written,
# before the site kills it. A service that answered slowly all along and then dropped a late batch can still meet the
# site's limit first.
TIMEOUT = 240
RETRY_WAIT = 3                 # seconds before a batch is sent the second time: a machine starting gets a moment
ANSWER_LIMIT = 256 * 1024 * 1024   # bytes an answer may run: a batch of long lines, base64'd, is well under it
REASON_LIMIT = 4096            # bytes of a refusal's body read for its reason
TRIES = 2                      # a batch is sent once more after a dropped connection or a 5xx, never again

# what a request's failure can be that a second try may fix: the machine starting, or stopped mid-batch
_DROPPED = (urllib.error.URLError, ConnectionError, TimeoutError, socket.timeout, http.client.HTTPException)


def _token():
    token = (os.environ.get(TOKEN_VAR) or "").strip()
    if not token:
        raise errors.VoiceServiceError(f"its address is set (HARMONICFITNESS_VOICE_URL) but its token isn't: set "
                                       f"{TOKEN_VAR}. Nothing was sent.")
    if not all(33 <= ord(ch) < 127 for ch in token):
        raise errors.VoiceServiceError(f"{TOKEN_VAR} holds a character a token can't (a space or a stray symbol): "
                                       "set it again. Nothing was sent.")
    return token


def _url():
    url = paths.VOICE_URL
    if not url:
        raise errors.VoiceServiceError("none is set (HARMONICFITNESS_VOICE_URL), so a remote voice can't speak.")
    if not net.allowed_base(url, voice_url=url):
        raise errors.VoiceServiceError("HARMONICFITNESS_VOICE_URL must be https, this computer, or plain http on "
                                       "Fly's private network (a host ending in .flycast or .internal). Nothing was "
                                       "sent.")
    return url.rstrip("/")


def _send(url, token, body):
    """The service's answer to one batch, as bytes: sent once more after a dropped connection or a 5xx."""
    data = json.dumps(body).encode("utf-8")
    for attempt in range(1, TRIES + 1):
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        job = os.environ.get("HARMONICFITNESS_JOB_ID", "")
        if job.isdigit():   # the site's job, so the voice service's lines can be read beside the worker's
            headers["X-Request-ID"] = f"job-{job}"
        req = urllib.request.Request(f"{url}/render", data=data, method="POST", headers=headers)
        again = attempt < TRIES
        try:
            with net.opener("never").open(req, timeout=TIMEOUT) as resp:
                return net.read_capped(resp, ANSWER_LIMIT)
        except net.Redirected as e:   # never followed: the token goes nowhere else
            raise errors.VoiceServiceError(f"it answered with a redirect (HTTP {e.status}), which isn't followed. "
                                           "Check HARMONICFITNESS_VOICE_URL.") from None
        except net.TooLarge as e:
            raise errors.VoiceServiceError(f"its answer was too long ({e}).") from None
        except urllib.error.HTTPError as e:
            why = _reason(e) if e.code in (409, 422) else None
            with contextlib.suppress(Exception):
                e.close()
            if e.code >= 500 and again:
                print(f"  the voice service answered HTTP {e.code}; sending that batch once more", flush=True)
                time.sleep(RETRY_WAIT)
                continue
            if e.code == 422:   # the script's to fix, not the service down: never "try again later"
                raise errors.RenderStopped(f"The voice couldn't speak a line ({why or 'no reason given'}). Reword it "
                                           "and rerun; the clips already rendered are cached.") from None
            if e.code == 409:   # its voice file or pace isn't the one this engine keys its cache on
                raise errors.VoiceServiceError(f"its coach's voice isn't the one this engine caches under (HTTP 409: "
                                               f"{why or 'a different voice key'}). Deploy both at the same version; "
                                               "nothing from that batch was cached.") from None
            if e.code in (401, 403):
                raise errors.VoiceServiceError(f"it refused its token (HTTP {e.code}): check {TOKEN_VAR} on both "
                                               "apps. Nothing was rendered.") from None
            raise errors.VoiceServiceError(f"it answered HTTP {e.code}" + (" twice" if e.code >= 500 else "") + ".") from None
        except _DROPPED as e:
            if again:
                print(f"  the voice service didn't answer ({type(e).__name__}); sending that batch once more",
                      flush=True)
                time.sleep(RETRY_WAIT)
                continue
            raise errors.VoiceServiceError(f"it didn't answer twice ({type(e).__name__}): it may be starting or "
                                           "down. The clips already rendered are cached; rerun to send the rest.") \
                from None
    raise AssertionError("unreachable")   # every try returns, continues or raises


def _reason(e):
    """The service's `error` from a refusal's JSON body, as one short printable line, or None."""
    try:
        got = json.loads(e.read(REASON_LIMIT)).get("error")
    except Exception:   # noqa: BLE001 - a body that isn't the service's JSON gives no reason
        return None
    if not isinstance(got, str):
        return None
    text = " ".join("".join(ch if ch.isprintable() else " " for ch in got).split())
    return text[:300] or None


def _batches(voice, todo):
    """`todo` in order, as the batches it's sent in: each at most BATCH clips, and closed before its predicted speech
    would pass BATCH_SECONDS (a line predicted longer than that goes alone)."""
    rate = voices.pace(voice)[0]
    out, batch, secs = [], [], 0.0
    for item in todo:
        clip = voices.clip_seconds(item[0], voice, rate)
        if batch and (len(batch) >= BATCH or secs + clip > BATCH_SECONDS):
            out.append(batch)
            batch, secs = [], 0.0
        batch.append(item)
        secs += clip
    if batch:
        out.append(batch)
    return out


def _bad(why):
    return errors.VoiceServiceError(f"its answer doesn't fit what was asked ({why}); nothing from that batch was "
                                    "cached.")


def _clips(voice, batch, raw, check):
    """[(text, pcm, verdict or None)] from the service's answer to `batch`, and its busy seconds: every clip checked
    before any is cached, so an answer that doesn't fit caches nothing."""
    try:
        answer = json.loads(raw)
    except ValueError:
        raise _bad("not JSON") from None
    if not isinstance(answer, dict):
        raise _bad("not an object")
    if answer.get("runtime") != engines.runtime(voice):   # its clips would be cached under another voice's key
        raise errors.VoiceServiceError(f"it speaks with {str(answer.get('runtime'))[:80]!r}, not the pinned "
                                       f"{engines.runtime(voice)!r}; nothing was cached. Deploy it at this engine's "
                                       "version.")
    busy = answer.get("busy_s")
    if isinstance(busy, bool) or not isinstance(busy, (int, float)) or busy < 0:
        raise _bad("no busy_s")
    got = answer.get("clips")
    if not isinstance(got, list) or len(got) != len(batch):
        raise _bad(f"{len(got) if isinstance(got, list) else 'no'} clips for {len(batch)}")
    checker = verify.checker_id()
    out = []
    for (text, _), clip in zip(batch, got):
        if not isinstance(clip, dict) or clip.get("text") != text:
            raise _bad("a clip for another line")
        seed = clip.get("seed")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise _bad("a clip with no seed")
        try:
            pcm = base64.b64decode(clip.get("pcm_b64") or "", validate=True)
        except (binascii.Error, TypeError, ValueError):
            raise _bad("audio that isn't base64") from None
        if len(pcm) % 2 or len(pcm) < clipcache.MIN_BYTES:
            raise _bad("a clip too short to be a take")
        verdict = None
        if check:
            verdict = clip.get("verdict")
            if not isinstance(verdict, dict) or not isinstance(verdict.get("ok"), bool) \
                    or not isinstance(verdict.get("missed_cues"), list) \
                    or not all(isinstance(c, str) for c in verdict["missed_cues"]) \
                    or not isinstance(verdict.get("heard"), str) or not isinstance(verdict.get("problems"), list):
                raise _bad("a clip with no verdict")   # the take check's summary reads every one of these
            if verdict.get("checker") != checker:
                raise errors.VoiceServiceError("its take check isn't this engine's (its checker differs): deploy it at "
                                               "this engine's version. Nothing from that batch was cached.")
            takes = verdict.get("takes", 1)
            if isinstance(takes, bool) or not isinstance(takes, int) or takes < 1:
                raise _bad("a verdict with no count of takes")
            verdict = dict(verdict, seed=seed, takes=takes)
        out.append((text, pcm, verdict))
    return out, float(busy)


WARM_TIMEOUT = 20   # the service answers a warm at once, once its machine is up (about 2 s stopped, over Flycast)


def warm(voice):
    """Ask the voice service to load `voice` (a stock local coach whose backend is "remote") and the take checker now,
    so the first batch of the recording that follows doesn't wait about 38 s for them. Sent once, never retried; True
    when the service took it. Renders nothing, so nothing is billed but the machine's seconds, which the recording
    would spend anyway."""
    url, token = _url(), _token()
    slow = float(voices.SLOW if voice.get("slow") is None else voice["slow"])
    req = urllib.request.Request(f"{url}/warm", data=json.dumps({"coach": voice["persona"], "slow": slow}).encode(),
                                 method="POST", headers={"Content-Type": "application/json",
                                                         "Authorization": f"Bearer {token}"})
    try:
        with net.opener("never").open(req, timeout=WARM_TIMEOUT) as resp:
            return resp.status == 202
    except (urllib.error.HTTPError, net.Redirected) + _DROPPED:
        return False


def render(voice, todo, cache_path, check=True, tally=None, cues=None):
    """Have the voice service speak `todo` ([(text, seed)]) as `voice` (a stock local coach whose backend is
    "remote"), and cache each clip, with its take check's verdict when `check`, under `cache_path`. Returns
    {"busy_s": the service's machine seconds, "speech_s": seconds of speech cached, "retakes": lines that took more
    than one take}. `tally["busy_s"]`, when given, grows by each batch's machine seconds as it's answered, so a render
    that stops partway still has what the answered batches took (a batch that never answered reports none).
    `cues` ({line: its coaching}, render.clip_cues) goes with each line that carries a story, so the service's take
    check hears a story's numbers for clarity, never as cues; an older service ignores it (the build's own summary
    reads its verdicts the same way)."""
    cues = cues or {}
    long = [t for t, _ in todo if len(t) > MAX_CHARS]
    if long:
        raise errors.RenderStopped(f"A paragraph runs {len(long[0])} characters, over the voice service's {MAX_CHARS} "
                                   f"a line: split \"{' '.join(long[0].split()[:6])}...\" and rerun. Nothing was sent.")
    url, token = _url(), _token()
    slow = float(voices.SLOW if voice.get("slow") is None else voice["slow"])
    busy_s = speech_s = 0.0
    retakes = done = 0
    for batch in _batches(voice, todo):
        started = time.time()
        raw = _send(url, token, {"coach": voice["persona"], "slow": slow, "check": bool(check), "key": voice["key"],
                                 "clips": [dict({"text": t, "seed": s}, **({"cues": cues[t]} if t in cues else {}))
                                           for t, s in batch]})
        clips, busy = _clips(voice, batch, raw, check)
        secs = 0.0
        for text, pcm, verdict in clips:
            clipcache.write(cache_path(text), pcm)
            where = clipcache.check_path(cache_path, text)
            if verdict is not None:
                fileio.atomic_write(where, json.dumps(verdict) + "\n")
                retakes += verdict["takes"] > 1
            else:   # a new take hasn't been checked
                with contextlib.suppress(FileNotFoundError):
                    os.remove(where)
            secs += len(pcm) / 2 / engines.SR
        busy_s += busy
        if tally is not None:
            tally["busy_s"] = tally.get("busy_s", 0.0) + busy
        speech_s += secs
        done += len(batch)
        print(f"  [{done}/{len(todo)}] {secs:5.1f}s audio, {busy:5.1f}s on the voice service "
              f"({time.time() - started:4.1f}s here)", flush=True)
    return {"busy_s": busy_s, "speech_s": speech_s, "retakes": retakes}
