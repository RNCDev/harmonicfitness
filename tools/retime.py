"""A draft's time checks, placed by code (`build --retime`).

A writer can't hear the clock: "halfway" lands six seconds into a set and "ten seconds left" three seconds before the
rest, the lint refuses both (tts_build.time_said), and a second writer was paid to take them out (293 of them in 28
hosted scripts, 2026-12-16). Here the layout's own arithmetic does it, before the lint:

- a time check the segment has the room for is made true with fixed holds: after "ten seconds left", quiet up to
  the cue; before "halfway" or "twenty seconds down", quiet between the cues since the go;
- a fixed hold that makes a silence a little too long is shortened to fit;
- a time check that can't be placed loses its own sentence or clause ("Halfway there."), when that says nothing else.

Nothing else changes: no word of a story, a cue, a movement or a count, and a segment the edits would leave with a
new issue goes back as it was written. What's still untrue is left to the lint, as before.
"""
import re

import draft
import tts_build

MARK = re.compile(r"\[\s*(?:count|cue)\b[^\]]*\]", re.IGNORECASE)   # where work starts or stops
FIXED = re.compile(r"\[hold (\d+(?:\.\d+)?)s\]", re.IGNORECASE)
LONE = re.compile(r"\s*\[hold (\d+(?:\.\d+)?)s\]\s*", re.IGNORECASE)
ROUNDS = 3      # placing, then taking out what couldn't be placed
PASSES = 6      # each pass places one time check a segment and lays the draft out again
LEAST = 2.0     # no hold shorter than this is placed or left
OVER = 3.0      # a segment may run this far past its seconds for a hold: the next ones' spare time pays it back
SPARE = 3       # a sentence with this many words beside the time said is only the time check
# a word that is a cue or a side: a sentence or clause holding one is never taken out with its time check
KEPT = re.compile(r"\b(?:go|rest|stop|switch|hold|left|right|sides?)\b", re.IGNORECASE)
# "on this side" beside a time check names no side and no cue: it goes with the time check ("Ten seconds left on
# this side."), where "the left side" or "the other side" keeps the sentence
THIS_SIDE = re.compile(r"\b(?:on|for) (?:this|that|your) (?:first )?(?:side|leg|arm)\b", re.IGNORECASE)
SENTENCE = re.compile(r"[^.!?]*[.!?]+[\"')]*\s*|[^.!?]+$")
CLAUSE = re.compile(r"\s*[,;:]\s+")


def _split(text):
    """(the lines before the first segment, [{"at": its @@ line, "lines": its lines as written, "paras": None}])."""
    head, segs = [], []
    for line in text.splitlines():
        if draft.MARKER.match(line.strip()):
            segs.append({"at": line, "lines": [], "paras": None})
        elif segs:
            segs[-1]["lines"].append(line)
        else:
            head.append(line)
    return head, segs


def _paras(lines):
    """A segment's paragraphs: each one line, a story kept whole and as written, from its tag to its closing one."""
    out, buf, story = [], [], False
    for line in lines + [""]:
        opened = "[story]" in line.lower()
        story = story or opened
        if line.strip() or story:
            buf.append(line)
        elif buf:
            out.append("\n".join(buf) if any(_is_story(x) for x in buf) else " ".join(x.strip() for x in buf))
            buf = []
        if "[/story]" in line.lower():
            story = False
    if buf:
        out.append("\n".join(buf))
    return out


def _join(head, segs):
    out = list(head)
    for seg in segs:
        out.append(seg["at"])
        if seg["paras"] is None:
            out += seg["lines"]
        else:
            for p in seg["paras"]:
                out += [p, ""]
    return "\n".join(out).rstrip("\n") + "\n"


def _is_story(para):
    return bool(draft.STORY_TAG_RE.search(para))


