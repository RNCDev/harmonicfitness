"""A segmented workout draft: its format, and how its segments sit on the plan's clock.

Draft format: each segment starts with a marker line
    @@ <seconds> | <label>
followed by the spoken text. Inside the text, [pause 3s] inserts that much silence
(also [pause 500ms]; at most ten seconds), [chime] rings the segment bell at
that point, for example when work starts in a forty-five-and-fifteen interval, and
[hold] marks a stretch of timed work: [hold 6s] is exactly that much silence, and a bare [hold]
takes an equal share of its segment's spare time, so a segment with a bare hold keeps its full
planned length. A segment with only fixed holds ends early like any other. The lint refuses any
silence longer than MAX_SILENCE, so the coach talks through the work rather than going quiet. For a coach with recorded counts (a
cues/ folder beside its clip), [count 5] plays five, four, three, two, one, a second apart, from where it
sits; [count 5 go] adds the cue a second after "one" (go, rest, switch, switch sides, stop, hold); and
[cue rest] plays one cue alone. A short count into a cue ([count 3 go]) is said in words by every coach
(counts.spoken_count). [reps 10] marks where a set's reps start: silent, for the lint, which times
the rest of its paragraph against ten of the movement's reps (rep_stretches).

Before the first marker, a draft declares the movements it scripts, once, on one or more
header lines that are never spoken:
    movements: goblet squat, dumbbell floor press, dead bug, box breathing
`./harmonicfitness build` checks them against the menu `./harmonicfitness brief --save` wrote beside
the draft (`menu_path`).

A block draft has the header line `clock: blocks`: each segment is then a block of fixed length, marked
    @@ <seconds> | <kind> [movement id] [set number] [left|right|first|second] [reps=N] | <label>
the kind one of talk, rest, work or change; a rest or change names the movement it leads into, and work and change
must name one. Code places every count, cue and quiet (tools/blocks.py), so the only marker is [pause]. A paragraph is a cue
unless wrapped in what else it is, [safety], [setup], [after] (about the set just done), [story] or [extra], each
closed in the same block, none inside another. Any other draft
may hold only [story].

This is the one source of truth for the draft: the lint (tts_build.py) predicts
from it and the render (render.py) lays clips out with it, so they agree.
"""
import os
import re
import errors

MARKER = re.compile(r"^@@\s*(\d+)\s*\|\s*(.*)$")
HEADER = re.compile(r"^movements\s*:\s*(.*)$", re.IGNORECASE)   # the declaration, before the first marker
CLOCK = re.compile(r"^clock\s*:\s*(.*)$", re.IGNORECASE)         # "clock: blocks", beside it: a block draft
# a block's second field; no word or number of the rest of it can be taken for the movement
BLOCK_SPEC = re.compile(r"(?P<kind>talk|rest|work|change)"
                        r"(?: (?!(?:left|right|first|second)(?: |$))(?P<movement>(?=[^ =]*[a-z])[^ =]+))?"
                        r"(?: (?P<set>[1-9]\d*))?(?: (?P<side>left|right|first|second))?(?: reps=(?P<reps>[1-9]\d*))?")
DRAFT_SUFFIX = ".draft.txt"
PAUSE_RE = re.compile(r"\[\s*pause(?:\s+(\d+(?:\.\d+)?)\s*(ms|s)?)?\s*\]", re.IGNORECASE)
CHIME_RE = re.compile(r"\[\s*chime\s*\]", re.IGNORECASE)
HOLD_RE = re.compile(r"\[\s*hold(?:\s+(\d+(?:\.\d+)?)\s*(ms|s)?)?\s*\]", re.IGNORECASE)
# [fill] is code's own quiet (build --fill, tools/fill.py), never a writer's: a bare hold that also gives back what the
# segments before it ran over, so its segment ends on the session's clock rather than its own (hold_mode, layout).
FILL_RE = re.compile(r"\[\s*fill\s*\]", re.IGNORECASE)
# Counts and cues: a coach's recorded clips, laid on a beat (counts.py holds the clips). Matched loosely, so a
# misspelled one ("[count five]") is still a marker the lint names, not text a voice would read.
COUNT_RE = re.compile(r"\[\s*count\b[^\]]*\]", re.IGNORECASE)
CUE_RE = re.compile(r"\[\s*cue\b[^\]]*\]", re.IGNORECASE)
# [reps 10] says where a set's reps start: the lint times the rest of its paragraph against ten reps of the
# movement the segment names, and takes their quiet out of the segment's word budget. Never spoken, no sound.
REPS_RE = re.compile(r"\[\s*reps\b[^\]]*\]", re.IGNORECASE)
REPS_PARTS = re.compile(r"\[reps (\d+)\]")
REPS_TALK = 0.5   # house default: the share of a set's rep time its cues fill; the rest is quiet between them
MARK_RE = re.compile("|".join(r.pattern for r in (PAUSE_RE, CHIME_RE, HOLD_RE, FILL_RE, COUNT_RE, CUE_RE, REPS_RE)),
                     re.IGNORECASE)
