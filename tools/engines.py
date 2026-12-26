"""The voice engine: load a coach's voice and speak a line with it.

Everything that depends on another library's internals lives here, so an upgrade breaks in one place: Gradium's
ptts runtime (Phonon 31M, in Rust, no PyTorch), and the take check's recognizer (onnx_asr). render.py calls
speaker(), listener(), runtime() and release(), and nothing else touches ptts or onnx_asr.

Phonon loads from a folder on disk (voices.PHONON_DIR, which voices.download() fills at the pinned revision with
no login sent), never from an hf:// address, so a saved Hugging Face login, expired or not, plays no part in a
render. A coach speaks from its own voice file (voice.safetensors), registered under its [local] voice_id.
"""
import contextlib
import io
import os
import sys
import warnings

# The engines warn about their own dependencies; in a render log that buried the lines that matter.
os.environ.setdefault("TQDM_DISABLE", "1")
for _message in ("pkg_resources is deprecated",):
    warnings.filterwarnings("ignore", message=_message)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402
import voices  # noqa: E402

SR = 24000                     # the engine's output rate, in samples per second
TRIM_DB = -40.0                # engine silence below this level is trimmed from each clip's ends
TRIM_KEEP = 0.04               # seconds of it kept at each end


def _version(package):
    """The installed version of `package`, or None where it isn't installed (tests, CI)."""
    try:
        from importlib.metadata import PackageNotFoundError, version
        return version(package)
    except (ImportError, PackageNotFoundError):
        return None
    except Exception:   # an odd install shouldn't stop a lint or a cache lookup
        return None


def runtime(voice):
    """What speaks the voice, with versions, for the clip cache key and the build record."""
    if voice.get("backend") == "cloud":
        return f"{voice['service']} {voice['model']}"
    revision = voice.get("revision") or voices.PHONON_REVISION
    slow = voices.SLOW if voice.get("slow") is None else voice["slow"]
    # A remote voice (the voice service) speaks with the pinned ptts, which it checks at its start: its clips are
    # keyed on the pin, never on what this computer has installed (nothing, on the site's worker), so they're the
    # clips a pinned local install would cache.
    version = voices.PHONON_VERSION if voice.get("backend") == "remote" else _version("ptts")
    return (f"ptts {version} {voice.get('model') or voices.PHONON_REPO}@{revision[:7]} "
            f"{voice.get('quant') or voices.PHONON_QUANT} slow={slow}")


def trim(a):
    """Cut the engine's lead-in and tail silence, keeping a short natural edge."""
    import numpy as np
    loud = np.flatnonzero(np.abs(a) > 10 ** (TRIM_DB / 20))
    if not len(loud):
        return a
    keep = int(TRIM_KEEP * SR)
    return a[max(loud[0] - keep, 0):loud[-1] + keep]


def pcm16(a):
    """Float samples to 16-bit mono PCM, as they are."""
    import numpy as np
    return (np.clip(np.asarray(a, dtype=np.float32).reshape(-1), -1.0, 1.0) * 32767).astype("<i2").tobytes()


def to_pcm(a):
    """Float samples to 16-bit mono PCM, with the engine's edge silence trimmed."""
    import numpy as np
    return pcm16(trim(np.asarray(a, dtype=np.float32).reshape(-1)))


def speaker(voice, trimmed=True, loaded=None):
    """Load the coach's voice and return say(text, seed) -> 16-bit mono PCM at SR, its edge silence trimmed
    unless `trimmed` is False (the coach tools judge untrimmed takes). `loaded`, a dict the caller keeps, holds the
    model once it's loaded, so the next coach's voice joins that model rather than loading another (the voice
    service, which speaks every coach from one)."""
    if voice.get("backend") == "cloud":
        import cloud
        return cloud.speaker(voice)
    if voice.get("backend") == "remote":
        raise errors.EngineError(f"{voice['name']} speaks through the voice service here (HARMONICFITNESS_VOICE_URL), "
                                 "which renders a whole build: rendering ahead and retakes on this computer are off.")
    try:
        import ptts
    except ImportError as e:
        raise errors.EngineError("The local voice (Phonon) isn't installed in this environment yet: "
                                 "./harmonicfitness setup --local installs it (if it's running now, wait for it to "
                                 "finish).") from e
    found = _version("ptts")
    if found and found != voices.PHONON_VERSION:
        raise errors.EngineError(f"ptts {found} is installed; the coaches' voice files are made for "
                                 f"{voices.PHONON_VERSION}. Run ./harmonicfitness setup to restore the locked version.")
    if not voices.phonon_present():   # fetched here, or, while setup is fetching it, waited for (download's lock)
        try:
            voices.download(checker=False)
        except Exception as e:
            raise load_error("Phonon", voices.PHONON_REPO, e, "./harmonicfitness setup downloads it ahead of time") from e
    voice_id = voice["voice_id"]
    quant = voice.get("quant") or voices.PHONON_QUANT
    tts = (loaded or {}).get(("phonon", quant))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if tts is None:
                tts = ptts.TTS(voices.PHONON_DIR, lang="en", quant=quant)
            tts.add_voice(voice_id, voice["voice_file"])
    except Exception as e:
        raise load_error("Phonon", voices.PHONON_DIR, e, "./harmonicfitness setup downloads it ahead of time") from e
    if tts.sample_rate != SR:
        raise errors.EngineError(f"Phonon returned {tts.sample_rate} Hz audio; expected {SR}")
    if loaded is not None:
        loaded[("phonon", quant)] = tts
    slow = float(voices.SLOW if voice.get("slow") is None else voice["slow"])
    finish = to_pcm if trimmed else pcm16

    def say(text, seed):
        tts.set_conditions({"duration_delta": slow})
        return finish(tts.synth(text, voice=voice_id, seed=seed))
    return say


