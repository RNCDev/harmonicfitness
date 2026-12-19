"""A draft's short segments held to their seconds by code (`build --fill`).

A segment short of words ends early (draft.layout), and nothing pays the time back, so a session ran short: of 24
recordings of ten minutes or more, the median ran 97 percent of plan and none over 105 (2026-12-16). Here the
layout's own arithmetic holds each such segment to its seconds with quiet, before the lint:

- quiet goes only where a coach stops talking: at the end of a paragraph of coaching, or just after a story;
- a segment of work (one with a go) takes a bare `[hold]`, which keeps its full length however late it starts; any
  other segment takes `[fill]`, which also gives back what the segments before it ran over (draft.hold_mode); held
  sets and fixed holds that would carry the script past its plan are let end early again, the fixed holds first;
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
    there is refused) or a line of marks alone, and in a set never its setup before the go: quiet between the
    setup's lines sounds like the go (the listener couldn't tell whether to start or wait, 2026-12-19), so the
    setup stays as written and the quiet goes to the work, as draft.spread_breaks keeps it."""
    go = next((j for j, p in enumerate(paras) if GO.search(p) and not retime._is_story(p)), 0)
    return [j for j, p in enumerate(paras) if j >= go
            and not draft.REPS_RE.search(p) and not ONLY_MARKS.match(p) and draft.MARK_RE.sub("", p).strip()]


def _spread(places, n):
    """`n` of `places`, spread evenly, the last always among them (quiet before the next segment's bell)."""
    if n >= len(places):
        return list(places)
    step = len(places) / n
    return sorted({places[len(places) - 1 - int(k * step)] for k in range(n)})


def _issues(report):
    return {r.index: len(r.clip_issues) + len(r.soft) + len(r.line_issues) for r in report.rows}


def _long(report, wps):
    """The words to cut when the script is laid out more than LONG past its plan, else 0."""
    if report.drift is not None and report.drift > LONG:
        return round((report.predicted - report.total_seconds) * wps)
    return 0


SIDES = re.compile(r"the sides run (\d+) s and (\d+) s")
SWITCH = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)switch(?:\s+sides)?\s*\]|\bswitch(?:es|ing)?\b(?:\s+sides)?",
                    re.IGNORECASE)
CUE = re.compile(r"\[(?:count|cue)\b[^\]]*\]", re.IGNORECASE)


def _switch_breaks(paras, first, second):
    """The paragraph breaks a hold may go at on the shorter side of the first switch, the nearest the switch first:
    the first side runs from its go to the switch, the second from the switch to the next count or cue (or the
    segment's end). [] when there's no switch or no go before it."""
    s = next((j for j, p in enumerate(paras) if not retime._is_story(p) and SWITCH.search(p)), None)
    if s is None:
        return []
    if first < second:
        g = max((j for j in range(s) if GO.search(paras[j]) and not retime._is_story(paras[j])), default=None)
        return [] if g is None else list(range(s, g, -1))
    e = next((j for j in range(s + 1, len(paras)) if CUE.search(paras[j]) and not retime._is_story(paras[j])),
             len(paras))
    return list(range(e, s, -1))


def _with_holds(paras, breaks, each):
    out = list(paras)
    for at in sorted(breaks, reverse=True):   # from the end, so the earlier indexes hold
        if not (at > 0 and retime.LONE.fullmatch(out[at - 1])):
            out.insert(at, f"[hold {each}s]")
    return out if out != paras else None


def _tries(paras, first, second, fixed):
    """Ways to even one set: fixed holds at the shorter side's breaks, fewest and longest first, then shorter
    ones over more breaks (a hold beside other quiet can pass the silence limit)."""
    need = abs(first - second)
    breaks = _switch_breaks(paras, first, second)
    if not breaks or need < LEAST:
        return
    seen = set()
    for k in range(min(len(breaks), math.ceil(need / fixed)), len(breaks) + 1):
        for each in range(min(fixed, math.ceil(need / k)), int(LEAST) - 1, -2):
            if (k, each) in seen or k * each < need / 2:
                continue
            seen.add((k, each))
            got = _with_holds(paras, breaks[:k], each)
            if got is not None:
                yield got


def _counts(row):
    """(a segment's issues that aren't a time check, its time checks): the time checks are placed again after."""
    issues = row.clip_issues + row.soft + row.line_issues
    times = sum('" comes ' in x for x in issues)
    return len(issues) - times, times


