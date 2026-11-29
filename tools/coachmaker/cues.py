"""Each shipped coach's count and cue clips (maintainer only; not a listener command).

  .venv/bin/python tools/coachmaker/cues.py make mike jess ...       (no names: every coach in the roster)
  .venv/bin/python tools/coachmaker/cues.py make --no-render ...     (score the takes already made)
  .venv/bin/python tools/coachmaker/cues.py make mike --seeds 50-57  (another batch of takes)
  .venv/bin/python tools/coachmaker/cues.py make tina --only ten     (new takes of one clip; the rest as made)
  .venv/bin/python tools/coachmaker/cues.py keep mike jess ...       (approved: copy into coaches/<coach>/cues/)

A draft's `[count 5 go]` plays five, four, three, two, one and then "go", one a second, and `[cue rest]` one
cue alone (knowledge/tts-rules.md, Counts and cues). Those are clips each coach ships, made here once on Phonon
from the coach's voice.safetensors, as a listener's build loads it, but at an even pace (duration_delta
COUNT_SLOW, not the coach's slow), so every number fits its one-second beat:

- Each number is said alone ("Ten." ... "One."). A take passes when it's MIN_PIECE to MAX_COUNT seconds and the
  recognizer, hearing it trimmed and padded with silence, hears that number and nothing else, or, failing that
  (but heard as something, not silence), hears it right laid on the beat before the clip after it, as a count
  that starts on it plays them ("nine, eight"; "one, go"): alone, the multilingual recognizer heard every "Nine."
  as "Nein" (or in Cyrillic), and in a count as "nine" (2026-11-29). Never with the number before it, since a
  count can start on any number. The takes that passed only in a count are named in report.json and by make,
  for the ear.
- Each cue is said alone ("Go.", "Rest,", "Switch."...). A take passes when the recognizer, hearing it as it ships
  (trimmed, padded with silence), hears just the cue, and it's MIN_PIECE to MAX_CUE seconds. "Go." keeps its
  full stop: "Go!" came out high in every voice (2026-11-29, by ear). "Rest" and "Hold" end on a comma: with a
  full stop Phonon trails a syllable after them ("Rest-ance", "Hold on"), which failed every take of "Rest." in
  four coaches and of "Hold." in one; with the comma nearly every take is heard as the word alone (2026-11-29).

Every clip gets SEEDS takes. Of the passing ones, the tool keeps the one nearest the coach's typical length
for that clip (a rushed or dragged take stands out on a beat), choosing among a number's takes heard alone when
any were, and among those heard right only in a count only when none were. A take is kept as audio, never as a seed: Phonon
gives a different take for the same seed on each run. `make` stages the chosen clips, trimmed and leveled as a
build levels a clip, in .cache/design/cues/<coach>/cues/ with cues.toml (each clip's words, the take it came
from and its length), and lays those same clips on the beat as a build will: .cache/design/cues/<coach>/demo.mp3,
with .cache/design/cues/report.json. The ear approves each coach's demo; `keep` then copies the staged folder,
byte for byte, to coaches/<coach>/cues/.
"""
import os
import subprocess
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "coachmaker"))
import asr  # noqa: E402
import common  # noqa: E402
import fileio  # noqa: E402
import render  # noqa: E402
import verify  # noqa: E402
import wav  # noqa: E402

ROOT = common.ROOT
COACHES = common.COACHES
WORK = os.path.join(ROOT, ".cache", "design", "cues")
SEEDS = list(range(42, 50))
NUMBERS = ["ten", "nine", "eight", "seven", "six", "five", "four", "three", "two", "one"]
CUES = {"go": "Go.", "rest": "Rest,", "switch": "Switch.", "switch-sides": "Switch sides.", "stop": "Stop.",
        "hold": "Hold,"}
