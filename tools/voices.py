"""Voices: how long a coach will speak, the local model it renders with, and its download.

A local coach (tools/personas.py) is one of the eight shipped in coaches/, speaking from its Phonon voice file; a
voice here is that coach on one engine, as the dict render.py takes.

Phonon and the cloud voices decide a clip's length as they speak, so the prediction is the voice's
measured rate (weighted characters per second, recorded by each render into the coach's pace.json, one entry
per engine and model) applied to the text. It is an estimate, typically within a few percent over a whole
segment; render.py absorbs the difference in the next segments' spare time. A shipped coach's pace.json comes
measured, from its sample and two drafts' lines (tools/coachmaker/sample.py); a coach no render has measured yet is seeded from the other coaches' rates. The
character weights are vendored in char_weight.py. Each render also records this computer's render speed.
"""
import hashlib
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402
from char_weight import weight  # noqa: E402,F401  (re-exported for render.py)
import locks  # noqa: E402
import paths  # noqa: E402
from paths import show  # noqa: E402

# Phonon 31M (Gradium's ptts runtime): the local voice. A coach speaks from a voice file (voice.safetensors, one
# speaker_wavs tensor, made once by the maintainer from the catalog voice in [local] voice_id), so no clip is
# cloned at build time. The voice files belong to this model and its voices catalog.
PHONON_VERSION = "0.10.0"
PHONON_REPO = "gradium/phonon-31m-en"
PHONON_REVISION = "8f7a37c94a4c58b04c8287300c53f11d2e208eae"
PHONON_QUANT = "q8"
PHONON_VOICES = ("gradium/phonon-voices", "da6c9ec0d47be8df5c87c730a3aa97187f3229c3")
# What a second of the voice service's machine time costs (Fly performance-4x, taken as twice the performance-2x list
# price of 2026-11-29, house default): a remote render's usd_estimate is its reported busy seconds times this.
VOICE_USD_PER_SECOND = 2 * 0.0917 / 3600
# Seconds of the voice service's machine time a second of speech takes, the take check and its retakes included (Fly
# bench, 2026-12-20, on the performance-4x, its batches as the client sends them; house default): what a recording is
# offered at before its busy time is known (tools/cost.py).
VOICE_BUSY_SHARE = 0.21
SLOW = 0.4      # the default [local] slow: how much slower than its natural pace a coach speaks
# Where each voice family's countdown words come from (counts.words_pcm): "recorded", the coach's own cues/ clips, or
# "spoken", one take of "Three, two, one, go." split into its words. By a voice dict's engine; a family not listed, and
# a voice with no cues/, is spoken. PROVISIONAL, picked by measurement: the maintainer picks by ear.
# Phonon: recorded, as it needs no engine call or split (all eight coaches have every word) and its words came out more
# evenly loud; spoken words started a little more evenly. OpenRouter (the site's Qwen voice) has no recorded counts.
COUNT_SOURCE = {"phonon": "recorded", "openrouter": "spoken"}
# The local model each engine renders with, pinned to the revision tested; part of every pace and clip key.
LOCAL_MODELS = {"phonon": (PHONON_REPO, PHONON_REVISION)}
# The model's folder as ptts loads it: these files at the pinned revision, fetched by download() through net with
# no login, into a plain folder in models/, so a render loads it from disk and never asks Hugging Face. Every file
# is checked against its SHA-256 at the pin, as fetched and again by each download() (setup), which fetches a
# damaged one afresh.
PHONON_DIR = os.path.join(paths.MODELS, "phonon-31m-en")
PHONON_FILES = {"config.json": "b5d0f88353638370d94035b7d73d7d6577c0554d78f8d7ecfd40490aae39ae85",
                "model.q8.gguf": "a7d9aad2cd6dc66473f24a08bc6d2939030ef4d751ef82349361fbef3272dbae",
                "tokenizer.json": "691a00068fa7b989f2f3e5ae5daa2d1a5bb319f2d5360deafcfb19a8bb6e7936",
                "default-voice.safetensors": "dc537478eaadc1a5257fcda2e3501ab81e14c111a5d95a5838f350db2afd0f1a"}
