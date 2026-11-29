"""Each shipped local coach's 45-second sample.mp3 and the pace measured from it (maintainer only; not a listener
command).

  .venv/bin/python tools/coachmaker/sample.py make .cache/design/samples mike jess ...   (no names: every coach)
  .venv/bin/python tools/coachmaker/sample.py keep .cache/design/samples mike jess ...   (approved by ear)

`make` has Phonon speak each line in four seeds, at the coach's own slow, as a build speaks it, and the recognizer
picks the first take heard right; render.assemble lays the lines out with the coach's recorded [count 3 go]
(its cues/, else the clips cues.py make staged for it), and render.encode masters it as a build does. It writes
<folder>/<coach>-sample.mp3, and <folder>/<coach>/summary.json with the pace measured from the chosen takes, as a
render measures it (the lines' weighted characters over their trimmed seconds, less the edges), keyed by the
coach's voice: <key>|phonon|<model>. Nothing in coaches/ changes.

`keep` copies an approved sample to coaches/coach-<coach>-local/sample.mp3 (where upload_samples.py finds it) and
writes the coach's pace.json from its summary, as the shipped measure. It renders nothing: the sample and the pace
are the very ones made. A sample holds the coach's counts, so a coach whose cues are remade needs its sample made
again too.
"""
import json
import os
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + "/tools", ROOT + "/tools/coachmaker"]
if __name__ == "__main__":   # run as the maintainer's tool, it never reads a listener's me/
    os.environ.setdefault("HARMONICFITNESS_HOME", "/nonexistent")
import common  # noqa: E402
import counts  # noqa: E402
import fileio  # noqa: E402
import personas  # noqa: E402
import voices  # noqa: E402

SEEDS = [42, 43, 44, 45]
STAGED_CUES = os.path.join(ROOT, ".cache", "design", "cues")
SOURCE = "the approved 45-second sample (tools/coachmaker/sample.py)"


def pace_key(folder):
    key, _ = personas.clip_key(personas.load(folder))
    return f"{key}|phonon|{voices.PHONON_REPO}"


def cue_hashes(where):
    """{file name: SHA-256} for every file in a cue folder (its WAVs and cues.toml): what a sample's counts were
    made from, compared byte for byte, since Phonon's takes differ from run to run."""
    import hashlib
    out = {}
    for name in sorted(os.listdir(where)):
        path = os.path.join(where, name)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                out[name] = hashlib.sha256(f.read()).hexdigest()
    return out


def cue_folder(slug, folder):
    """The coach's own cues/, else the clips cues.py make staged for it, else None."""
    return counts.folder(folder) or counts.folder(os.path.join(STAGED_CUES, slug))