# A coach's own words for a number, where the full stop trails a syllable in that voice: Tina's "Ten." was heard as
# "Tense" in seven takes of eight, "Ten," in none (2026-11-29; the maintainer chose "Ten," by ear).
WORDS = {"tina": {"ten": "Ten,"}}
CLIPS = [f"n-{w}" for w in NUMBERS] + list(CUES)
COUNT_SLOW = 0.0     # the duration_delta counts and cues are said at: the voice's natural, even pace
MIN_PIECE = 0.15     # seconds: anything shorter is a click, not a number
MAX_COUNT = 0.8      # a number longer than this crowds a one-second beat
MAX_CUE = 1.2
BEAT = 1.0
GAP_DB = 30.0        # a cue's trim: only what's this far under its loudest is cut
KEEP = 0.03          # seconds of quiet kept at each end of a clip
SOFT_DB = 50.0       # a number's soft edges: what's within this of its loudest still belongs to it
EDGE_REACH = 0.08    # seconds a lone number's trim reaches into its soft edges
FRAME = 0.01
HEAD = ("# The coach's count and cue clips (tools/coachmaker/cues.py): Phonon, from voice.safetensors, at an even\n"
        "# pace. Each number and cue said alone, trimmed and leveled as a build levels a clip. A seed names the take\n"
        "# a clip came from; it doesn't recreate it.\n\n")


def frames(a):
    import numpy as np
    f = int(FRAME * verify.SR)
    n = len(a) // f
    return 10 * np.log10(np.mean(a[: n * f].reshape(n, f) ** 2, axis=1) + 1e-12)


def trim(a, below=GAP_DB):
    import numpy as np
    db = frames(a)
    loud = np.flatnonzero(db > db.max() - below)
    if not len(loud):
        return a[:0]
    f, k = int(FRAME * verify.SR), int(KEEP * verify.SR)
    return a[max(0, loud[0] * f - k): min(len(a), (loud[-1] + 1) * f + k)]


def trim_single(a):
    """A lone number's trim: cut at GAP_DB, so a quiet tail after the word (which the recognizer can hear as
    words) goes, then reach out up to EDGE_REACH into soft edges still above SOFT_DB (the s of "six" and
    "seven", the t of "eight" sit far under the vowel, and a tight cut clips them)."""
    import numpy as np
    db = frames(a)
    if not len(db):
        return a
    top = db.max()
    loud = np.flatnonzero(db > top - GAP_DB)
    if not len(loud):
        return a[:0]
    s_, e = loud[0], loud[-1] + 1
    reach = int(EDGE_REACH / FRAME)
    while s_ > 0 and loud[0] - s_ < reach and db[s_ - 1] > top - SOFT_DB + 10:
        s_ -= 1
    while e < len(db) and e - loud[-1] - 1 < reach and db[e] > top - SOFT_DB + 10:
        e += 1
    f, k = int(FRAME * verify.SR), int(KEEP * verify.SR)
    return a[max(0, s_ * f - k): min(len(a), e * f + k)]