# The speech recognizer that checks each local take (tools/verify.py): Parakeet TDT 0.6B v3 through ONNX, on
# the processor, the same on every computer. Kept as a plain folder in models/, since
# onnxruntime won't load weights through the Hugging Face cache's links.
# The int8 export of 2026-12-16 (onnx-asr 0.13): on 42 lines of a real script, spoken by two coaches on two
# runtimes, it caught all 18 takes that dropped a cue word and flagged none of 168 good ones, as the full-size
# export did, in 1.3 GB at its peak against 2.8 and a 0.67 GB download against 2.5 (2026-12-19). Every file is
# pinned by its SHA-256 as well as the commit: the repo's history was rewritten once (2026-12-16) and an old
# commit vanished, so a file is known by what it holds.
CHECK_MODEL = ("istupakov/parakeet-tdt-0.6b-v3-onnx", "12905fe4f1766394867ef901b8ef4673a1f4fe2b")
CHECK_QUANT = "int8"
# onnxruntime's int8 matmul saturates on an x86 processor with AVX2 and no VNNI (Fly's voice machine): there the
# checker heard "Strofstorm of." for a clean opening and failed 69 of the bench's 168 good takes (80% word errors,
# 2026-12-20). This option has it multiply exactly on x86 (u8u8): 0 of 168 and all 18 dropped cues caught, 0.74%
# word errors, 5% slower; on Apple Silicon it changes nothing. Read only by engines.listener, and part of the
# verdicts' key (verify.checker_id).
CHECK_SESSION = {"session.x64quantprecision": "1"}
CHECK_FILES = {
    "config.json": "eaab520009b972fb278a2ecdadb80661031aac7d14cda8b23b6a89eefe1ddd1c",
    "vocab.txt": "d58544679ea4bc6ac563d1f545eb7d474bd6cfa467f0a6e2c1dc1c7d37e3c35d",
    "nemo128.onnx": "52a876971ab68a567d3654ae5790234601146ca2808381204e00fdc5b99a3c07",
    "encoder-model.int8.onnx": "e8d4ad9e39f32d3fa75d7b688bd125fb9e4e471f84ef633254d8407982c80642",
    "decoder_joint-model.int8.onnx": "f47653b884df8e3ff8fb8153140398c2e3cbc76ef90d1265e2051041e6822c2c",
}
CHECK_DIR = os.path.join(paths.MODELS, "parakeet-tdt-0.6b-v3-onnx-int8")
# Held by download() for its whole run (setup fetches Phonon first, then the checker), so a build that needs the
# checker meanwhile waits for that download rather than fetching the same files a second time alongside it.
CHECK_LOCK = os.path.join(paths.MODELS, ".take-checker.lock")
# The line a web service's voice design speaks (tools/audition.py's auditions, tools/coachmake.py's make).
DESIGN_LINE = ("Okay, set your feet. Chest up, elbows in, and press. Good. Stay with it, two more. "
               "Breathe out as you drive. That's the pace we want.")
SIZES_GB = {PHONON_REPO: 0.07, CHECK_MODEL[0]: 0.7}   # download sizes, for the message
EDGE = 0.08              # render.py trims engine silence to 40 ms at each end
MIN_MEASURED = 30.0      # seconds of rendered speech before a voice's rate counts as measured
DEFAULT_PACE = 14.5      # weighted chars/s for a new voice when no voice has been measured yet
# A web voice reads its 35-second sample slower than it reads a script: Coach Freya's three renders on 2026-11-02
# spoke 8 to 16 percent faster than her sample, and every MP3 on record had come in short of plan. An estimate is
# read this much faster, which brought those renders' predicted length to within 1.5 points of the real one.
SAMPLE_FAST = 1.08
# The seconds of speech a voice's measured rate remembers before a new render is folded in: older renders count
# for no more than this, so the rate follows how the voice reads today's scripts. A designed web coach's all-time rate was
# 13.45 weighted chars/s while its six renders on 2026-11-02 each ran 4 to 13 percent faster, so the lint planned
# their speech too slow and five of six came in shorter than predicted.
PACE_MEMORY = 600.0


def _stderr(line):
    """Where a pace-file warning goes unless a caller passes its own `warn`."""
    print(line, file=sys.stderr)