def _where(paras, said, nth=None):
    """The paragraph of coaching that says `said`: its `nth` saying (from 0, in order, as the lint counts them: a
    set done a side at a time says "ten seconds left" once a side), else the one that does. None when there's no
    such one, or that paragraph says it twice."""
    hits = [j for j, p in enumerate(paras) if not _is_story(p) for _ in range(p.count(said))]
    if nth is None:
        j = hits[0] if len(hits) == 1 else None
    else:
        j = hits[nth] if 0 <= nth < len(hits) else None
    return j if j is not None and paras[j].count(said) == 1 else None


def _hold(paras, at, secs, cap):
    """`secs` of quiet before paragraph `at`: the fixed hold already there raised, or one placed. The seconds added."""
    if at > 0 and LONE.fullmatch(paras[at - 1]):
        was = float(LONE.fullmatch(paras[at - 1]).group(1))
        now = float(round(min(cap, was + secs)))
        paras[at - 1] = f"[hold {now:.0f}s]"
        return now - was
    secs = float(round(min(cap, secs)))
    if secs < LEAST:
        return 0.0
    paras.insert(at, f"[hold {secs:.0f}s]")
    return secs


def _place(paras, f, room, cap):
    """One refused time check made true with holds in its segment's paragraphs. The seconds added, 0 when it can't."""
    p = _where(paras, f["said"], f.get("nth"))
    if p is None or room < LEAST:
        return 0.0
    if f["kind"] == "left":   # quiet after it, up to the cue
        need = f["want"] - f["got"]
        if need > room:
            need -= f["slack"] - 1.0   # short of the time said, and still inside what the lint allows
        if not f["marked"] or need < LEAST or need > room:
            return 0.0
        for j in range(p, len(paras)):
            if _is_story(paras[j]):
                return 0.0
            m = MARK.search(paras[j], paras[j].find(f["said"]) if j == p else 0)
            if not m:
                continue
            before = paras[j][:m.start()].rstrip()
            held = re.search(FIXED.pattern + r"$", before, re.IGNORECASE)
            if held:   # the hold already before the cue is raised
                now = float(round(min(cap, float(held.group(1)) + need)))
                paras[j] = f"{before[:held.start()]}[hold {now:.0f}s] {paras[j][m.start():]}"
                return now - float(held.group(1))
            if not before and j - 1 > p and LONE.fullmatch(paras[j - 1]):
                return _hold(paras, j, need, cap)
            secs = float(round(min(cap, need)))
            paras[j] = f"{before} [hold {secs:.0f}s] {paras[j][m.start():]}".strip()
            return secs
        return 0.0
    go = max((j for j in range(p + 1) if tts_build.GO_MARK.search(paras[j]) and not _is_story(paras[j])), default=None)
    if go is None or (go == p and paras[p].find(f["said"]) < tts_build.GO_MARK.search(paras[p]).end()):
        return 0.0
    need = f["work"] - 2 * f["got"] if f["kind"] == "half" else f["want"] - f["got"]
    if f["kind"] == "half" and need < 0:   # said late: the quiet goes after it
        need = min(-need, room)
        return _hold(paras, p + 1, need, cap) if p + 1 < len(paras) and not _is_story(paras[p + 1]) else 0.0
    if need < LEAST:
        return 0.0
    if f["kind"] == "half":   # the least quiet that makes it true, when the segment hasn't room for all of it
        least = next((h for h in range(int(need) + 1)
                      if (need - h) / 2 <= 0.7 * max(tts_build.TIME_SLACK[0], 0.2 * (f["work"] + h))), need)
        if room < least:
            return 0.0
        need = min(need, room)
    elif need > room:
        return 0.0
    done, j = 0.0, p
    while need - done >= LEAST and j > go:   # from the time check back toward the go: the gap before each line
        if not LONE.fullmatch(paras[j]):
            done += _hold(paras, j, need - done, cap)
        j -= 1   # a hold placed sits at j, one raised at j - 1: either way the line before is next
    return done


