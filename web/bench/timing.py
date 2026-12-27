"""Times a finished recording by ear: is each set, side, change and rest as long as its plan says?

    .venv/bin/python web/bench/timing.py <mp3> <build.json> [--json <out.json>]

The take check's recognizer hears the whole MP3 in overlapping windows, so no countdown is split between two, and says
which word a cue is; the sound says when it starts (the end of the quiet before it). Nothing is read off the layout:
the record only gives the plan. For each timed block it prints planned against heard, from the start of the cue that
opens it to the start of the one that ends it, then

    TIMING: pass             every timed block within 1.0 s, and every "three" to its cue within 0.3 s of 3.0 s
    TIMING: fail (<blocks>)  and the numbers of those that aren't, a block with an unheard cue among them, and any cue
                             counted in that no block planned

A cue word said alone that no block planned is listed and fails nothing: it may be coaching.

A counted set is timed by the listener, so it is left out; so is a block no cue opens (the first rest, after the
welcome). An older record has no blocks: its sets' seconds come from their labels ("45 seconds a side") and each is
looked for in its own segment, by the record's timeline; the rests there aren't timed, since no label says when they
end, and the verdict says "sets only": a cue no such set claims (a counted set's go) is listed there, never a fail. Free, and all on this computer. Exit 0 on a pass, 1 on a fail."""
import argparse
import bisect
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import ffmpeg  # noqa: E402
import verify  # noqa: E402
import voices  # noqa: E402

SR = verify.SR
BLOCK_OFF, COUNT, COUNT_OFF = 1.0, 3.0, 0.3   # seconds: the pass limits (docs/script-clock-design.md)
WINDOW, STEP = 24.0, 15.0   # any stretch under eight seconds is whole in at least one window
EDGE = 1.0                  # seconds: a word this near the end of a window may be cut short; the next one hears it whole
FRAME = 0.01                # seconds: how finely a word's start is read
LONE_BEFORE, LONE_AFTER = 0.3, 0.15   # seconds of quiet around a cue word said with no count
SKIP = 20.0                 # seconds off plan past which a cue is taken as unheard, not late
CUES = ("go", "rest", "switch")
LONG = 8.0                  # a silence worth listing (draft.MAX_SILENCE)