def _recorded(path=None, strict=False, warn=_stderr):
    """Every voice's recorded speech, from the pace file. A missing file is empty. A file
    that won't parse is never silently treated as empty when it's about to be written
    (strict): it's set aside as voice-pace.json.corrupt-<time> and the tool stops, so one
    bad write can't erase every voice's measurements. Read only (not strict), it's treated as
    empty, and `warn` says so."""
    path = path or paths.PACE_FILE
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
        return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        if not strict:
            warn(f"Warning: couldn't read {show(path)} ({e}); treating every voice as unmeasured.")
            return {}
        bad = f"{path}.corrupt-{time.strftime('%Y%m%d%H%M%S')}"
        os.replace(path, bad)
        raise errors.ContextError(f"{show(path)} was damaged ({e}), so it was moved to {show(bad)} rather than "
                         "overwritten. Fix it by hand and move it back, or delete it and render the "
                         "smoke test with each voice to measure them again.")


def check_pace_file(path=None):
    """Stop now, not after a long render, if the pace file can't be read (render.py calls this first)."""
    _recorded(path, strict=True)


_locked = locks.file_lock   # held while the pace file is read, changed and written


def _rate_key(v):
    return f"{v['key']}|{v['engine']}|{v['model']}"   # the model differs by backend, so each is measured


def speed_key(v):
    """This computer and what it renders on, for the render speed (pace travels; speed doesn't). The computer
    is a short hash of its name, so pace.json (backed up) never holds the hostname."""
    import platform
    computer = hashlib.sha256((platform.node() or "this computer").encode("utf-8")).hexdigest()[:8]
    return f"{computer}|{v.get('device') or v.get('backend') or 'phonon'}"


def _write_rates(path, data):
    import fileio
    fileio.write_json(path, data)


def _seed_file(v):
    """A stock coach's shipped pace.json: a local coach's v["pace_seed"], or beside a ready-made stock web coach
    (OpenRouter's, which ship made); None for any other coach."""
    if v.get("pace_seed"):
        return v["pace_seed"]
    folder = v.get("persona_dir")
    if v.get("backend") == "cloud" and folder and \
            os.path.dirname(os.path.abspath(folder)) == os.path.abspath(paths.SHIPPED):
        return os.path.join(folder, "pace.json")
    return None


def _with_seed(v, path, data):
    """A stock coach's pace before this computer's first render: its entry from the shipped pace.json
    (_seed_file), added to what `path` (where its renders record) holds for the other voices."""
    seed = _seed_file(v)
    if seed and seed != path and path == v.get("pace_file") and _rate_key(v) not in data:
        rec = _recorded(seed).get(_rate_key(v))
        if rec:
            data = dict(data, **{_rate_key(v): dict(rec)})
    return data


def record_rate(v, weight, seconds, path=None, render_seconds=None):
    """Fold a render's measured speech into the voice's rate (called by render.py), and with
    render_seconds, this computer's render speed (seconds of rendering per second of speech).
    The coach's own pace.json when the voice names one. Locked, and written to a temporary
    file then renamed, so it's never half-written. A record that is only an estimate (a web coach's
    approved sample) is replaced by the first real measurement, not added to."""
    path = path or v.get("pace_file") or paths.PACE_FILE
    with _locked(path):
        data = _with_seed(v, path, _recorded(path, strict=True))
        rec = data.get(_rate_key(v))
        if not rec or rec.get("estimate"):
            rec = {"weight": 0.0, "seconds": 0.0}
        elif rec.get("seconds", 0.0) > PACE_MEMORY:   # the past keeps its rate, at PACE_MEMORY seconds' weight
            share = PACE_MEMORY / rec["seconds"]
            rec["weight"], rec["seconds"] = rec["weight"] * share, PACE_MEMORY
        rec["name"] = v["name"]
        rec["weight"] += weight
        rec["seconds"] += seconds
        if render_seconds and seconds > 0:
            rec.setdefault("speed", {})[speed_key(v)] = round(render_seconds / seconds, 3)
        data[_rate_key(v)] = rec
        _write_rates(path, data)


def record_estimate(v, weight, seconds, path=None):
    """A web coach's starting pace, from its approved sample: `weight` (char_weight units) over the sample's
    trimmed `seconds`. pace() uses it, unmeasured, until the first real render replaces it."""
    path = path or v.get("pace_file") or paths.PACE_FILE
    with _locked(path):
        data = _recorded(path, strict=True)
        data[_rate_key(v)] = {"name": v["name"], "weight": weight, "seconds": seconds, "estimate": True}
        _write_rates(path, data)


