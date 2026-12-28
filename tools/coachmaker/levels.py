"""Measure how loud each site coach's sample is, thirty times a second, for the web app's Coaches page, where a
name's letters rise with the voice (maintainer only; not a listener command). The page can't hear a sample itself
(the media bucket sends no cross-origin header), so the levels ship with the site: web/webapp/levels.json, a string
of base-36 digits for each sample, kept with that sample's SHA-256 so a sample remade since has no levels, never
another take's. Run it after upload_samples.py; a sample that isn't in its coach's folder is fetched from the
bucket and checked against coaches/samples.json.

  .venv/bin/python tools/coachmaker/levels.py
"""
import array
import hashlib
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ffmpeg  # noqa: E402
import fileio  # noqa: E402
import media  # noqa: E402
import net  # noqa: E402
import paths  # noqa: E402

OUT = os.path.join(ROOT, "web", "webapp", "levels.json")
RATE = 30                 # levels a second
SR = 12000                # what ffmpeg decodes to: a whole number of samples in each level
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def body(slug, name, entry, m):
    """The sample's bytes: the file in the coach's folder when it's the one listed, else the bucket's."""
    path = os.path.join(paths.SHIPPED, slug, name)
    if os.path.isfile(path):
        with open(path, "rb") as f:
            data = f.read()
        if hashlib.sha256(data).hexdigest() == entry["sha256"]:
            return data
    with net.opener("any").open(f"{media.base_url(m)}/coaches/{slug}/{name}", timeout=60) as r:   # checked by its SHA-256
        data = r.read()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise SystemExit(f"{slug}'s {name} on the bucket doesn't match coaches/samples.json.")
    return data


def levels(mp3):
    """The sample's loudness as one base-36 digit for each thirtieth of a second: the RMS of each, against the
    sample's own loud parts (its 97th percentile), raised a little so quiet speech still shows."""
    out = ffmpeg.run([ffmpeg.exe(), "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(SR), "-f", "s16le", "pipe:1"],
                     "decode a sample", 60, input=mp3).stdout
    pcm = array.array("h")
    pcm.frombytes(out[:len(out) // 2 * 2])
    if sys.byteorder == "big":
        pcm.byteswap()
    n = SR // RATE
    rms = [math.sqrt(sum(x * x for x in pcm[i:i + n]) / n) for i in range(0, len(pcm) - n + 1, n)]
    top = sorted(rms)[int(len(rms) * 0.97)] or 1
    return "".join(DIGITS[round(min(1, v / top) ** 0.7 * 35)] for v in rms)


def main():
    m = media.manifest()
    listed = {"phonon": (m["samples"], "sample.mp3"),
              **{v: (m["site_samples"].get(v, {}), f"sample-{v}.mp3") for v in paths.SITE_VOICES}}
    voices = {}
    for voice, (entries, name) in listed.items():
        voices[voice] = {}
        for slug, entry in sorted(entries.items()):
            if not slug.endswith("-local"):   # the site's coaches are the stock local ones
                continue
            voices[voice][slug] = {"sha256": entry["sha256"], "levels": levels(body(slug, name, entry, m))}
            print(f"{slug} ({voice}): {len(voices[voice][slug]['levels']) / RATE:.1f} s")
    fileio.atomic_write(OUT, json.dumps({"rate": RATE, "voices": voices}, indent=1) + "\n")
    print(f"written to {paths.show(OUT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