def pcm(a):
    import numpy as np
    return (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()


def load(path):
    import numpy as np
    return np.frombuffer(common.pcm_24k(path), dtype="<i2").astype(np.float32) / 32768


def take_paths(slug):
    """{(clip, seed): the take's WAV} for every clip and seed, made or not."""
    out = os.path.join(WORK, slug, "takes")
    return {(k, s_): os.path.join(out, str(s_), k + ".wav") for k in CLIPS for s_ in SEEDS}


def number_text(slug, w):
    """What coach `slug` says for number `w`: its own words (WORDS), else "Ten." and so on."""
    return WORDS.get(slug, {}).get(w, w.capitalize() + ".")


def render_takes(slug, only=None):
    """Takes of every clip, or of the clips named in `only` (the others' takes on disk stay as they are)."""
    lines = [{"id": f"n-{w}", "text": number_text(slug, w)} for w in NUMBERS] + \
            [{"id": k, "text": t} for k, t in CUES.items()]
    lines = [line for line in lines if not only or line["id"] in only]
    common.speak(slug, lines, SEEDS, os.path.join(WORK, slug, "takes"), slow=COUNT_SLOW)
    return take_paths(slug)


def trimmed(k, path):
    """A take as it would ship: a number's trim or a cue's."""
    return trim_single(load(path)) if k.startswith("n-") else trim(load(path))


def padded(takes):
    """Each take, trimmed as it would ship and padded with silence, for the recognizer: {take: WAV}."""
    import numpy as np
    out = {}
    for (k, s_), path in takes.items():
        if not os.path.exists(path):
            continue
        dest = path.replace(".wav", "-pad.wav")
        wav.write_wav(dest, pcm(np.concatenate([np.zeros(verify.SR // 2, np.float32), trimmed(k, path),
                                                 np.zeros(verify.SR // 2, np.float32)])), verify.SR)
        out[path] = dest
    return out


def context_words(w):
    """What number `w` is heard in when its lone take isn't heard right: itself and the clip after it, as a count
    that starts on it plays them ("nine, eight"; "one, go"). Never the number before it: a count can start on any
    number, so `w` is never sure of a left-hand neighbour to lean on."""
    i = NUMBERS.index(w)
    return [w, NUMBERS[i + 1] if i + 1 < len(NUMBERS) else "go"]


def number_heard(w, lone, in_context):
    """How a take of number `w` passes the recognizer: "alone" when its lone take (`lone`, what was heard) is
    just `w`; "in context" when the lone take was heard as something, not silence, and `in_context` (what was
    heard of it laid on the beat before its right-hand neighbour) is just context_words(w); else None."""
    if verify.words(lone) == [w]:
        return "alone"
    if verify.words(lone) and verify.words(in_context or "") == context_words(w):
        return "in context"
    return None


def in_count(takes):
    """Each number's take laid on the beat before its right-hand neighbour of the same seed (context_words), for
    the recognizer: {take: WAV}."""
    import numpy as np
    beat = int(BEAT * verify.SR)
    out = {}
    for w in NUMBERS:
        for s_ in SEEDS:
            ids = [f"n-{x}" if x in NUMBERS else x for x in context_words(w)]
            paths = [takes.get((k, s_)) for k in ids]
            if not all(p and os.path.exists(p) for p in paths):
                continue
            a = np.zeros(beat * (len(ids) + 1), dtype=np.float32)
            for j, (k, p) in enumerate(zip(ids, paths)):
                piece = trimmed(k, p)[:beat]
                a[beat // 2 + j * beat: beat // 2 + j * beat + len(piece)] += piece
            dest = paths[0].replace(".wav", "-count.wav")
            wav.write_wav(dest, pcm(a), verify.SR)
            out[paths[0]] = dest
    return out


def _nearest_typical(ok, among=None):
    """The take in `among` (else `ok`) nearest the clip's typical length, the median of every passing take in `ok`."""
    import numpy as np
    typical = np.median([len(a) for _, a in ok])
    return min(among or ok, key=lambda o: abs(len(o[1]) - typical))


def choose(takes, heard, pads, counted):
    """{clip: {"seed", "audio", "passing", "in_context"}} for each clip with a passing take (with a number's,
    the seeds whose takes passed only in context, and whether the chosen one did), and {clip: what was heard}
    for each clip none of whose takes passed."""
    sr = verify.SR
    got, failed = {}, {}
    for w in NUMBERS:
        ok, said, context = [], [], []
        for s_ in SEEDS:
            path = takes.get((f"n-{w}", s_))
            if not path or not os.path.exists(path):
                continue
            a = trim_single(load(path))
            h = heard.get(pads.get(path, "")) or ""
            said.append(h)
            how = number_heard(w, h, heard.get(counted.get(path, "")))
            if how and MIN_PIECE <= len(a) / sr <= MAX_COUNT:
                ok.append((s_, a))
                if how == "in context":
                    context.append(s_)
        if ok:   # a take heard alone wins over one heard right only in a count, whatever its length
            s_, a = _nearest_typical(ok, [o for o in ok if o[0] not in context])
            got[f"n-{w}"] = {"seed": s_, "audio": a, "passing": len(ok), "context_seeds": context,
                             "in_context": s_ in context}
        else:
            failed[f"n-{w}"] = said
    for k, text in CUES.items():
        ok, said = [], []
        for s_ in SEEDS:
            path = takes.get((k, s_))
            if not path or not os.path.exists(path):
                continue
            a = trim(load(path))
            h = heard.get(pads.get(path, "")) or ""
            said.append(h)
            v = verify.score(text, h)
            if not v["errors"] and not v["missed_cues"] and MIN_PIECE <= len(a) / sr <= MAX_CUE:
                ok.append((s_, a))
        if ok:
            s_, a = _nearest_typical(ok)
            got[k] = {"seed": s_, "audio": a, "passing": len(ok)}
        else:
            failed[k] = said
    return got, failed


def stage(slug, got):
    """The chosen clips, leveled, as coaches/<coach>/cues/ will hold them: .cache/design/cues/<coach>/cues/ with
    cues.toml. Returns {clip: leveled 16-bit PCM}, the very bytes written, for the demo."""
    import tomllib
    dest = os.path.join(WORK, slug, "cues")
    leveled, rows = {}, []
    for k in CLIPS:
        data = render.level(pcm(got[k]["audio"]))
        leveled[k] = data
        name = k[2:] if k.startswith("n-") else k
        fileio.atomic_write(os.path.join(dest, name + ".wav"), wav.wav_bytes(data, verify.SR))
        seconds = round(len(data) / 2 / verify.SR, 2)
        if k.startswith("n-"):
            rows.append(f'[count.{name}]\nwords = "{number_text(slug, name)}"\nseed = {got[k]["seed"]}\n'
                        f'seconds = {seconds}\n')
        else:
            rows.append(f'[cue.{k.replace("-", "_")}]\nfile = "{k}.wav"\nwords = "{CUES[k]}"\n'
                        f'seed = {got[k]["seed"]}\nseconds = {seconds}\n')
    text = HEAD + "\n".join(rows)
    tomllib.loads(text)
    fileio.atomic_write(os.path.join(dest, "cues.toml"), text)
    return leveled


def demo(slug, clips):
    """Ten down to one on the beat; three, two, one, go; five down to rest; then each other cue alone, as a
    build lays them, from `clips` ({clip: leveled 16-bit PCM})."""
    import numpy as np
    sr = verify.SR
    beat = int(BEAT * sr)

    def a(k):
        return np.frombuffer(clips[k], dtype="<i2").astype(np.float32) / 32768

    parts = []

    def count(words, then=None):
        seq = [a(f"n-{w}") for w in words if f"n-{w}" in clips] + ([a(then)] if then in clips else [])
        out = np.zeros(beat * max(len(seq), 1), dtype=np.float32)
        for i, p in enumerate(seq):
            out[i * beat: i * beat + len(p[:beat])] += p[:beat]
        parts.append(out)
        parts.append(np.zeros(int(1.5 * sr), dtype=np.float32))

    count(NUMBERS)
    count(NUMBERS[-3:], "go")
    count(NUMBERS[-5:], "rest")
    for k in ("switch", "switch-sides", "stop", "hold"):
        if k in clips:
            parts.append(a(k))
            parts.append(np.zeros(int(1.2 * sr), dtype=np.float32))
    path = os.path.join(WORK, slug, "demo.wav")
    wav.write_wav(path, pcm(np.concatenate(parts)), sr)
    import ffmpeg as ffmpeg_tool
    mp3 = os.path.join(WORK, slug, "demo.mp3")
    subprocess.run([ffmpeg_tool.exe(), "-y", "-v", "error", "-i", path, "-c:a", "libmp3lame", "-b:a", "128k", mp3],
                   check=True)
    return mp3


def make(slugs, rerender=True, only=None):
    import shutil
    report_path = os.path.join(WORK, "report.json")
    report = fileio.read_json(report_path) if os.path.exists(report_path) else {}
    for slug in slugs:
        if rerender:
            print(f"{slug}: {len(SEEDS)} takes of {', '.join(only) if only else 'each clip'} on Phonon", flush=True)
            takes = render_takes(slug, only)
        else:
            takes = take_paths(slug)
        pads, counted = padded(takes), in_count(takes)
        heard = asr.transcribe(list(pads.values()) + list(counted.values()))
        got, failed = choose(takes, heard, pads, counted)
        staged = os.path.join(WORK, slug, "cues")
        shutil.rmtree(staged, ignore_errors=True)   # never a stale stage for keep to copy
        if failed:
            clips = {k: render.level(pcm(v["audio"])) for k, v in got.items()}
        else:
            clips = stage(slug, got)
        report[slug] = {"chosen": {k: v["seed"] for k, v in got.items()},
                        "passing": {k: got[k]["passing"] if k in got else 0 for k in CLIPS},
                        "seconds": {k: round(len(clips[k]) / 2 / verify.SR, 2) for k in got},
                        "missing": sorted(failed), "heard_when_missing": failed,
                        "passed_in_context_only": {k: v["context_seeds"] for k, v in got.items()
                                                   if v.get("context_seeds")},
                        "chosen_in_context": sorted(k for k, v in got.items() if v.get("in_context")),
                        "staged": None if failed else staged, "demo": demo(slug, clips)}
        in_context = report[slug]["chosen_in_context"]
        print(f"  {slug}: chosen {report[slug]['chosen']}" +
              (f"; no take passed: {', '.join(sorted(failed))}" if failed else "") +
              (f"; heard right only in a count, listen for: {', '.join(in_context)}" if in_context else ""),
              flush=True)
        fileio.write_json(report_path, report)
    return 0


def keep(slugs):
    """Copy each coach's staged clips, as heard in its demo, to coaches/<coach>/cues/."""
    for slug in slugs:
        src = os.path.join(WORK, slug, "cues")
        if not os.path.isfile(os.path.join(src, "cues.toml")):
            raise SystemExit(f"{slug} has no complete set of clips staged: run make (again) first.")
        dest = os.path.join(COACHES, f"coach-{slug}-local", "cues")
        names = sorted(os.listdir(src))
        for name in names:
            fileio.atomic_copy(os.path.join(src, name), os.path.join(dest, name))
        for name in os.listdir(dest):
            if name not in names:
                os.remove(os.path.join(dest, name))
        print(f"{slug}: kept {len(NUMBERS)} counts and {len(CUES)} cues in {os.path.relpath(dest, ROOT)}")
    return 0


def main(argv):
    global SEEDS
    rerender = "--no-render" not in argv
    argv = [a for a in argv if a != "--no-render"]
    if "--seeds" in argv:   # another batch of takes: --seeds 50-57
        i = argv.index("--seeds")
        lo, hi = (int(x) for x in argv[i + 1].split("-"))
        SEEDS = list(range(lo, hi + 1))
        del argv[i:i + 2]
    only = None
    if "--only" in argv:    # takes of these clips alone, the rest scored from the takes made before: --only ten,go
        i = argv.index("--only")
        only = [x if x in CUES else f"n-{x}" for x in argv[i + 1].split(",")]
        del argv[i:i + 2]
    if not argv or argv[0] not in ("make", "keep"):
        raise SystemExit(__doc__)
    import tomllib
    with open(os.path.join(COACHES, "roster.toml"), "rb") as f:
        roster = tomllib.load(f)
    rest = argv[1:] or [c["slug"] for c in roster["coach"]]
    return make(rest, rerender, only) if argv[0] == "make" else keep(rest)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