def pinned_problems():
    """What keeps this computer from speaking exactly as the pins say, as short phrases (none: it does): ptts not
    at voices.PHONON_VERSION, a Phonon or take-checker file missing or not its pinned SHA-256. The voice
    service checks this once at its start and refuses to render while any holds."""
    found = _version("ptts")
    out = [] if found == voices.PHONON_VERSION else [f"ptts is {found or 'not installed'}, pinned {voices.PHONON_VERSION}"]
    out += [f"Phonon's {name} is missing or not its pinned SHA-256" for name in voices.phonon_damaged()]
    if _version("onnx-asr") is None:
        out.append("the take checker (onnx-asr) isn't installed")
    out += [f"the take checker's {name} is missing or not its pinned SHA-256" for name in voices.checker_damaged()]
    return out


def network_error(e):
    """Whether `e` (or what caused it) is a download that couldn't reach Hugging Face."""
    import socket
    import urllib.error
    while e is not None:
        if isinstance(e, (ConnectionError, TimeoutError, socket.timeout, socket.gaierror, urllib.error.URLError)):
            return True
        if type(e).__module__.startswith(("requests", "urllib3", "httpx")) or type(e).__name__ in (
                "HfHubHTTPError", "LocalEntryNotFoundError", "OfflineModeIsEnabled"):
            return True
        e = e.__cause__ or e.__context__
    return False


def load_error(what, where, e, fix):
    """An EngineError for a model that wouldn't load: the network's advice only when it was the network, and
    otherwise what actually went wrong (out of memory, a damaged file, a library that changed), by name."""
    if network_error(e):
        return errors.EngineError(f"Couldn't load {what} ({where}): {e}. Check the network and rerun; {fix}.")
    if isinstance(e, MemoryError) or "out of memory" in str(e).lower():
        return errors.EngineError(f"Couldn't load {what}: this computer ran out of memory. Close other apps and "
                                  "rerun.")
    return errors.EngineError(f"Couldn't load {what} ({where}): {type(e).__name__}: {e}. If its files are "
                              f"damaged, ./harmonicfitness setup fetches them again; {fix}.")


def can_listen():
    """Whether the take checker is installed here, so listener() loads it without a download."""
    return _version("onnx-asr") is not None and voices.checker_present()


def listener(threads=None):
    """Load the speech recognizer that checks local takes (voices.CHECK_MODEL, Parakeet through ONNX, on the
    processor, int8) and return hear(pcm) -> the words it heard in 16-bit mono PCM at SR. `threads`, when given, is
    how many processor threads it works on (the voice service runs two recognizers side by side, each on one); it
    changes how fast it hears, not what, so it isn't part of verify.checker_id (the Fly bench, 2026-12-20: the same
    verdicts on every line either way)."""
    import numpy as np
    try:
        import onnx_asr
    except ImportError as e:
        raise errors.EngineError("The take checker isn't installed in this environment: run ./harmonicfitness setup, or "
                         "build with --no-check.") from e
    if not voices.checker_present():   # fetched here, or, while setup is fetching it, waited for (download's lock)
        try:
            voices.download()
        except Exception as e:
            raise errors.EngineError(f"Couldn't fetch the take checker ({voices.CHECK_MODEL[0]}): {e}. Check the network "
                             "and rerun (./harmonicfitness setup downloads it ahead of time), or build with --no-check.")
    try:
        import onnxruntime
        options = onnxruntime.SessionOptions()
        for k, v in voices.CHECK_SESSION.items():   # exact int8 maths on x86 (voices.CHECK_SESSION)
            options.add_session_config_entry(k, v)
        if threads:
            options.intra_op_num_threads = threads
            options.inter_op_num_threads = 1
        model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", voices.CHECK_DIR, providers=["CPUExecutionProvider"],
                                    quantization=voices.CHECK_QUANT, sess_options=options)
    except Exception as e:
        raise load_error("the take checker", voices.CHECK_DIR, e, "or build with --no-check") from e

    def hear(pcm):
        a = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        with np.errstate(all="ignore"):   # macOS's Accelerate flags its matmul falsely (numpy 2), on every take
            text = model.recognize(a, sample_rate=SR)
        return (text if isinstance(text, str) else str(text)).strip()
    return hear


def release():
    """Hand the model's memory back once the last reference to say() is gone, so assembling and encoding the MP3
    don't run with the model still loaded."""
    import gc
    gc.collect()