def make(out, slug, name):
    import numpy as np
    import asr
    import draft
    import engines
    import render
    import verify
    import wav
    from coachsample import DRAFT   # every stock sample says the same script
    folder = common.folder(slug)
    cues = cue_folder(slug, folder)
    if not cues:
        raise SystemExit(f"{slug} has no counts yet: run cues.py make {slug} first.")
    segs = draft.parse(DRAFT.format(name=name))
    lines = list(dict.fromkeys(t for seg in segs for para in draft.plan(seg) for t, _ in para if draft.spoken(t)))
    work = os.path.join(out, slug)
    os.makedirs(work, exist_ok=True)
    common.speak(slug, [{"id": f"l{i}", "text": t} for i, t in enumerate(lines)], SEEDS, work)
    # trimmed and leveled as a build's clip; the recognizer hears the trimmed take
    pcms, wavs = {}, {}
    for i in range(len(lines)):
        for s in SEEDS:
            raw = np.frombuffer(common.pcm_24k(os.path.join(work, str(s), f"l{i}.wav")),
                                dtype="<i2").astype(np.float32) / 32768
            pcm = engines.to_pcm(raw)
            p = os.path.join(work, "trim", f"l{i}-{s}.wav")
            wav.write_wav(p, pcm, 24000)
            pcms[(i, s)], wavs[(i, s)] = pcm, p
    heard = asr.transcribe(list(wavs.values()))
    chosen, report, trimmed = {}, [], 0.0
    for i, text in enumerate(lines):
        best = None
        for s in SEEDS:
            v = verify.judge(text, heard.get(wavs[(i, s)]) or "", pcms[(i, s)], len(pcms[(i, s)]) / 48000)
            if best is None or (v["ok"] and not best[1]["ok"]) or \
                    (v["ok"] == best[1]["ok"] and v["errors"] < best[1]["errors"]):
                best = (s, v)
            if v["ok"]:
                break
        trimmed += len(pcms[(i, best[0])]) / 48000
        chosen[text] = render.level(pcms[(i, best[0])])
        report.append({"line": text, "seed": best[0], "ok": best[1]["ok"], "errors": best[1]["errors"],
                       "heard": best[1]["heard"]})
    voice = {"name": name, "cues": cues}
    pcm, rows, drift = render.assemble(segs, lambda t: chosen[t], bell=render.chime(), tail=render.end_tone(),
                                       mark=lambda t: counts.pcm(t, voice))
    mp3 = os.path.join(out, f"{slug}-sample.mp3")
    render.encode(bytes(pcm), mp3, f"{name} sample")
    weight = round(sum(voices.weight(t) for t in lines), 3)
    seconds = round(trimmed - voices.EDGE * len(lines), 3)   # as render.py records a render's speech
    summary = {"slug": slug, "mp3": mp3, "cues": cues, "cue_hashes": cue_hashes(cues),
               "seconds": round(len(pcm) / 48000, 1), "spoken": round(rows[0][2], 1),
               "wpm": round(sum(len(t.split()) for t in lines) / trimmed * 60),
               "all_ok": all(r["ok"] for r in report),
               "pace": {"key": pace_key(folder), "weight": weight, "seconds": seconds,
                        "rate": round(weight / seconds, 3)},
               "lines": report}
    fileio.write_json(os.path.join(work, "summary.json"), summary)
    print(slug, summary["seconds"], "s,", summary["wpm"], "wpm, speech", seconds, "s, rate",
          summary["pace"]["rate"], ", all heard right:", summary["all_ok"], [r["seed"] for r in report], flush=True)


def keep(out, slug, name):
    folder = common.folder(slug)
    try:
        with open(os.path.join(out, slug, "summary.json"), encoding="utf-8") as f:
            summary = json.load(f)
    except (OSError, ValueError):
        raise SystemExit(f"{slug} has no sample made in {out}: run sample.py make {out} {slug} first.")
    if not os.path.isfile(summary.get("mp3") or ""):
        raise SystemExit(f"{slug}'s sample ({summary.get('mp3')}) is gone: make it again.")
    p = summary["pace"]
    if p["key"] != pace_key(folder):
        raise SystemExit(f"{slug}'s voice changed since its sample was made: make it again.")
    cues = counts.folder(folder)
    if not cues:
        raise SystemExit(f"{slug} has no cues/ yet: keep its cues (cues.py keep {slug}) first.")
    if summary.get("cue_hashes") != cue_hashes(cues):
        raise SystemExit(f"{slug}'s sample was made with other counts and cues than its cues/ holds now: "
                         f"make the sample again (sample.py make {out} {slug}).")
    fileio.atomic_copy(summary["mp3"], os.path.join(folder, "sample.mp3"))
    fileio.write_json(os.path.join(folder, "pace.json"), {p["key"]: {
        "name": name, "weight": p["weight"], "seconds": p["seconds"], "source": SOURCE, "shipped": True}})
    print(f"{slug}: kept sample.mp3 and pace.json ({p['seconds']} s of speech) in {os.path.relpath(folder, ROOT)}")


def main(argv):
    if len(argv) < 2 or argv[0] not in ("make", "keep"):
        raise SystemExit(__doc__)
    with open(os.path.join(common.COACHES, "roster.toml"), "rb") as f:
        roster = {c["slug"]: c for c in tomllib.load(f)["coach"]}
    out, slugs = argv[1], argv[2:] or list(roster)
    for slug in slugs:
        (make if argv[0] == "make" else keep)(out, slug, roster[slug]["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
