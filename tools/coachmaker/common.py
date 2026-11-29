"""What the coach tools share (maintainer only): the local voice and the take checker's recognizer, in the engine's
own environment (.venv), through the engine itself (tools/engines.py), as a listener's build runs them.

speak() asks the engine for untrimmed takes: a build trims each clip's quiet edges at -40 dB, which would clip the
soft start of a lone number ("six"); cues.py trims its own way.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
COACHES = os.path.join(ROOT, "coaches")
sys.path.insert(0, TOOLS)
import engines  # noqa: E402
import ffmpeg as ffmpeg_tool  # noqa: E402
import paths  # noqa: E402,F401  (points Hugging Face at models/)

SR = engines.SR


def folder(slug):
    return os.path.join(COACHES, f"coach-{slug}-local")


def pcm_24k(path):
    """A file as 16-bit mono PCM at 24 kHz (ffmpeg resamples)."""
    out = subprocess.run([ffmpeg_tool.exe(), "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le",
                          "-"], capture_output=True, check=True)
    return out.stdout


def write_wav(path, pcm):
    import wav
    wav.write_wav(path, pcm, SR)


def speak(slug, lines, seeds, out, slow=None):
    """The engine speaks each line of `lines` ([{"id", "text"}]) in each seed, in coach `slug`'s voice as a build
    loads it (its voice file, voice_id and slow, or `slow` when given): out/<seed>/<id>.wav, untrimmed."""
    import personas
    voice = personas.voice_for(personas.load(folder(slug)), "local")
    if slow is not None:
        voice = dict(voice, slow=slow)
    say = engines.speaker(voice, trimmed=False)
    for seed in seeds:
        for line in lines:
            write_wav(os.path.join(out, str(seed), line["id"] + ".wav"), say(line["text"], seed))
        print(f"  {slug} seed {seed}: {len(lines)} line(s)", flush=True)


def transcribe(wavs):
    """{wav path: what the take checker's recognizer heard}."""
    if not wavs:
        return {}
    print(f"Transcribing {len(wavs)} take(s) with Parakeet 0.6B (ONNX)", flush=True)
    hear = engines.listener()
    return {w: hear(pcm_24k(w)) for w in wavs}
