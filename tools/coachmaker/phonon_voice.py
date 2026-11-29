"""Each shipped local coach's voice file, from Phonon's voice catalog (maintainer only; not a listener command).

  .venv/bin/python tools/coachmaker/phonon_voice.py            (all ten)
  .venv/bin/python tools/coachmaker/phonon_voice.py mike jess  (those named)

A local coach's voice is one of the catalog's own (gradium/phonon-voices, at the revision tools/voices.py pins),
picked by ear, never designed: coaches/roster.toml names each coach's voice_id, and this copies
voices/<voice_id>.safetensors to coaches/coach-<slug>-local/voice.safetensors. The roster also holds the file's
SHA-256, so a fetch that doesn't match it stops; a coach with no sha256 yet is fetched and its SHA-256 printed for the
roster.
"""
import hashlib
import os
import sys
import tomllib
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fileio  # noqa: E402
import net  # noqa: E402
import voices  # noqa: E402

ROSTER = os.path.join(ROOT, "coaches", "roster.toml")


def url(voice_id):
    repo, revision = voices.PHONON_VOICES
    return f"https://huggingface.co/{repo}/resolve/{revision}/voices/{voice_id}.safetensors"


def fetch(voice_id: str, dest: str) -> str:
    """Copy the catalog's voice `voice_id` to `dest`, written whole, and return dest's SHA-256. Sent through net with
    no Authorization header (the catalog is public; a saved login is never read), a redirect followed only to
    another web address (Hugging Face serves files from its CDN)."""
    with net.opener("web").open(urllib.request.Request(url(voice_id)), timeout=120) as r:
        body = r.read()
    fileio.atomic_write(dest, body)
    return hashlib.sha256(body).hexdigest()


def main(argv):
    with open(ROSTER, "rb") as f:
        roster = tomllib.load(f)
    for c in roster["coach"]:
        if argv and c["slug"] not in argv:
            continue
        dest = os.path.join(ROOT, "coaches", f"coach-{c['slug']}-local", "voice.safetensors")
        got = fetch(c["voice_id"], dest)
        if c.get("sha256") and got != c["sha256"]:
            os.remove(dest)
            raise SystemExit(f"{c['name']}: {url(c['voice_id'])} doesn't match the roster's sha256 ({got}).")
        print(f"{c['slug']}: {dest}\n  sha256 = \"{got}\"")


if __name__ == "__main__":
    main(sys.argv[1:])