# [story] ... [/story] wraps the listener's content (a result, a quiz, a serial beat): never spoken, stripped before
# the voice and the timing see the text, so it changes nothing in the audio. The menu check and the written-countdown
# check skip what it holds, since a story may name a movement ("her deadlift record") or count down ("ten, nine,
# eight, liftoff") without coaching it; so a story may hold no timing marker ([hold], [count], [cue], [chime]),
# and stays inside one segment (story_problems).
STORY_TAG_RE = re.compile(r"\[\s*/?\s*story\s*\]", re.IGNORECASE)
# what a paragraph of a block draft is, in tags never spoken; unwrapped, it's a cue. Stripped wherever story tags are,
# but only STORY_TAG_RE marks a story: the checks read past a story's words, never another role's.
ROLE_TAG_RE = re.compile(r"\[\s*(/?)\s*(safety|setup|after|story|extra)\s*\]", re.IGNORECASE)
CHIME = "[chime]"   # a span whose text is this rings the bell instead of speaking
HOLD = "[hold]"     # a span whose text is this takes a share of the segment's spare time as silence
FILL = "[fill]"     # written by build --fill only; laid out as a bare HOLD that pays back lateness (hold_mode)
NUMBER_WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
CUE_NAMES = ("go", "rest", "switch", "switch sides", "stop", "hold")
COUNT_MIN, COUNT_MAX = 2, 10
BEAT = 1.0          # seconds from one count's start to the next, and from "one" to the cue
_CUE = "(" + "|".join(c.replace(" ", r"\s+") for c in sorted(CUE_NAMES, key=len, reverse=True)) + ")"
COUNT_PARTS = re.compile(r"\[count (\d+)(?: " + _CUE + r")?\]")
CUE_PARTS = re.compile(r"\[cue " + _CUE + r"\]")
PAUSE_DEFAULT, PAUSE_MAX = 0.35, 10.0   # seconds: a bare [pause], and the longest one
PARAGRAPH_GAP = 0.35                    # least silence between paragraphs within a segment
MAX_CLIP = 22.0                         # longest a paragraph may speak, in seconds
CHIME_SECONDS = 0.6                     # bell plus quiet that opens each segment after the first

# Timing. A segment's spare time widens its paragraph breaks (up to MAX_EXTRA_GAP each)
# and leaves a short tail; past that it ends early rather than going quiet, so the
# workout runs a little under plan instead of padding with silence. A segment with a
# A bare [hold] is the exception: timed work needs its full length, so all its spare
# time becomes silence at its bare holds. Only the total is held to plan, within
# TOTAL_TOLERANCE; a segment is flagged only when far off (a held one never as short).
END_TAIL = 1.5          # seconds of spare time kept at a segment's end, at most
MAX_EXTRA_GAP = 1.5     # most spare time added to any one paragraph break
MAX_SILENCE = 8.0       # the longest silence a listener hears before it sounds like a dropped earbud
BED_MAX_SILENCE = 20.0  # with the pulse bed on (settings.toml `bed = "pulse"`), a quiet stretch ticks, so it may run longer
TOTAL_TOLERANCE = 0.05  # the whole workout may run this fraction over or under plan
# a plan over the request by this much is the length asked for: a listener doesn't mind (the maintainer, 2026-12-26),
# and planning again costs about 2 cents. At most this share of the request, so a short workout keeps most of
# TOTAL_TOLERANCE. The site's copy is web/webapp/clock.py.
OVER = 15
OVER_SHARE = 0.01
MIN_FILL, MAX_FILL = 0.80, 1.10   # a segment outside these (speech over planned seconds) is flagged


