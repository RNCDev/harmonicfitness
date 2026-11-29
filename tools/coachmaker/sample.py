"""Each shipped local coach's 45-second sample.mp3 and the pace measured from it (maintainer only; not a listener
command).

  .venv/bin/python tools/coachmaker/sample.py make .cache/design/samples mike jess ...   (no names: every coach)
  .venv/bin/python tools/coachmaker/sample.py make --no-render .cache/design/samples jess (the sample's own takes
                       as heard, with the coach's counts and cues as now; the measuring lines are spoken afresh)
  .venv/bin/python tools/coachmaker/sample.py measure .cache/design/samples jake ...    (its pace, measured afresh)
  .venv/bin/python tools/coachmaker/sample.py keep .cache/design/samples mike jess ...   (approved by ear)

`make` has Phonon speak each line in four seeds, at the coach's own slow, as a build speaks it, and the recognizer
picks the first take heard right; render.assemble lays the lines out with the coach's recorded [count 3 go]
(its cues/, else the clips cues.py make staged for it), and render.encode masters it as a build does. It writes
<folder>/<coach>-sample.mp3, and <folder>/<coach>/summary.json with the pace measured from the chosen takes, as a
render measures it (the lines' weighted characters over their trimmed seconds, less the edges), keyed by the
coach's voice: <key>|phonon|<model>. Every sample's pace is measured with the lines of MEASURE_DRAFTS too (the
smoke test and knowledge/pace-sample.draft.txt), spoken at the coach's slow only to be measured: the sample's five
lines alone read several percent faster than real workouts did. The sample stays as it is. `measure` does that
afresh for a sample already made. Nothing in coaches/ changes. A pace is measured partly from those drafts, so when
one is rewritten, every coach needs `measure` again and `keep` (pace.json only; no audio changes).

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
SOURCE_TOPPED = ("the approved 45-second sample, with the smoke test's and the pace sample's lines spoken only to "
                 "measure it (tools/coachmaker/sample.py)")
SMOKE = os.path.join(ROOT, "knowledge", "smoke-test.draft.txt")
# The drafts whose lines every shipped pace is measured with, besides the sample's: the smoke test and the coaching
# that knowledge/pace-sample.draft.txt mixes as drafts do (stories, setups, cues), about 150 s of speech in all.
MEASURE_DRAFTS = {"smoke": SMOKE, "pace-sample": os.path.join(ROOT, "knowledge", "pace-sample.draft.txt")}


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


def best_takes(slug, lines, work, speak=True):
    """Each line spoken in SEEDS at the coach's slow, trimmed as a build trims a clip, and the first take the
    recognizer hears right (else the one with fewest errors): ({line: trimmed PCM}, [verdicts]). With `render`
    off, the takes already in `work` (a sample's own, as heard) are scored again, and none is spoken."""
    import numpy as np
    import asr
    import engines
    import verify
    import wav
    if speak:
        common.speak(slug, [{"id": f"l{i}", "text": t} for i, t in enumerate(lines)], SEEDS, work)
    else:
        gone = [f"{s}/l{i}.wav" for s in SEEDS for i in range(len(lines))
                if not os.path.isfile(os.path.join(work, str(s), f"l{i}.wav"))]
        if gone:
            raise SystemExit(f"{slug}'s takes aren't all in {work} ({', '.join(gone[:3])}...): make it with renders.")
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
    chosen, report = {}, []
    for i, text in enumerate(lines):
        best = None
        for s in SEEDS:
            v = verify.judge(text, heard.get(wavs[(i, s)]) or "", pcms[(i, s)], len(pcms[(i, s)]) / 48000)
            if best is None or (v["ok"] and not best[1]["ok"]) or \
                    (v["ok"] == best[1]["ok"] and v["errors"] < best[1]["errors"]):
                best = (s, v)
            if v["ok"]:
                break
        chosen[text] = pcms[(i, best[0])]
        report.append({"line": text, "seed": best[0], "ok": best[1]["ok"], "errors": best[1]["errors"],
                       "heard": best[1]["heard"]})
    return chosen, report


def spoken_lines(text):
    import draft
    segs = draft.parse(text)
    return segs, list(dict.fromkeys(t for seg in segs for para in draft.plan(seg) for t, _ in para
                                    if draft.spoken(t)))


def measure(chosen):
    """The pace of trimmed takes as render.py records a render's speech: (weighted characters, seconds)."""
    return (round(sum(voices.weight(t) for t in chosen), 3),
            round(sum(len(c) / 48000 for c in chosen.values()) - voices.EDGE * len(chosen), 3))


def top_up(slug, out, summary):
    """Every coach's pace is measured with MEASURE_DRAFTS' lines too, spoken at the coach's slow only to be measured
    (none of it ships): a sample's five lines are too few takes to set a pace by (Zoey's and Chris's samples read
    about 5 percent faster than their demo renders, pooled, 2026-11-29). Measures them afresh each time. Changes
    `summary`; returns True."""
    p = summary["pace"]
    if p.get("topped_up"):   # measured with the extra lines before: start again from the sample's own
        p["weight"], p["seconds"] = p.pop("sample_weight"), p.pop("sample_seconds")
    for k in ("smoke_weight", "smoke_seconds", "smoke_all_ok", "topped_up", "measured_with"):
        p.pop(k, None)
    summary.pop("smoke_lines", None)
    p.update({"sample_weight": p["weight"], "sample_seconds": p["seconds"], "measured_with": {}, "topped_up": True})
    summary["measure_lines"] = {}
    for name, path in MEASURE_DRAFTS.items():
        with open(path, encoding="utf-8") as f:
            _, lines = spoken_lines(f.read())
        chosen, report = best_takes(slug, lines, os.path.join(out, slug, name))
        weight, seconds = measure(chosen)
        p["measured_with"][name] = {"weight": weight, "seconds": seconds, "rate": round(weight / seconds, 3),
                                    "all_ok": all(r["ok"] for r in report)}
        p["weight"], p["seconds"] = round(p["weight"] + weight, 3), round(p["seconds"] + seconds, 3)
        summary["measure_lines"][name] = report
    p["rate"] = round(p["weight"] / p["seconds"], 3)
    print(f"  {slug}: the sample's {p['sample_seconds']} s of speech (rate "
          f"{round(p['sample_weight'] / p['sample_seconds'], 3)}), with "
          + ", ".join(f"{n} {m['seconds']} s (rate {m['rate']})" for n, m in p["measured_with"].items())
          + f": {p['seconds']} s, rate {p['rate']}", flush=True)
    return True


def make(out, slug, name, speak=True):
    import render
    from coachsample import DRAFT   # every stock sample says the same script
    folder = common.folder(slug)
    cues = cue_folder(slug, folder)
    if not cues:
        raise SystemExit(f"{slug} has no counts yet: run cues.py make {slug} first.")
    segs, lines = spoken_lines(DRAFT.format(name=name))
    work = os.path.join(out, slug)
    os.makedirs(work, exist_ok=True)
    raw, report = best_takes(slug, lines, work, speak)
    chosen = {t: render.level(c) for t, c in raw.items()}   # leveled as a build's clip
    voice = {"name": name, "cues": cues}
    pcm, rows, drift = render.assemble(segs, lambda t: chosen[t], bell=render.chime(), tail=render.end_tone(),
                                       mark=lambda t: counts.pcm(t, voice))
    mp3 = os.path.join(out, f"{slug}-sample.mp3")
    render.encode(bytes(pcm), mp3, f"{name} sample")
    weight, seconds = measure(raw)
    speech = sum(len(c) for c in raw.values()) / 48000
    summary = {"slug": slug, "mp3": mp3, "cues": cues, "cue_hashes": cue_hashes(cues),
               "seconds": round(len(pcm) / 48000, 1), "spoken": round(rows[0][2], 1),
               "wpm": round(sum(len(t.split()) for t in lines) / speech * 60),
               "all_ok": all(r["ok"] for r in report),
               "pace": {"key": pace_key(folder), "weight": weight, "seconds": seconds,
                        "rate": round(weight / seconds, 3)},
               "lines": report}
    print(slug, summary["seconds"], "s,", summary["wpm"], "wpm, speech", seconds, "s, rate",
          summary["pace"]["rate"], ", all heard right:", summary["all_ok"], [r["seed"] for r in report], flush=True)
    top_up(slug, out, summary)
    fileio.write_json(os.path.join(work, "summary.json"), summary)


def measure_more(out, slug, name):
    """`top_up` for a sample already made and heard, which stays as it is."""
    path = os.path.join(out, slug, "summary.json")
    try:
        with open(path, encoding="utf-8") as f:
            summary = json.load(f)
    except (OSError, ValueError):
        raise SystemExit(f"{slug} has no sample made in {out}: run sample.py make {out} {slug} first.")
    top_up(slug, out, summary)
    fileio.write_json(path, summary)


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
        "name": name, "weight": p["weight"], "seconds": p["seconds"],
        "source": SOURCE_TOPPED if p.get("topped_up") else SOURCE, "shipped": True}})
    print(f"{slug}: kept sample.mp3 and pace.json ({p['seconds']} s of speech) in {os.path.relpath(folder, ROOT)}")


def main(argv):
    speak = "--no-render" not in argv
    argv = [a for a in argv if a != "--no-render"]
    if len(argv) < 2 or argv[0] not in ("make", "measure", "keep"):
        raise SystemExit(__doc__)
    with open(os.path.join(common.COACHES, "roster.toml"), "rb") as f:
        roster = {c["slug"]: c for c in tomllib.load(f)["coach"]}
    out, slugs = argv[1], argv[2:] or list(roster)
    for slug in slugs:
        if argv[0] == "make":
            make(out, slug, roster[slug]["name"], speak)
        else:
            {"measure": measure_more, "keep": keep}[argv[0]](out, slug, roster[slug]["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