def forget_pace(path, key):
    """Drop every record of voice identity `key` (any engine or model) from pace file `path`: a re-voiced
    coach's old voice. Returns how many went."""
    if not os.path.exists(path):
        return 0
    with _locked(path):
        data = _recorded(path, strict=True)
        gone = [k for k in data if k.startswith(f"{key}|")]
        for k in gone:
            del data[k]
        if gone:
            _write_rates(path, data)
    return len(gone)


def seed_pace(data):
    """A starting rate for a voice no render has measured: the median of the measured
    rates on file (entries with enough speech behind them), else DEFAULT_PACE. The
    reference clip's own rate is not used: for Chatterbox Coach it was 10.3 chars/s
    against a measured 14.6."""
    rates = [r["weight"] / r["seconds"] for r in data.values()
             if isinstance(r, dict) and r.get("weight") and not r.get("estimate")
             and ((r.get("seconds") or 0) > MIN_MEASURED or r.get("shipped"))]
    return statistics.median(rates) if rates else DEFAULT_PACE


def _every_coach_measured():
    """Every coach's measured entries, merged, for seeding a coach not measured yet."""
    out = {}
    for folder in (paths.SHIPPED, paths.PERSONAS):   # this computer's copy of a shipped coach's pace wins
        if os.path.isdir(folder):
            for slug in sorted(os.listdir(folder)):
                pace_file = os.path.join(folder, slug, "pace.json")
                if os.path.exists(pace_file):
                    out.update({f"{slug}|{k}": r for k, r in _recorded(pace_file).items()})
    return out


BEAT_MEMORY = 120         # count pieces a voice's measured beat remembers; older builds weigh as this many
BEAT_RANGE = (0.3, 1.5)   # seconds a piece: a measured beat outside this is a bad measurement, not a voice


def record_beat(v, pieces, seconds, path=None):
    """Fold a build's counts said in words ("Three, two, one, go." is four pieces) into the voice's measured
    seconds a piece (render.py calls this, from the cached clips the build lays out), so the lint times a count
    as this voice says it: Fish said that count in 2.1 s where the one-second beat predicted 4 (2026-11-03), and
    every timed set rendered 2 to 3 s quieter than linted."""
    if pieces <= 0 or seconds <= 0:
        return
    path = path or v.get("pace_file") or paths.PACE_FILE
    with _locked(path):
        data = _with_seed(v, path, _recorded(path, strict=True))
        rec = data.get(_rate_key(v))
        if not rec:
            return   # measured with the voice's pace, never before it
        old = rec.get("beat") or {}
        n, s = float(old.get("pieces", 0.0)), float(old.get("seconds", 0.0))
        if n > BEAT_MEMORY:
            s, n = s * BEAT_MEMORY / n, BEAT_MEMORY
        rec["beat"] = {"pieces": round(n + pieces, 3), "seconds": round(s + seconds, 3)}
        data[_rate_key(v)] = rec
        _write_rates(path, data)


def beat(v, path=None):
    """The voice's measured seconds for one piece of a count said in words, or None until a build has measured
    it (the lint then keeps draft.BEAT)."""
    path = path or v.get("pace_file")
    rec = _with_seed(v, path, _recorded(path)).get(_rate_key(v)) or {}
    b = rec.get("beat") or {}
    if not b.get("pieces"):
        return None
    secs = b["seconds"] / b["pieces"]
    return secs if BEAT_RANGE[0] <= secs <= BEAT_RANGE[1] else None


def pace(v, path=None):
    """Weighted characters per second: the voice's speaking rate, and whether it's measured.
    A coach's comes from its own pace.json, seeded from the other coaches until measured."""
    path = path or v.get("pace_file")
    data = _with_seed(v, path, _recorded(path))
    rec = data.get(_rate_key(v))
    if rec and rec.get("estimate") and rec.get("seconds"):
        return rec["weight"] / rec["seconds"] * SAMPLE_FAST, False
    if rec and (rec.get("seconds", 0) > MIN_MEASURED or rec.get("shipped")):   # a shipped coach comes measured
        return rec["weight"] / rec["seconds"], True
    return seed_pace(_every_coach_measured() if v.get("pace_file") else data), False