def over_ok(total, want):
    """Whether a plan of `total` seconds is the `want` asked for, or over it by no more than a listener would mind
    (OVER); never short."""
    return 0 <= total - want <= min(OVER, want * OVER_SHARE)


def is_blocks(text):
    """Whether the draft's header says `clock: blocks`. Known by that line alone, never by an environment variable."""
    for line in text.splitlines():
        if MARKER.match(line.strip()):
            break
        m = CLOCK.match(line.strip())
        if m and m.group(1).strip().lower() == "blocks":
            return True
    return False


def _block(seg):
    """A block segment's fields, from its marker's `<spec> | <label>`; refused when they can't be read."""
    spec, bar, label = seg["label"].partition("|")
    m = BLOCK_SPEC.fullmatch(" ".join(spec.split()))
    if not bar or not m:
        raise errors.DraftError(f"Line {seg['start']}: write a block as \"@@ <seconds> | <kind> [movement id] "
                                "[set number] [left|right|first|second] [reps=N] | <label>\", the kind talk, rest, "
                                "work or change.")
    if m["kind"] in ("work", "change") and not m["movement"]:
        raise errors.DraftError(f"Line {seg['start']}: a {m['kind']} block names its movement.")
    return {"label": label.strip(), "kind": m["kind"], "movement": m["movement"] or "", "set": int(m["set"] or 0),
            "side": m["side"] or "", "reps": int(m["reps"]) if m["reps"] else None}


def _no_roles(seg):
    """Refuse a block draft's role tag (all but [story]) in any other draft, where it would be stripped unseen."""
    for lineno, line in seg["lines"]:
        for m in ROLE_TAG_RE.finditer(line):
            if m.group(2).lower() != "story":
                raise errors.DraftError(f"Line {lineno}: {m.group(0)} is for a block draft (\"clock: blocks\"); "
                                        "take it out.")


def role_lines(seg, joiner=" "):
    """[(role, text)] for a block's paragraphs, in order, a paragraph's own lines joined by `joiner`. A blank line ends
    one, and so does a role tag, so a wrapped sentence is its own even with no blank line by it; an empty wrapper (a
    story still to be written) is none. Refuses a tag left open, closed unopened or inside another, and any other
    marker but [pause]: a misread role could drop a safety line, and code places the timing."""
    out, buf, opened = [], [], None   # opened: (role, its line)

    def end():
        if buf:
            out.append((opened[0] if opened else "cue", joiner.join(buf)))
            buf.clear()

    for lineno, line in seg["lines"]:
        if not line.strip():
            end()
            continue
        parts = ROLE_TAG_RE.split(line)   # text, then (slash, role, text) for each tag
        for k in range(0, len(parts), 3):
            left = PAUSE_RE.sub("", parts[k])
            if "[" in left or "]" in left:
                raise errors.DraftError(f"Line {lineno}: in a block draft the only brackets are [pause] and the roles "
                                        "[safety], [setup], [after], [story] and [extra]; code places the counts, "
                                        "cues, holds and chimes.")
            if parts[k].strip():
                buf.append(parts[k].strip())
            if k + 1 == len(parts):
                break
            end()
            closing, role = parts[k + 1], parts[k + 2].lower()
            if not closing and not opened:
                opened = (role, lineno)
            elif closing and opened and opened[0] == role:
                opened = None
            else:
                why = f"with [{opened[0]}] still open" if opened else "with nothing open"
                raise errors.DraftError(f"Line {lineno}: [{closing}{role}] {why}; close each role before the next.")
    end()
    if opened:
        raise errors.DraftError(f"Line {opened[1]}: [{opened[0]}] is never closed; end it with [/{opened[0]}] in the "
                                "same block.")
    return out


