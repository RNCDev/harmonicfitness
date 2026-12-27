"""A lone sentence spoken with its neighbour, in one clip (`build --join`).

Phonon reads a clip of one short sentence fast: of 1,341 local takes, 15 percent of one-sentence clips ran under 85
percent of their predicted length against 6.5 percent of clips of three sentences or more, every seed of a line about
as fast as the next and a slower setting hardly moving it, while the same line spoken after a sentence of its own
paragraph came out at an even pace (2026-12-20, by ear too). Most coaching is one sentence a paragraph, so here a
lone sentence joins the paragraph before it (or, opening its segment, the one after) and is spoken with it.

Only a plain paragraph break goes: never one beside a marker ([hold], [pause], a count or cue), a [reps] set, a
story, or a segment whose breaks the layout widens with its spare time (an unheld segment with time to spare),
where the breaks space the coaching out. No word changes, and a segment the lint likes less goes back as written.
A web coach's lines stay as written: its service wasn't measured, and every clip re-rendered there is billed.

In a block draft a sentence joins only one of its own role beside it (join_roles).
"""
import itertools
import re

import blocks
import draft
import retime

SENTENCE = re.compile(r"(?<=[.!?])[\"')]*\s+")
MOST = 4          # sentences a clip is joined up to (of three or four, 3.7 percent rushed; of five or more, none)
END_TAIL = draft.END_TAIL


def _sentences(text):
    return len([s for s in SENTENCE.split(text) if s.strip()])


def _plain(para):
    """A paragraph of coaching alone: no story, no marker."""
    return not retime._is_story(para) and not draft.MARK_RE.search(para) and bool(para.strip())


def _ends_spoken(para):
    """The paragraph ends on words (not a marker or a pause after them), so a sentence after it joins that clip."""
    if retime._is_story(para) or draft.REPS_RE.search(para):
        return False
    last = draft.spans(para)[-1]
    return draft.spoken(last[0]) and last[1] == 0


def _starts_spoken(para):
    if retime._is_story(para) or draft.REPS_RE.search(para):
        return False
    return draft.spoken(draft.spans(para)[0][0])


def _clip(para, last=True):
    """The clip at the paragraph's end (or start) that a joined sentence becomes part of."""
    spans = draft.spans(para)
    return (spans[-1] if last else spans[0])[0]


def join(paras, fits):
    """`paras` (retime._paras) with each lone one-sentence paragraph joined to its neighbour; how many were.
    `fits(text)`: whether a clip of `text` is short enough to speak."""
    out, n = [], 0
    for p in paras:
        lone = _plain(p) and _sentences(p) == 1
        if lone and out and _ends_spoken(out[-1]):
            clip = _clip(out[-1]) + " " + p
            if _sentences(clip) <= MOST and fits(clip):
                out[-1] = out[-1].rstrip() + " " + p.strip()
                n += 1
                continue
        out.append(p)
    # a lone sentence left at a segment's start joins the paragraph after it
    if len(out) > 1 and _plain(out[0]) and _sentences(out[0]) == 1 and _starts_spoken(out[1]):
        clip = out[0] + " " + _clip(out[1], last=False)
        if _sentences(clip) <= MOST and fits(clip):
            out[:2] = [out[0].strip() + " " + out[1].lstrip()]
            n += 1
    return out, n


# a story keeps its own breaks, and each extra stays one code can use alone
JOINED_ROLES = ("cue", "safety", "setup", "after")


def join_roles(seg, fits):
    """A block's paragraphs, each written in its own role's tags, with lone sentences joined to one of the same role
    beside them; how many were. A talk block is left alone: its breaks are where its spare time goes. So is a set's
    last line, said once ten seconds are left: joined to the talk before it, it would end the set early."""
    out, n = [], 0
    if seg["kind"] == "talk":
        return out, n
    said, last = list(draft.role_lines(seg)), []
    if seg["kind"] == "work" and not seg["reps"] and seg["seconds"] >= blocks.TIME_LEFT_LEAST and len(said) > 1 \
            and said[-1][0] == "cue":
        last = [said.pop()[1]]
    for role, run in itertools.groupby(said, key=lambda line: line[0]):
        paras = [text for _, text in run]
        if role in JOINED_ROLES:
            paras, joined = join(paras, fits)
            n += joined
        out += paras if role == "cue" else [f"[{role}]\n{text}\n[/{role}]" for text in paras]
    return out + last, n


def _worse(report):
    """Each segment's issues and warnings, and whether the total is off: what a join must never add to."""
    return {r.index: len(r.clip_issues) + len(r.soft) + len(r.line_issues) + len(r.times) + len(r.quiets)
            for r in report.rows}


def rejoin(text, lint, fits, voice=None):
    """(`text` with its lone sentences joined, how many were, how many were left as written since the lint liked
    them less joined). `lint(segments)` is the build's own lint, a Report; `fits(text)` whether a clip of `text` is
    short enough. A web coach's draft, or one with no words yet, comes back as it is."""
    if voice is not None and voice.get("backend") == "cloud":
        return text, 0, 0
    first = lint(draft.parse(text))
    if any(r.empty for r in first.rows):
        return text, 0, 0
    head, segs = retime._split(text)
    parsed = draft.parse(text)
    joined = {}
    for i, (seg, row) in enumerate(zip(segs, first.rows), 1):
        if first.blocks:
            paras, n = join_roles(parsed[i - 1], fits)
            if n:
                seg["paras"], joined[i] = paras, n
            continue
        widened = not draft.hold_mode(parsed[i - 1]) and (row.spoken or 0.0) + END_TAIL < row.seconds
        if widened:   # its breaks take its spare time: they space the coaching out
            continue
        paras, n = join(retime._paras(seg["lines"]), fits)
        if n:
            seg["paras"], joined[i] = paras, n
    if not joined:
        return text, 0, 0
    tried = sum(joined.values())
    report = lint(draft.parse(retime._join(head, segs)))
    before, after = _worse(first), _worse(report)
    worse = [i for i in joined if after.get(i, 0) > before.get(i, 0)]
    if worse:
        for i in worse:
            segs[i - 1]["paras"] = None
            del joined[i]
        report = lint(draft.parse(retime._join(head, segs)))
        after = _worse(report)
    if not joined or (report.total_off and not first.total_off) or any(after[i] > before[i] for i in after):
        return text, 0, tried   # never a draft the lint likes less
    n = sum(joined.values())
    return retime._join(head, segs), n, tried - n


def said(n, back=0):
    """What a rejoin did, in a line for the build's report; "" when it did nothing."""
    parts = ([f"{n} spoken with the paragraph beside them"] if n else []) + (
        [f"{back} left alone, since the lint liked the draft less with them joined"] if back else [])
    return "Lone sentences: " + "; ".join(parts) + "." if parts else ""
