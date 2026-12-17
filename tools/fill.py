"""A draft's short segments held to their seconds by code (`build --fill`).

A segment short of words ends early (draft.layout), and nothing pays the time back, so a session ran short: of 24
recordings of ten minutes or more, the median ran 97 percent of plan and none over 105 (2026-12-16). Here the
layout's own arithmetic holds each such segment to its seconds with quiet, before the lint:

- quiet goes only where a coach stops talking: at the end of a paragraph of coaching, or just after a story;
- a segment of work (one with a go) takes a bare `[hold]`, which keeps its full length however late it starts; any
  other segment takes `[fill]`, which also gives back what the segments before it ran over (draft.hold_mode); held
  sets that would carry the script past its plan are let end early again, the last first;
- a segment whose places can't take its spare time inside the silence limit gets fixed holds as long as the limit
  allows, ends early by the rest, and the words it still wants are said: one ask of a writer, never a stop;
- never the opening (its rules are said once, as written), never inside a story, never a word added or moved, and a
  segment the quiet would give a new issue goes back as written.
"""
import math
import re

import draft
import retime

FAST = 0.05      # a voice may speak this much faster than predicted: the spare time it frees is held too
LEAST = 2.0      # spare seconds under this are left to the segment's tail
LONG = 0.02      # a script laid out this far past its plan is said, with the words to cut
GO = re.compile(r"\[\s*(?:count\s+\d+\s+)?(?:cue\s+)?go\s*\]", re.IGNORECASE)
ONLY_MARKS = re.compile(r"^(?:\s*\[[^\]]*\]\s*)+$")


def _places(paras):
    """The paragraph indexes quiet may follow: coaching or a whole story, never a stretch of reps (a bare hold
    there is refused) or a line of marks alone."""
    return [j for j, p in enumerate(paras)
            if not draft.REPS_RE.search(p) and not ONLY_MARKS.match(p) and draft.MARK_RE.sub("", p).strip()]


def _spread(places, n):
    """`n` of `places`, spread evenly, the last always among them (quiet before the next segment's bell)."""
    if n >= len(places):
        return list(places)
    step = len(places) / n
    return sorted({places[len(places) - 1 - int(k * step)] for k in range(n)})


def _issues(report):
    return {r.index: len(r.clip_issues) + len(r.line_issues) for r in report.rows}


def _long(report, wps):
    """The words to cut when the script is laid out more than LONG past its plan, else 0."""
    if report.drift is not None and report.drift > LONG:
        return round((report.predicted - report.total_seconds) * wps)
    return 0


def fill(text, lint, bed=False):
    """(`text` with its short segments held, {"filled": segments held, "short": {segment: words wanted},
    "long_words": words to cut, or 0}). `lint(segments)` is the build's own lint of a parsed draft, a Report. A
    draft with a segment still empty comes back as it is."""
    tally = {"filled": 0, "short": {}, "long_words": 0, "labels": {}}
    first = lint(draft.parse(text))
    if not first.rows or any(r.words == 0 for r in first.rows):
        return text, tally
    tally["labels"] = {r.index: r.label for r in first.rows}
    limit = draft.max_silence(bed)
    cap = limit - draft.HOLD_ROOM
    # a fixed hold in a segment that ends early sits beside a paragraph break the layout may widen, or the tail
    fixed = math.floor(limit - draft.PARAGRAPH_GAP - max(draft.MAX_EXTRA_GAP, draft.END_TAIL) - 0.1)
    said = sum(r.spoken or 0.0 for r in first.rows)
    wps = sum(r.words for r in first.rows) / said if said else 2.5
    head, segs = retime._split(text)
    wanted, held = {}, set()
    for r in first.rows:
        if r.index == 1 or r.spoken is None:
            continue
        seg = segs[r.index - 1]
        written = "\n".join(seg["lines"])
        if draft.FILL_RE.search(written) or any(not m.group(1) for m in draft.HOLD_RE.finditer(written)):
            continue   # held already
        spare = r.seconds - r.spoken * (1 - FAST)
        if spare < LEAST + draft.END_TAIL:
            continue
        paras = retime._paras(seg["lines"])
        places = _places(paras)
        if not places:
            wanted[r.index] = spare
            continue
        need = math.ceil(spare / cap)
        if need <= len(places):
            mark = "[hold]" if GO.search(written) else "[fill]"
            for j in _spread(places, need):
                paras[j] = paras[j].rstrip() + " " + mark
            held.add(r.index)
        else:   # too few places: each as long as the limit allows, and the rest said as words
            for j in places:
                paras[j] = paras[j].rstrip() + f" [hold {fixed}s]"
            wanted[r.index] = spare - len(places) * fixed
        seg["paras"] = paras
    if not any(s["paras"] is not None for s in segs):
        tally["short"] = {i: round(s * wps) for i, s in wanted.items() if s > LEAST + draft.END_TAIL}
        tally["long_words"] = _long(first, wps)
        return text, tally
    report = lint(draft.parse(retime._join(head, segs)))
    before, after = _issues(first), _issues(report)
    worse = [i for i in after if after[i] > before.get(i, 0) and segs[i - 1]["paras"] is not None]
    for i in worse:   # quiet that broke something here (a time check, the sides): the segment as written
        segs[i - 1]["paras"] = None
        held.discard(i)
        row = first.rows[i - 1]
        wanted[i] = row.seconds - (row.spoken or 0.0)
    if worse:
        report = lint(draft.parse(retime._join(head, segs)))
    # a held set keeps its full length however late it starts, so the lateness it used to pay back goes to the total:
    # while that runs the script past its plan (and past where it was), the last held sets end early again
    ceiling = max(LONG, first.drift or 0.0)
    sets = [i for i in sorted(held, reverse=True) if GO.search("\n".join(segs[i - 1]["lines"]))]
    while sets and report.drift is not None and report.drift > ceiling:
        i = sets.pop(0)
        segs[i - 1]["paras"] = None
        held.discard(i)
        report = lint(draft.parse(retime._join(head, segs)))
    tally["filled"] = len(held)
    tally["short"] = {i: round(s * wps) for i, s in sorted(wanted.items()) if s > LEAST + draft.END_TAIL}
    tally["long_words"] = _long(report, wps)
    if not any(s["paras"] is not None for s in segs):
        return text, tally
    return retime._join(head, segs), tally


def said(tally):
    """What a fill did, in lines for the build's report; "" when it did nothing. The words wanted are a warning: one
    ask of a writer, never a stop."""
    lines = []
    if tally["filled"]:
        lines.append(f"Fill: held {tally['filled']} segment{'s' if tally['filled'] != 1 else ''} to their seconds.")
    for i, n in tally["short"].items():
        label = tally.get("labels", {}).get(i, "")
        lines.append(f"Fill: #{i}{' ' + label if label else ''}: about {n} more words.")
    if tally["long_words"]:
        lines.append(f"Fill: the script runs long: cut about {tally['long_words']} words.")
    return "\n".join(lines)