def balance(head, segs, report, lint, fixed):
    """Each set whose sides the lint finds unequal given fixed holds on the shorter side: kept where that clears
    an issue other than a time check (those are placed again after, by --retime) and doesn't newly carry the
    script past its total. The report after, and the segments changed."""
    changed = set()
    for _ in range(3):   # a segment with more than one switch is taken a switch at a time
        moved = False
        for r in report.rows:
            found = next((SIDES.search(x) for x in r.soft if SIDES.search(x)), None)
            if not found:
                continue
            seg = segs[r.index - 1]
            was = seg["paras"]
            paras = was if was is not None else retime._paras(seg["lines"])
            for i, new in enumerate(_tries(paras, float(found.group(1)), float(found.group(2)), fixed)):
                if i >= 8:
                    break
                seg["paras"] = new
                after = lint(draft.parse(retime._join(head, segs)))
                if (_counts(after.rows[r.index - 1])[0] < _counts(r)[0]
                        and (not after.total_off or report.total_off)):
                    report, moved = after, True
                    changed.add(r.index)
                    break
                seg["paras"] = was
        if not moved:
            break
    return report, changed


def fill(text, lint, bed=False):
    """(`text` with its short segments held, {"filled": segments held, "short": {segment: words wanted},
    "long_words": words to cut, or 0}). `lint(segments)` is the build's own lint of a parsed draft, a Report. A
    draft with a segment still empty comes back as it is."""
    tally = {"filled": 0, "short": {}, "long_words": 0, "labels": {}, "sides": 0}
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
    # the sides first, on the layout as written: quiet spread over a whole set can widen the gap between them
    first, sided = balance(head, segs, first, lint, fixed)
    base = {i: s["paras"] for i, s in enumerate(segs, 1)}   # a segment's quiet taken back returns here
    wanted, held, pinned = {}, set(), set()
    for r in first.rows:
        if r.index == 1 or r.spoken is None:
            continue
        seg = segs[r.index - 1]
        written = "\n".join(seg["lines"] if seg["paras"] is None else seg["paras"])
        if draft.FILL_RE.search(written) or any(not m.group(1) for m in draft.HOLD_RE.finditer(written)):
            continue   # held already
        spare = r.seconds - r.spoken * (1 - FAST)
        if spare < LEAST + draft.END_TAIL:
            continue
        paras = retime._paras(seg["lines"]) if seg["paras"] is None else list(seg["paras"])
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
            pinned.add(r.index)
        seg["paras"] = paras
    if not any(s["paras"] is not None for s in segs):
        tally["short"] = {i: round(s * wps) for i, s in wanted.items() if s > LEAST + draft.END_TAIL}
        tally["long_words"] = _long(first, wps)
        return text, tally
    report = lint(draft.parse(retime._join(head, segs)))
    before, after = _issues(first), _issues(report)
    worse = [i for i in after if after[i] > before.get(i, 0) and segs[i - 1]["paras"] is not None]
    for i in worse:   # quiet that broke something here (a time check, the sides): the segment as it was
        segs[i - 1]["paras"] = base[i]
        held.discard(i)
        row = first.rows[i - 1]
        wanted[i] = row.seconds - (row.spoken or 0.0)
    if worse:
        report = lint(draft.parse(retime._join(head, segs)))
    # a held set, and a segment given fixed holds, keeps its full length however late it starts, so the lateness it
    # used to pay back goes to the total: while that runs the script past its plan (and past where it was), they end
    # early again, the fixed holds first (a close given five of them took back 43 s of lateness and ran a script from
    # on plan to 5 percent long, 2026-12-17), then the held sets, the last first; one let go wants no more words
    ceiling = max(LONG, first.drift or 0.0)
    sets = [i for i in sorted(held, reverse=True) if GO.search("\n".join(segs[i - 1]["lines"]))]
    undo = sorted(pinned - set(worse), reverse=True) + sets
    while undo and report.drift is not None and report.drift > ceiling:
        i = undo.pop(0)
        segs[i - 1]["paras"] = base[i]
        held.discard(i)
        wanted.pop(i, None)
        report = lint(draft.parse(retime._join(head, segs)))
    report, more = balance(head, segs, report, lint, fixed)   # and any the held layout left uneven
    tally["sides"] = len(sided | more)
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
    if tally.get("sides"):
        lines.append(f"Fill: evened the sides of {tally['sides']} set{'s' if tally['sides'] != 1 else ''} with fixed holds.")
    if tally["long_words"]:
        lines.append(f"Fill: the script runs long: cut about {tally['long_words']} words.")
    return "\n".join(lines)