def parse(text):
    """The draft's segments: {"seconds", "label", "lines", "start"}, a block draft's with _block's fields too."""
    segments, current, clocked = [], None, is_blocks(text)
    for lineno, line in enumerate(text.splitlines(), 1):
        m = MARKER.match(line.strip())
        if m:
            if int(m.group(1)) < 1:
                raise errors.DraftError(f"Line {lineno}: a segment of {m.group(1)} seconds; every @@ segment needs at "
                                 "least 1 second on the plan's clock.")
            current = {"seconds": int(m.group(1)), "label": m.group(2).strip(),
                       "lines": [], "start": lineno}
            segments.append(current)
        elif current is None:
            clock = CLOCK.match(line.strip())
            if clock and clock.group(1).strip().lower() != "blocks":
                raise errors.DraftError(f"Line {lineno}: the only clock is \"clock: blocks\".")
            if line.strip() and not clock and not HEADER.match(line.strip()):
                raise errors.DraftError(f"Line {lineno}: text before the first @@ marker "
                                 "(only a movements: or clock: line may come first).")
        else:
            current["lines"].append((lineno, line))
    if not segments:
        raise errors.DraftError("No @@ segment markers found.")
    for seg in segments:
        if clocked:
            seg.update(_block(seg))
            role_lines(seg)   # refused here, so every reader of a block draft gets one that reads
        else:
            _no_roles(seg)
    return segments


def tolerance_arg(text):
    """--tolerance as argparse reads it: a fraction from 0 to 0.5 (nan, a negative or more than half is refused)."""
    import argparse
    import math
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or not 0 <= value <= 0.5:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a fraction from 0 to 0.5 (0.05 is five percent)")
    return value


def declared(text):
    """The movements the draft's header declares, in order, as written: every `movements:` line
    before the first marker, split on commas."""
    out = []
    for line in text.splitlines():
        if MARKER.match(line.strip()):
            break
        m = HEADER.match(line.strip())
        if m:
            out += [w.strip() for w in m.group(1).split(",") if w.strip()]
    return list(dict.fromkeys(out))


REST_LABEL = re.compile(r"^\s*rest\b", re.IGNORECASE)
TALK = "Talk and changeovers"


def forms(names):
    """[(display name, patterns)] from [(display name, [names it goes by])], for belongs()."""
    return [(shown, [re.compile(r"(?<![a-z])" + re.escape(" ".join(n.lower().replace("-", " ").split()))
                                + r"(?:e?s)?(?![a-z])") for n in known if n.strip()]) for shown, known in names]


def belongs(label, known):
    """(what, kind) a segment's label puts it under: the movement it names first ("movement"), the rests when it starts
    "Rest" ("rest"), else the talk ("talk"). `known` is forms()'."""
    label = " ".join(label.lower().replace("-", " ").split())
    if REST_LABEL.match(label):
        return "Rests", "rest"
    hits = [(m.start(), -m.end(), shown) for shown, pats in known for pat in pats for m in [pat.search(label)] if m]
    return (min(hits)[2], "movement") if hits else (TALK, "talk")


def second_sides(blocks):
    """Which of a block draft's blocks are a set's second side, by index: work right after a change, all three for one
    movement. Takes parsed segments or a build record's `blocks` rows, which carry no set or side."""
    return {i for i in range(2, len(blocks))
            if [b["kind"] for b in blocks[i - 2:i + 1]] == ["work", "change", "work"]
            and len({b["movement"] for b in blocks[i - 2:i + 1]}) == 1}


def shown(movement, names):
    """A block's movement id as `names` (forms' input) shows it."""
    return next((name for name, known in names if movement in known), movement.replace("-", " ").capitalize())


