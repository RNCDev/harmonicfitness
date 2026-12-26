"""Each shipped coach's persona.md, from coaches/roster.toml (maintainer only; not a listener command).

  .venv/bin/python tools/coachmaker/persona.py            (all ten)

The roster is the one source: name, gender, aliases (the old stock names each answers to), the Phonon voice_id,
[voice] (who, sound, energy) and [character] (how the coach talks, what the script writer follows). Edit the
roster, then run this again; tests check the two agree. The voice file itself is phonon_voice.py's.
"""
import os
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import store  # noqa: E402
import fileio  # noqa: E402
import voices  # noqa: E402

SITE = ("openrouter", "qwen/qwen-audio-3.1-tts-flash")   # what every coach's site_voice is a voice of
ROSTER = os.path.join(ROOT, "coaches", "roster.toml")


def q(v):
    if isinstance(v, list):
        return "[" + ", ".join(q(x) for x in v) + "]"
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def text(c):
    description = f"{c['who']}. {c['sound']}. {c['energy']}."
    lines = ["+++", f"schema = {store.PERSONA_SCHEMA}", 'kind = "local"', f"name = {q(c['name'])}",
             f"aliases = {q(c.get('aliases', []))}", f"gender = {q(c['gender'])}",
             f"description = {q(description)}", "",
             "# One of the eight coaches HarmonicFitness ships (coaches/roster.toml makes this file: edit there).",
             "[local]", 'engine = "phonon"', f"voice_id = {q(c['voice_id'])}",
             f"slow = {float(c.get('slow', voices.SLOW))!r}", "",
             "# The same coach on the web app, when it speaks through OpenRouter (paths.SITE_QWEN).",
             "[site]", f"service = {q(SITE[0])}", f"model = {q(SITE[1])}", f"voice_id = {q(c['site_voice'])}", "",
             "[voice]", *(f"{k} = {q(c[k])}" for k in ("who", "sound", "energy")), "",
             "[character]", *(f"{k} = {q(v)}" for k, v in c["character"].items()), "+++", ""]
    return "\n".join(lines)


def main(argv):
    with open(ROSTER, "rb") as f:
        roster = tomllib.load(f)
    for c in roster["coach"]:
        if argv and c["slug"] not in argv:
            continue
        path = os.path.join(ROOT, "coaches", f"coach-{c['slug']}-local", "persona.md")
        fileio.atomic_write(path, text(c))
        print(path)


if __name__ == "__main__":
    main(sys.argv[1:])