def _hush(paras, secs, before, limit):
    """A silence over the limit that a fixed hold makes: the hold shortened to fit. Whether it was."""
    over = secs - limit + 0.5
    for j, p in enumerate(paras):
        if _is_story(p) or before not in " ".join(p.split()):
            continue
        m = re.search(re.escape(before) + r"\s*" + FIXED.pattern, p, re.IGNORECASE)
        if m:
            now = float(m.group(1)) - over
            if now >= LEAST:
                paras[j] = p[:m.start(1)] + f"{now:.0f}" + p[m.end(1):]
                return True
        elif j + 1 < len(paras) and LONE.fullmatch(paras[j + 1]) and p.rstrip().endswith(before):
            now = float(LONE.fullmatch(paras[j + 1]).group(1)) - over
            if now >= LEAST:
                paras[j + 1] = f"[hold {now:.0f}s]"
                return True
        return False
    return False


def _strip(paras, said, nth=None):
    """The time check's own sentence, or its own clause of a longer one, taken out. Whether it was."""
    p = _where(paras, said, nth)
    if p is None:
        return False
    para, last = paras[p], 0
    for mark in list(draft.MARK_RE.finditer(para)) + [None]:   # the talk between markers, a stretch at a time
        start, end = last, mark.start() if mark else len(para)
        last = mark.end() if mark else end
        if said not in para[start:end]:
            continue
        for m in SENTENCE.finditer(para[start:end]):
            sentence = m.group(0)
            if said not in sentence:
                continue
            kept = _without(sentence, said)
            if kept is None:
                return False
            paras[p] = " ".join(f"{para[:start + m.start()]} {kept} {para[start + m.end():]}".split())
            if not paras[p]:
                del paras[p]
            return True
    return False


def _words(text):
    return re.findall(r"[A-Za-z']+", text)


def _without(sentence, said):
    """`sentence` without its time check: "" when it says nothing else, the other clauses when the time check is
    one of its own, None when the time is woven into what it says."""
    if len(_words(sentence.replace(said, " "))) <= SPARE:
        return None if KEPT.search(THIS_SIDE.sub(" ", sentence.replace(said, " "))) else ""
    body = sentence.rstrip()
    stop = re.search(r"[.!?]+[\"')]*$", body)
    core = body[:stop.start()] if stop else body
    clauses = CLAUSE.split(core)
    mine = [c for c in clauses if said in c]
    if (len(clauses) < 2 or len(mine) != 1 or len(_words(mine[0].replace(said, " "))) > SPARE
            or KEPT.search(THIS_SIDE.sub(" ", mine[0].replace(said, " ")))):
        return None
    rest = ", ".join(c.strip() for c in clauses if c is not mine[0])
    return rest[:1].upper() + rest[1:] + (stop.group(0) if stop else ".") + " "


def _others(report):
    """Each segment's issues that aren't a time check, soft ones too: what an edit here must never add to."""
    return {r.index: len(r.clip_issues) + len(r.soft) - len(r.times) + len(r.line_issues) for r in report.rows}


def _last_first(times):
    """Times said, the latest saying of each first, so taking one out leaves the places of those before it."""
    return sorted(times, key=lambda f: -(f.get("nth") if f.get("nth") is not None else -1))