def summary(text, names):
    """The plan a draft holds, from its own segments, so its times always add up: one row per movement in the
    order it first comes, then its rests, then the talk between (welcome, setups, changeovers). `names` is [(display name, [names it goes by])] for the declared movements; a segment belongs to the
    movement its label names first, a label starting "Rest" to the rests, any other to the talk. A block draft's go by
    kind instead: work to its movement, a set's two sides counted as one set; a change's time to the rests. Returns
    {"rows": [{"what", "kind" ("movement", "rest" or "talk"), "segments", "seconds"}], "seconds": total}."""
    known, rows = forms(names), {}
    segments = parse(text)
    second = second_sides(segments) if is_blocks(text) else set()
    for i, seg in enumerate(segments):
        block = seg.get("kind")
        if not block:
            what, kind = belongs(seg["label"], known)
        elif block == "work":
            what, kind = shown(seg["movement"], names), "movement"
        else:
            what, kind = (TALK, "talk") if block == "talk" else ("Rests", "rest")
        row = rows.setdefault(what, {"what": what, "kind": kind, "segments": 0, "seconds": 0})
        row["segments"] += 0 if block == "change" or i in second else 1
        row["seconds"] += seg["seconds"]
    order = {"movement": 0, "rest": 1, "talk": 2}
    out = sorted(rows.values(), key=lambda r: order[r["kind"]])   # stable: movements keep the order they come in
    return {"rows": out, "seconds": sum(r["seconds"] for r in out)}


def summary_lines(plan):
    """The plan as a small Markdown table: what, how many sets (or rests), and time."""
    def clock(sec):
        return f"{sec // 60}:{sec % 60:02d}"
    out = ["| | Sets | Time |", "|---|---|---|"]
    for r in plan["rows"]:
        count = "" if r["kind"] == "talk" else str(r["segments"])
        out.append(f"| {r['what']} | {count} | {clock(r['seconds'])} |")
    out.append(f"| **Total** | | **{clock(plan['seconds'])}** |")
    return out


def is_smoke(path):
    """Whether `path` is the engine's smoke test (knowledge/smoke-test.draft.txt), known by its place, never by
    its name: it's the one draft that builds without a menu."""
    import paths
    try:
        return os.path.realpath(path) == os.path.realpath(paths.SMOKE_DRAFT)
    except OSError:
        return False


def stem(path):
    """A draft's path without `.draft.txt` (or its one extension): the brief, the menu and the draft
    share it."""
    return path[:-len(DRAFT_SUFFIX)] if path.endswith(DRAFT_SUFFIX) else os.path.splitext(path)[0]


def menu_path(path):
    """Where the menu for a draft (or a stem) lives: `<stem>.menu.json` beside it."""
    return stem(path) + ".menu.json"


def brief_path(path):
    return stem(path) + ".brief.md"


def unstory(text):
    """`text` with its [story] tags and a block draft's other role tags taken out (they're never spoken)."""
    return " ".join(ROLE_TAG_RE.sub(" ", text).split()) if ROLE_TAG_RE.search(text) else text


def story_split(seg):
    """(coaching text, [story texts], problems) for a segment: what lies outside [story] ... [/story], each
    story's text, and what's wrong with the tags (one left open, a close with no open, a story inside a story,
    a timing marker inside a story). Lines are joined with newlines, so each part keeps its sentences. With any
    problem, the whole segment comes back as coaching and no story is skipped."""
    text = "\n".join(line for _, line in seg["lines"])
    coaching, stories, problems, at, inside = [], [], [], 0, False
    for m in STORY_TAG_RE.finditer(text):
        closing = "/" in m.group(0)
        if inside and not closing:
            problems.append("a [story] inside another story; close the first with [/story]")
            continue   # the open story carries on
        if not inside and closing:
            problems.append("a [/story] with no [story] before it")
            continue
        (stories if inside else coaching).append(text[at:m.start()])
        inside, at = not closing, m.end()
    (stories if inside else coaching).append(text[at:])
    if inside:
        problems.append("a [story] that's never closed; end it with [/story] in the same segment")
    for story in stories:
        for m in MARK_RE.finditer(story):
            if not PAUSE_RE.fullmatch(m.group(0)):
                problems.append(f"{m.group(0)} inside a [story]: a story carries the listener's content, never the "
                                "timing; close the story before the work's markers")
                break
    if problems:   # fail safe: with the tags wrong, every word is checked as coaching
        return unstory_lines(text), [], problems
    return unstory_lines("\n".join(coaching)), stories, problems