def decode(path):
    """The recording as 16-bit mono PCM at SR."""
    return subprocess.run([ffmpeg.exe(), "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                          capture_output=True, check=True).stdout


def recognizer():
    """hear(samples) -> [(word, seconds)], by the take check's own model and settings (engines.listener, which gives
    no times)."""
    import numpy as np
    import onnx_asr
    import onnxruntime
    options = onnxruntime.SessionOptions()
    for k, v in voices.CHECK_SESSION.items():
        options.add_session_config_entry(k, v)
    model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", voices.CHECK_DIR, providers=["CPUExecutionProvider"],
                                quantization=voices.CHECK_QUANT, sess_options=options).with_timestamps()

    def hear(samples):
        with np.errstate(all="ignore"):   # macOS's Accelerate flags its matmul falsely, as in engines.listener
            got = model.recognize(samples, sample_rate=SR)
        out = []
        for token, at in zip(got.tokens, got.timestamps):
            if token[:1] in (" ", "\u2581") or not out:
                out.append([token, float(at)])
            else:
                out[-1][0] += token
        return [(w, at) for word, at in out for w in verify.words(word.replace("\u2581", " "))]
    return hear


class Sound:
    """The recording's level, frame by frame: where it is quiet, and where a word starts."""

    def __init__(self, samples):
        import numpy as np
        n = int(FRAME * SR)
        power = (samples[:len(samples) // n * n].reshape(-1, n) ** 2).mean(axis=1)
        loud = np.flatnonzero(10 * np.log10(power + 1e-12) > verify.QUIET_DB)
        self.seconds = len(samples) / SR
        # the stretches of sound, a gap of three frames or less inside one: [start, end) in seconds
        cuts = np.flatnonzero(np.diff(loud) > 4)
        self.starts = [float(loud[i]) * FRAME for i in ([0, *(cuts + 1)] if len(loud) else [])]
        self.ends = [float(loud[i] + 1) * FRAME for i in ([*cuts, len(loud) - 1] if len(loud) else [])]

    def onset(self, at):
        """The start of the sound nearest `at` (the recognizer's times are coarse), or `at` when words run on."""
        near = [s for s in self.starts if -0.45 <= s - at <= 0.3]
        return min(near, key=lambda s: abs(s - at)) if near else at

    def alone(self, start):
        """Whether the stretch of sound that starts at `start` has quiet on both sides."""
        i = bisect.bisect_left(self.starts, start - FRAME / 2)
        if i >= len(self.starts) or abs(self.starts[i] - start) > FRAME:
            return False
        before = start - self.ends[i - 1] if i else LONE_BEFORE
        after = self.starts[i + 1] - self.ends[i] if i + 1 < len(self.starts) else LONE_AFTER
        return before >= LONE_BEFORE and after >= LONE_AFTER and self.ends[i] - start < 1.0

    def silences(self):
        edges = zip([0.0, *self.ends], [*self.starts, self.seconds])
        return [(a, b - a) for a, b in edges if b - a > LONG]


def cues(heard, sound):
    """[(when, cue word, when its "three" starts or None)] in one window's words: a count into a cue, or a cue word
    alone between two quiets."""
    out, names = [], [w for w, _ in heard]
    for i, (word, at) in enumerate(heard):
        if word not in CUES:
            continue
        start = sound.onset(at)
        if names[max(i - 3, 0):i] == ["three", "two", "one"]:
            out.append((start, word, sound.onset(heard[i - 3][1])))
        elif sound.alone(start):
            out.append((start, word, None))
    return out


def listen(samples, sound):
    """([(when, cue, when "three" starts)], the words of every window) for the whole recording, in order. The same cue
    heard in two windows is one, its count kept if either heard it."""
    hear, found, said = recognizer(), [], []
    at = 0.0
    while at < sound.seconds:
        words = [(w, at + t) for w, t in hear(samples[int(at * SR):int((at + WINDOW) * SR)])
                 if t < WINDOW - EDGE]   # a word cut off by the window's end is whole in the next one
        said.append({"at": at, "words": " ".join(w for w, _ in words)})
        found += cues(words, sound)
        at += STEP
    out = []
    for when, word, three in sorted(found, key=lambda c: c[0]):
        if out and when - out[-1][0] < 0.5 and out[-1][1] == word:
            out[-1] = (out[-1][0], word, out[-1][2] if out[-1][2] is not None else three)
        else:
            out.append((when, word, three))
    return out, said


def match(plan, heard):
    """For each planned (when, cue word), the heard cue it is or None: both kept in order, the same word, the least
    seconds off in all, a cue SKIP seconds away taken as unheard."""
    n, m = len(plan), len(heard)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n:
                continue
            ways = [best[i + 1][j] + SKIP]
            if j < m:
                ways.append(best[i][j + 1])
                if plan[i][1] == heard[j][1]:
                    ways.append(best[i + 1][j + 1] + abs(plan[i][0] - heard[j][0]))
            best[i][j] = min(ways)
    out, i, j = [], 0, 0
    while i < n:
        if j < m and plan[i][1] == heard[j][1] \
                and best[i][j] == best[i + 1][j + 1] + abs(plan[i][0] - heard[j][0]):
            out.append(heard[j])
            i, j = i + 1, j + 1
        elif j < m and best[i][j] == best[i][j + 1]:
            j += 1
        else:
            out.append(None)
            i += 1
    return out


def counted(row):
    return row["kind"] == "work" and re.search(r"\breps?\b", row["label"])


def timed_blocks(rows, heard):
    """(the rows to print for a block record: every block between two cues, with what was heard of each; the heard cues
    the plan claims)."""
    opens = []
    for before, row in zip([None, *rows], rows):
        opens.append({"work": "go", "change": "switch"}.get(row["kind"])
                     or ("rest" if before and before["kind"] == "work" else None))
    want = [(row["at"], word) for row, word in zip(rows, opens) if word]
    got = iter(match(want, heard))
    got = [next(got) if word else None for word in opens]
    out = []
    for i, row in enumerate(rows):
        if not opens[i]:
            continue
        ends = opens[i + 1] if i + 1 < len(rows) else None
        start, end = got[i], got[i + 1] if ends else None
        into = i and not counted(rows[i - 1])   # a counted set ends when the listener's reps do, with no count
        out.append({"n": row["n"], "label": row["label"], "planned": row["planned"], "cue": opens[i],
                    "off": start[0] - row["at"] if start else None, "at": row["at"],
                    "count": start[0] - start[2] if start and start[2] is not None else None, "counted_in": bool(into),
                    "timed": bool(ends) and not counted(row), "heard": end[0] - start[0] if start and end else None,
                    "unheard": [w for w, c in ((opens[i], start), (ends, end)) if w and not c]})
    return out, [c for c in got if c]


def timed_labels(rec, heard):
    """The same for an older record: each set's work, side by side, looked for in its own segment."""
    starts = [row["at"] for row in rec["timeline"]] + [float("inf")]
    out, claimed = [], []
    for i, row in enumerate(rec["timeline"]):
        dose = re.search(r"(\d+) seconds( a side)?", row["label"])
        if not dose or row["label"].lower().startswith("rest"):
            continue
        here = [c for c in heard if starts[i] <= c[0] + 0.1 < starts[i + 1]]
        after = [("go", next((c for c in here if c[1] == "go"), None))]
        for word in ["switch"] * bool(dose[2]) + ["rest"]:
            last = after[-1][1]
            after.append((word, next((c for c in here if c[1] == word and last and c[0] > last[0]), None)))
        claimed += [c for _, c in after if c]
        for (word, start), (end_word, end) in zip(after, after[1:]):
            side = {"go": ", first side", "switch": ", second side"}[word] if dose[2] else ""
            out.append({"n": i + 1, "label": re.split(r",? \d+ seconds", row["label"])[0] + side,
                        "planned": int(dose[1]), "cue": word, "off": None, "at": start[0] if start else row["at"],
                        "count": start[0] - start[2] if start and start[2] is not None else None,
                        "counted_in": word == "go", "timed": True, "heard": end[0] - start[0] if start and end else None,
                        "unheard": [w for w, c in ((word, start), (end_word, end)) if not c]})
        end = after[-1][1]   # the count into the rest, which no row above starts from
        if end:
            out.append({"n": i + 1, "label": "", "planned": None, "cue": "rest", "off": None, "at": end[0],
                        "count": end[0] - end[2] if end[2] is not None else None, "counted_in": True, "timed": False,
                        "heard": None, "unheard": []})
    return out, claimed


def faults(row):
    """What is wrong with one row, as short phrases; none is a pass."""
    out = [f'"{w}" unheard' for w in row["unheard"]]
    if row["counted_in"] and row["count"] is None and row["cue"] not in row["unheard"]:
        out.append(f'count into "{row["cue"]}" unheard')
    if row["count"] is not None and abs(row["count"] - COUNT) > COUNT_OFF:
        out.append(f'"three" to "{row["cue"]}" {row["count"]:.2f} s')
    if row["timed"] and row["heard"] is not None and abs(row["heard"] - row["planned"]) > BLOCK_OFF:
        out.append(f"{row['heard'] - row['planned']:+.1f} s")
    return out


def clock(at):
    return f"{int(at) // 60}:{at % 60:04.1f}"


def report(rows, extra, sound, rec):
    """The lines to print, the last one the verdict, and whether it passed. `extra` is the heard cues no row claims."""
    out = [f"{'#':>3} {'cue at':>8} {'planned':>8} {'heard':>7} {'off':>6} {'count':>6}  block"]
    for row in rows:
        wrong = faults(row)
        timed = row["timed"] and row["heard"] is not None
        if not row["label"] and not wrong:
            continue
        out.append(f"{row['n']:>3} {clock(row['at']):>8} {row['planned'] or '':>8} "
                   + (f"{row['heard']:>7.2f} {row['heard'] - row['planned']:>+6.2f} " if timed else f"{'-':>7} {'-':>6} ")
                   + (f"{row['count']:>6.2f}  " if row["count"] is not None else f"{'-':>6}  ")
                   + (row["label"] or "(its count into the rest)") + (f"  <-- {'; '.join(wrong)}" if wrong else ""))
    timed = [abs(r["heard"] - r["planned"]) for r in rows if r["timed"] and r["heard"] is not None]
    counts = [abs(r["count"] - COUNT) for r in rows if r["count"] is not None]
    offs = [abs(r["off"]) for r in rows if r["off"] is not None]
    unheard = dict.fromkeys(f"\"{w}\" (#{r['n']})" for r in rows for w in r["unheard"][:1])
    out.append("")
    out.append(f"timed blocks: {len(timed)} heard, {sum(t <= BLOCK_OFF for t in timed)} within {BLOCK_OFF:.0f} s, "
               f"{sum(t > 10 for t in timed)} more than ten off, worst {max(timed, default=0):.2f} s off")
    out.append(f"counts: {len(counts)} heard, worst {max(counts, default=0):.2f} s from {COUNT:.1f}")
    if offs:
        out.append(f"cues against the plan's clock: {len(offs)} heard, worst {max(offs):.2f} s off")
    out.append("unheard: " + (", ".join(unheard) or "none"))
    for name, some in (("counted cues nobody planned", [c for c in extra if c[2] is not None]),
                       ("lone cue words nobody planned", [c for c in extra if c[2] is None])):
        out.append(f"{name}: " + (", ".join(f'"{word}" at {clock(at)}' for at, word, _ in some) or "none"))
    long = sound.silences()
    out.append(f"silences over {LONG:.0f} s: " + (", ".join(f"{s:.1f} s at {clock(at)}" for at, s in long) or "none"))
    planned = rec.get("planned_s") or 0
    out.append(f"total: {sound.seconds:.1f} s of {planned} planned, the end tone included")
    bad = [f"#{n}" for n in dict.fromkeys(r["n"] for r in rows if faults(r))]
    sets_only = not rec.get("blocks")   # its labels don't say which other cues were meant
    if not sets_only:
        stray = sum(three is not None for _, _, three in extra)
        bad += [f"{stray} counted nobody planned"] * bool(stray)
    if not timed:
        bad.append("nothing timed")
    notes = ["sets only"] * sets_only + ([", ".join(bad)] if bad else [])
    out.append(f"TIMING: {'fail' if bad else 'pass'}" + (f" ({'; '.join(notes)})" if notes else ""))
    passed = not bad
    return out, passed


def main(argv=None):
    ap = argparse.ArgumentParser(description="Time a recording's sets, rests and countdowns by ear.")
    ap.add_argument("mp3")
    ap.add_argument("record", help="its <name>.build.json")
    ap.add_argument("--json", help="also write what was heard here, every window's words included")
    args = ap.parse_args(argv)
    import numpy as np
    with open(args.record, encoding="utf-8") as f:
        rec = json.load(f)
    if not rec.get("blocks") and not rec.get("timeline"):
        ap.error("this record says neither its blocks nor when its segments start (made before 0.115.0)")
    samples = np.frombuffer(decode(args.mp3), dtype="<i2").astype(np.float32) / 32768
    sound = Sound(samples)
    heard, said = listen(samples, sound)
    rows, claimed = timed_blocks(rec["blocks"], heard) if rec.get("blocks") else timed_labels(rec, heard)
    extra = [c for c in heard if c not in claimed]
    lines, passed = report(rows, extra, sound, rec)
    print("\n".join(lines))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"rows": rows, "cues": heard, "unclaimed": extra, "said": said}, f, indent=1)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