def retime(text, lint, bed=False, holds=True):
    """(`text` with its time checks placed, {"placed", "taken_out", "left", "shortened"}). `lint(segments)` is the build's own
    lint of a parsed draft, a Report. A draft with no words yet, or none refused, comes back as it is. Where the
    holds placed would carry the script past its total, it's tried again with none, taking out what's untrue
    (all of it was given up before, 2026-12-17)."""
    cap = draft.max_silence(bed) - 1.0   # the longest hold placed: under the silence a listener may hear
    limit = draft.max_silence(bed)
    first = lint(draft.parse(text))
    tally = {"placed": 0, "taken_out": 0, "left": 0, "shortened": 0}
    if any(r.words == 0 for r in first.rows) or not any(r.times or r.quiets for r in first.rows):
        return text, tally
    head, segs = _split(text)
    was = {r.index: _last_first(r.times) for r in first.rows if r.times}

    def paras(i):
        seg = segs[i - 1]
        if seg["paras"] is None:
            seg["paras"] = _paras(seg["lines"])
        return seg["paras"]

    def study():
        return lint(draft.parse(_join(head, segs)))
    report = first
    held: set = set()     # (segment, the time said) a hold was placed for
    gone: dict = {}       # segment: the times said taken out of it once a hold placed for one didn't make it true
    for _ in range(ROUNDS):   # taking one out moves the rest of its set, so what's left is laid out and tried again
        for _ in range(PASSES):
            moved = False
            for r in report.rows:
                if r.times:   # one a pass: "left" first, since the quiet it adds moves the set's halfway
                    f = sorted(r.times, key=lambda f: f["kind"] != "left")[0]
                    if holds and _place(paras(r.index), f, r.seconds - (r.spoken or 0.0) + OVER, cap):
                        held.add((r.index, f["said"], f.get("nth")))
                        moved = True
                for secs, before in r.quiets:
                    moved = _hush(paras(r.index), secs, before, limit) or moved
            if not moved:
                break
            report = study()
            if not any(r.times or r.quiets for r in report.rows):
                break
        out = False
        for r in report.rows:   # what holds couldn't make true loses its sentence
            for f in _last_first(r.times):
                if (r.index, f["said"], f.get("nth")) in held:   # and its hold: the segment as written, without that
                    seg = segs[r.index - 1]   # time said, and the others placed again on the next round's layout
                    seg["paras"] = _paras(seg["lines"])
                    gone.setdefault(r.index, []).append(f["said"])
                    for said in gone[r.index]:
                        _strip(seg["paras"], said)
                    held = {k for k in held if k[0] != r.index}
                    out = True
                    break
                out = _strip(paras(r.index), f["said"], f.get("nth")) or out
        if not out:
            break
        report = study()
        if not any(r.times for r in report.rows):
            break
    before = _others(first)
    for attempt in ("sentences only", "as written"):   # a segment the edits made worse: back, and less each time
        worse = [i for i, n in _others(report).items() if n > before[i]]
        if not worse:
            break
        for i in worse:
            segs[i - 1]["paras"] = _paras(segs[i - 1]["lines"])
            if attempt == "sentences only":
                for f in was.get(i, []):
                    _strip(segs[i - 1]["paras"], f["said"], f.get("nth"))
            else:
                segs[i - 1]["paras"] = None
        report = study()
    if report.total_off and not first.total_off and holds:
        return retime(text, lint, bed, holds=False)   # the holds carried it past its total: take out instead
    if (report.total_off and not first.total_off) or any(n > before[i] for i, n in _others(report).items()):
        return text, tally   # never a draft the lint likes less
    tally["left"] = sum(len(r.times) for r in report.rows)
    for i, seg in enumerate(segs, 1):
        written = _paras(seg["lines"])
        if seg["paras"] is None or seg["paras"] == written:
            seg["paras"] = None   # nothing of it changed: it goes back line for line
            continue
        before, after = (" ".join(p for p in ps if not _is_story(p)) for ps in (written, seg["paras"]))
        still = [f["said"] for f in report.rows[i - 1].times]
        counted = 0
        for said in dict.fromkeys(f["said"] for f in was.get(i, [])):
            gone = before.count(said) - after.count(said)
            counted += max(gone, 0) + (gone <= 0 and said not in still)
            tally["taken_out"] += max(gone, 0)
            tally["placed"] += gone <= 0 and said not in still
        tally["shortened"] += not counted
    return _join(head, segs), tally


def said(tally):
    """What a retime did, in a line for the build's report; "" when it did nothing."""
    parts = [f"{n} {what}" for n, what in ((tally["placed"], "placed with holds"), (tally["taken_out"], "taken out"),
                                          (tally["left"], "left for the writer")) if n]
    if tally["placed"] or tally["taken_out"]:
        return "Time checks: " + ", ".join(parts) + "."
    return "Holds: a fixed hold that made a silence too long was shortened." if tally.get("shortened") else ""
