"""Each stock local coach in one of the web app's voices (their persona's [site.<voice>] table, through OpenRouter): the 45-second sample its Coaches page plays, and the pace the lint times scripts by there (maintainer only; not a
listener command).

  .venv/bin/python tools/coachmaker/site_voice.py heygen           (all ten: about 250 lines, 12 cents; qwen, 5 cents)
  .venv/bin/python tools/coachmaker/site_voice.py qwen russell     (some)
  .venv/bin/python tools/coachmaker/upload_samples.py russell  (then: puts the sample on the media bucket)

It takes OPENROUTER_API_KEY from the environment. Writes coaches/<coach>/sample-<voice>.mp3 (git-ignored) and adds the
measured rate to the coach's pace.json, beside Phonon's, from the sample's lines, the smoke test's and the pace
sample's (sample.py's MEASURE_DRAFTS), with a count said in words timed for the lint's beat.
"""
import json
import os
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor

VOICE = sys.argv[1] if len(sys.argv) > 1 else ""
os.environ["HARMONICFITNESS_WEB"], os.environ["HARMONICFITNESS_SITE_VOICE"] = "1", VOICE   # speak as the site does
os.environ.setdefault("HARMONICFITNESS_HOME", "/nonexistent")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "coachmaker")]
import cloud  # noqa: E402
import coachsample  # noqa: E402
import counts  # noqa: E402
import draft  # noqa: E402
import fileio  # noqa: E402
import paths  # noqa: E402
import personas  # noqa: E402
import render  # noqa: E402
import sample  # noqa: E402
import voices  # noqa: E402

COUNT = "[count 3 go]"
SOURCE = "the 45-second sample's, the smoke test's and the pace sample's lines (tools/coachmaker/site_voice.py)"


def make(slug, name):
    folder = os.path.join(ROOT, "coaches", f"coach-{slug}-local")
    v = cloud.site_voice(personas.load(folder))
    say = cloud.speaker(v)
    segs, own = coachsample.lines(name)
    lines = list(own)
    for path in sample.MEASURE_DRAFTS.values():
        with open(path, encoding="utf-8") as f:
            lines += sample.spoken_lines(f.read())[1]
    lines = list(dict.fromkeys(lines))
    count = counts.in_words(COUNT, v)
    with ThreadPoolExecutor(4) as pool:   # openrouter._pace spaces the requests out, however many threads ask
        raw = dict(zip(lines + [count], pool.map(lambda t: say(t, 0), lines + [count])))
    clips = {t: render.level(raw[t]) for t in own}
    pcm, _, _ = render.assemble(segs, lambda t: clips[t], bell=render.chime(), tail=render.end_tone())
    render.encode(bytes(pcm), os.path.join(folder, f"sample-{VOICE}.mp3"), f"{name} sample")
    weight, seconds = sample.measure({t: raw[t] for t in lines})
    path = os.path.join(folder, "pace.json")
    with open(path, encoding="utf-8") as f:
        pace = {k: r for k, r in json.load(f).items() if not k.endswith(f"|{v['model']}")}
    pace[voices._rate_key(v)] = {
        "name": name, "weight": weight, "seconds": seconds, "source": SOURCE, "shipped": True,
        "beat": {"pieces": len(draft.mark_pieces(COUNT)), "seconds": round(len(raw[count]) / 2 / cloud.SR, 3)}}
    fileio.write_json(path, pace)
    print(f"{name} ({v['voice_id']}): a {len(pcm) / 2 / cloud.SR:.0f} s sample; {weight / seconds:.1f} weighted "
          f"characters a second over {seconds:.0f} s", flush=True)


def main(argv):
    if VOICE not in paths.SITE_VOICES:
        sys.exit(f"name the voice first: {' or '.join(paths.SITE_VOICES)}")
    with open(os.path.join(ROOT, "coaches", "roster.toml"), "rb") as f:
        for c in tomllib.load(f)["coach"]:
            if not argv or c["slug"] in argv:
                make(c["slug"], c["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[2:]))