def unstory_lines(text):
    """`text` with its role tags taken out, line by line (so sentences keep their breaks)."""
    return "\n".join(unstory(line) for line in text.split("\n"))


def paragraphs(lines):
    out, buf = [], []
    for _, line in lines + [(0, "")]:
        if line.strip() and not unstory(line).strip():
            continue   # a line of only a role tag ([story], [/setup]) is no paragraph break
        line = unstory(line)
        if line.strip():
            buf.append(line.strip())
        elif buf:
            out.append(" ".join(buf))
            buf = []
    return out


def spans(paragraph):
    """Split a paragraph at [pause], [chime] and [hold] markers: [(text, seconds of silence
    after)]. Text may be empty (a leading pause), CHIME for the bell or HOLD for a hold."""
    out, last = [], 0
    for m in MARK_RE.finditer(paragraph):
        text = paragraph[last:m.start()].strip()
        last = m.end()
        if REPS_RE.fullmatch(m.group(0)):   # timing for the lint only: the render hears nothing here
            if text:
                out.append((text, 0.0))
            continue
        if FILL_RE.fullmatch(m.group(0)):   # code's quiet: a bare hold to every reader of the plan
            if text:
                out.append((text, 0.0))
            out.append((HOLD, 0.0))
            continue
        if COUNT_RE.fullmatch(m.group(0)) or CUE_RE.fullmatch(m.group(0)):
            if text:
                out.append((text, 0.0))
            out.append(("[" + " ".join(m.group(0)[1:-1].lower().split()) + "]", 0.0))   # "[count 5 go]"
            continue
        for mark_re, mark in ((CHIME_RE, CHIME), (HOLD_RE, HOLD)):
            got = mark_re.fullmatch(m.group(0))
            if got:
                if text:
                    out.append((text, 0.0))
                fixed = 0.0
                if mark == HOLD and got.group(1):
                    fixed = float(got.group(1)) / (1 if (got.group(2) or "s").lower() == "s" else 1000)
                out.append((mark, fixed))   # a fixed hold is that much silence; a bare one shares the spare
                break
        else:
            mark = None
        if mark:
            continue
        num, unit = m.group(1), (m.group(2) or "").lower()
        secs = PAUSE_DEFAULT if num is None else float(num) / (1 if unit == "s" else 1000)
        if not text and out:
            out[-1] = (out[-1][0], min(out[-1][1] + secs, PAUSE_MAX))
        else:
            out.append((text, min(secs, PAUSE_MAX)))
    tail = paragraph[last:].strip()
    if tail or not out:
        out.append((tail, 0.0))
    return out


def rep_stretches(seg):
    """[(reps or None, the marker as written, the segment's text before it, the spans after it)] for each
    [reps N] in a segment, in order. A stretch runs from its marker to the end of its paragraph (or to the next
    [reps]); reps is None for a marker that isn't [reps N] with N a numeral."""
    out, before = [], []
    for para in paragraphs(seg["lines"]):
        marks = list(REPS_RE.finditer(para))
        for k, m in enumerate(marks):
            end = marks[k + 1].start() if k + 1 < len(marks) else len(para)
            got = REPS_PARTS.fullmatch(" ".join(m.group(0)[1:-1].lower().split()).join("[]"))
            out.append((int(got.group(1)) if got else None, m.group(0),
                        " ".join(before + [para[:m.start()]]), spans(para[m.end():end])))
        before.append(para)
    return out


def spoken(text):
    """True for a span the voice speaks (not a bare pause, the bell, a hold, a count or a cue)."""
    return bool(text) and text not in (CHIME, HOLD) and not is_mark(text)


def is_mark(text):
    """A count or cue span, as spans() writes it ("[count 5 go]", "[cue rest]"), well formed or not."""
    return text.startswith(("[count", "[cue")) and text.endswith("]")


def count_of(text):
    """(N, cue or None) for a well-formed count span, else None."""
    m = COUNT_PARTS.fullmatch(text)
    return (int(m.group(1)), m.group(2)) if m else None


def cue_of(text):
    m = CUE_PARTS.fullmatch(text)
    return m.group(1) if m else None