def speed(v, path=None):
    """This computer's measured render speed for the voice (seconds per second of speech), or None."""
    path = path or v.get("pace_file")
    rec = _with_seed(v, path, _recorded(path)).get(_rate_key(v)) or {}
    return (rec.get("speed") or {}).get(speed_key(v))


def clip_seconds(text, v, rate=None):
    """Predicted length of one clip of `text`, including its trimmed edges. Pass `rate`
    (from pace()) when predicting many clips, so the pace file is read once."""
    return weight(text) / (rate if rate is not None else pace(v)[0]) + EDGE


def phonon_present():
    """Whether every file of the local voice's model is in models/."""
    return all(os.path.exists(os.path.join(PHONON_DIR, f)) for f in PHONON_FILES)


def phonon_damaged():
    """The local voice's model files that are missing from models/ or aren't their pinned SHA-256."""
    return [name for name, sha256 in PHONON_FILES.items()
            if not os.path.exists(os.path.join(PHONON_DIR, name)) or _sha256(os.path.join(PHONON_DIR, name)) != sha256]


def checker_present():
    """Whether every file of the take checker is in models/."""
    return all(os.path.exists(os.path.join(CHECK_DIR, f)) for f in CHECK_FILES)


def checker_damaged():
    """The take checker's files that are missing from models/ or aren't their pinned SHA-256."""
    return [name for name, sha256 in CHECK_FILES.items()
            if not os.path.exists(os.path.join(CHECK_DIR, name)) or _sha256(os.path.join(CHECK_DIR, name)) != sha256]


def checker_downloading():
    """Whether another process is fetching the models now (download(), from setup in the background): its
    lock is held. A lock left by a process that ended is free, so this never holds a build back for good."""
    if not os.path.exists(CHECK_LOCK):
        return False
    with open(CHECK_LOCK, "a", encoding="utf-8") as f:
        if not locks.acquire(f, block=False):
            return True
        locks.release(f)
    return False


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _fetch_pinned(label, repo, revision, files, folder):
    """`files` ({name: SHA-256}) of `repo` at `revision` into `folder`; a file already there is fetched again only if
    its SHA-256 isn't the pinned one (damaged), and each is streamed to disk whole (fileio.atomic_stream), hashed as
    it comes, so a torn or altered download never counts as present."""
    import urllib.request
    import fileio
    import net
    told = False
    for name, sha256 in files.items():
        dest = os.path.join(folder, name)
        if os.path.exists(dest) and _sha256(dest) == sha256:
            continue
        if not told:
            print(f"{label} ({repo}, about {SIZES_GB[repo]} GB)", flush=True)
            told = True
        url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}"
        h = hashlib.sha256()

        def chunks(r):
            for block in iter(lambda: r.read(1 << 20), b""):
                h.update(block)
                yield block
            if h.hexdigest() != sha256:   # raised inside the write: the part file is removed, nothing replaced
                raise errors.EngineError(f"{url} doesn't match the SHA-256 pinned for it in tools/voices.py.")
        # through net, a redirect only to another web address (Hugging Face serves weights from its CDN), sent with
        # no Authorization header, so a login saved on this computer is never read or sent
        with net.opener("web").open(urllib.request.Request(url), timeout=120) as r:
            fileio.atomic_stream(dest, chunks(r))


def _fetch_phonon():
    _fetch_pinned("Phonon", PHONON_REPO, PHONON_REVISION, PHONON_FILES, PHONON_DIR)


def download(checker=True):
    """Fetch the local voice's model files, then (with `checker`) the take checker, at their pinned revisions, into
    models/, with no login sent. Files already there aren't fetched again, unless one is damaged (its SHA-256 isn't
    the pin's). One download at a time (CHECK_LOCK): a build that needs either waits for this one to finish, and every take is checked."""
    os.makedirs(paths.MODELS, exist_ok=True)
    with open(CHECK_LOCK, "a", encoding="utf-8") as lock:   # one download at a time, and builds know it's running
        locks.acquire(lock)
        try:
            _download(checker)
        finally:
            locks.release(lock)


def _download(checker):
    """download()'s work, under its lock: every file of both checked against its pin, a missing or damaged one
    fetched, with no login sent."""
    _fetch_phonon()
    if checker:
        _fetch_pinned("The take checker", CHECK_MODEL[0], CHECK_MODEL[1], CHECK_FILES, CHECK_DIR)