def mark_issue(text):
    """What's wrong with a count or cue span, or None."""
    if text.startswith("[cue"):
        return None if cue_of(text) else (f"{text}: the cues are " + ", ".join(CUE_NAMES) + " ([cue rest])")
    got = count_of(text)
    if not got:
        return (f"{text}: write a count as [count N] or [count N cue], N a numeral from {COUNT_MIN} to {COUNT_MAX} "
                "and the cue one of " + ", ".join(CUE_NAMES) + " ([count 5 go])")
    if not COUNT_MIN <= got[0] <= COUNT_MAX:
        return f"{text}: a count runs from {COUNT_MIN} to {COUNT_MAX}"
    return None


def mark_pieces(text):
    """A well-formed count or cue as the clips it plays, in order: [(clip name, beat)], where beat is the
    seconds the clip's slot lasts (BEAT for a number with something after it, so the next starts on the
    beat) or None (the slot is the clip itself). `[count 3 go]`: three, two, one on the beat, then go."""
    cue = cue_of(text)
    if cue:
        return [(cue, None)]
    n, cue = count_of(text)
    nums = [NUMBER_WORDS[k - 1] for k in range(n, 0, -1)]
    return [(w, BEAT if cue or i < n - 1 else None) for i, w in enumerate(nums)] + ([(cue, None)] if cue else [])


def mark_words(text):
    """What a count or cue says, for the transcript: "Three, two, one, go." """
    words = [name for name, _ in mark_pieces(text)]
    return ", ".join(words).capitalize() + "."


def holds(seg):
    """(bare holds, all holds) in a segment: the bare ones share its spare time and keep the segment its
    full length (is_held); a fixed hold is only its own seconds."""
    marks = [secs for para in plan(seg) for text, secs in para if text == HOLD]
    return sum(secs == 0 for secs in marks), len(marks)


def is_held(seg):
    """Whether the segment keeps its full length: it has a bare [hold] to spend its spare time in."""
    return holds(seg)[0] > 0


def hold_mode(seg):
    """How the layout keeps a segment's clock: "fill" for one held by code's own quiet ([fill], and no bare [hold] a
    writer wrote), which ends on the session's clock, paying back lateness; True for one held by a bare [hold], which
    keeps its full length however late it starts (timed work); False for one that may end early."""
    text = "\n".join(line for _, line in seg["lines"])
    if FILL_RE.search(text) and not any(not m.group(1) for m in HOLD_RE.finditer(text)):
        return "fill"
    return is_held(seg)


def plan(seg):
    """A segment as paragraphs of spans, exactly as render.py will voice it."""
    return [spans(p) for p in paragraphs(seg["lines"])]


def layout(segments):
    """Lay segments on the clock. `segments` is [(spoken seconds, paragraph breaks,
    planned seconds[, held])]; returns [(extra seconds per break, laid-out seconds)].

    A segment that runs over makes the next ones late, and their spare time pays it
    back; a segment with time to spare widens its breaks, keeps a short tail and ends
    early, unless it is held (has a bare [hold], is_held): then all its spare time is silence at its
    bare holds, and it keeps its planned length however late it starts, so a talk that ran long never
    shortens a timed set or rest; the lateness passes on to the next unheld segments (and past the last,
    into the total). Fixed holds count in its spoken seconds."""
    out, late = [], 0.0
    for spoken_secs, gaps, planned, *rest in segments:
        if rest and rest[0] == "fill":   # code's quiet: it ends on the plan's clock, paying back what it can
            length = max(spoken_secs, planned - late)
            late = max(late + length - planned, 0.0)
            out.append((0.0, length))
            continue
        if rest and rest[0]:   # timed work keeps its planned length: lateness passes on to the next segments
            length = max(spoken_secs, planned)
            late += length - planned
            out.append((0.0, length))
            continue
        slack = max(planned - late - spoken_secs, 0.0)
        extra = min(max(slack - END_TAIL, 0.0) / gaps, MAX_EXTRA_GAP) if gaps else 0.0
        length = spoken_secs + extra * gaps + min(END_TAIL, slack - extra * gaps)
        late = max(late + length - planned, 0.0)
        out.append((extra, length))
    return out


HOLD_ROOM = 1.0   # seconds under the silence limit a held segment's bare holds are kept to, when its breaks can take the rest


def _sounds(text):
    return spoken(text) or is_mark(text) or text == CHIME


def spread_breaks(paras):
    """The paragraph breaks (1 for the one before paragraph 1, ...) a held segment may widen: after the paragraph
    with its first count or cue (the setup before the go stays as written), up to the one with its last bare hold
    (so the lines after it, "ten seconds left", keep their place before the end), and only between two sounds, so
    the widened break never runs into a hold's or a pause's silence."""
    def bare(para):
        return any(text == HOLD and not pause for text, pause in para)
    first_mark = next((j for j, para in enumerate(paras) if any(is_mark(t) for t, _ in para)), -1)
    last_hold = max((j for j, para in enumerate(paras) if bare(para)), default=-1)
    out = []
    for j in range(max(first_mark, 0) + 1, last_hold + 1):
        before, after = paras[j - 1], paras[j]
        if before and after and _sounds(before[-1][0]) and before[-1][1] <= PAUSE_DEFAULT and _sounds(after[0][0]):
            out.append(j)
    return out


def held_quiet(paras, spare, limit=MAX_SILENCE):
    """How a held segment spends its spare seconds: ([extra seconds at each paragraph break], seconds at each bare
    hold). Its bare holds take it all while each stays HOLD_ROOM under `limit`; past that, the rest widens the
    breaks spread_breaks() allows, MAX_EXTRA_GAP each at most, and what they can't take goes back to the holds.
    A voice that runs a little faster than predicted over a long stretch of talk then spreads the time it saved
    through that talk, rather than piling it into one long quiet (9 to 17 s at one hold, 2026-11-03), and the lines
    before a hold ("twenty seconds left") are said nearer their time."""
    n = sum(text == HOLD and not pause for para in paras for text, pause in para)
    extras = [0.0] * max(len(paras) - 1, 0)
    if not n:
        return extras, 0.0
    spare = max(spare, 0.0)
    cap = max(limit - HOLD_ROOM, 0.0)
    if spare / n <= cap:
        return extras, spare / n
    breaks = spread_breaks(paras)
    if not breaks:
        return extras, spare / n
    per = min((spare - n * cap) / len(breaks), MAX_EXTRA_GAP)
    for j in breaks:
        extras[j - 1] = per
    return extras, (spare - per * len(breaks)) / n


def max_silence(bed=False):
    """The longest quiet stretch the lint and the render allow: MAX_SILENCE, or BED_MAX_SILENCE with the pulse
    bed, which ticks softly through any long quiet so it never sounds like a dropped earbud."""
    return BED_MAX_SILENCE if bed else MAX_SILENCE


def silences(paras, extra=0.0, share=0.0, tail=0.0):
    """[(seconds, the words before it)] for each stretch of silence in a segment laid out as the render lays
    it: pauses, fixed holds, `share` seconds at each bare hold, `extra` added to each paragraph break (one
    number for every break, or a list, one a break, as held_quiet() gives it) and `tail` at the end, run together
    until a clip, a count or the bell sounds. The lint calls it on predicted lengths, the render
    (audio.assemble) on the clips it laid out."""
    out, run, before = [], 0.0, ""
    for j, para in enumerate(paras):
        if j:
            run += PARAGRAPH_GAP + (extra[j - 1] if isinstance(extra, (list, tuple)) else extra)
        for text, pause in para:
            if spoken(text) or is_mark(text) or text == CHIME:
                if run > 0:
                    out.append((run, before))
                run, before = 0.0, text if spoken(text) else before
            elif text == HOLD and not pause:
                run += share
            run += pause
    run += tail
    if run > 0:
        out.append((run, before))
    return out


def fill_flag(spoken_secs, planned, min_fill=MIN_FILL, max_fill=MAX_FILL, held=False):
    """"long" or "short" when a segment's speech is far off its slot, else ""; a held
    segment (one with a bare [hold]) is never short, since its silence is planned."""
    fill = spoken_secs / planned if planned else 0.0
    return "long" if fill > max_fill else "short" if fill < min_fill and not held else ""
