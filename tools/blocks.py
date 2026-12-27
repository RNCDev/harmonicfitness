"""A block draft's blocks: fixed lengths, each paragraph with a role, for code to place on the clock. Pure: no audio
and no files. The draft's format and its refusals are tools/draft.py's, which can't import this module.

place() decides when everything in one block is heard, and place_all() does it for a whole session. They are only
told how long each phrase takes to say, so the lint (predicted lengths) and the render (the real clips) lay a block out
alike:

    the marks    the cue word that opens the block, its chime, the time checks and the count: never moved
    the spans    the stretches between the marks, where the written lines go, whole and in order
    the quiet    what a span has left over, kept in one or two places and never shared out evenly; only a
                 talk block with those full takes a breath between its paragraphs

"Halfway" is said only where the lines fit around it. Past that, a block too full loses cues, one too quiet gains
extras, and what still misses is reported, never hidden. The opening loses nothing: it holds the made-by-AI line and
today's limits, in the coach's own words, so code can't tell which of its lines those are.

tidy() takes out what a host says that code says itself. check() is the lint: every block held to its time, its quiet
and what a voice can read, before anything is recorded.
"""
import functools
import itertools
import math
import re
from dataclasses import dataclass

import draft

GAP = draft.PARAGRAPH_GAP   # seconds between two things said: a breath
TIGHT = 0.15                # and in a span too full for that, the least that still sounds like two sentences
COUNT = 3                   # "three, two, one", a beat apart, into the next block's cue word
TIME_LEFT_AT = 10           # the time check, this many seconds before the end of the work
TIME_LEFT_LEAST = 30        # in timed work this long; a shorter set is over before it helps
HALFWAY_LEAST = 60          # "halfway" only in work this long, and never into a story
ROOM = 0.05                 # a quiet is filled to this much under the silence limit, so rounding never takes it past
BREATH = 2.0                # the longest break between a talk block's paragraphs, once its quiet has nowhere better
FILL = 0.9                  # the share of a block's talking time a writer is given: a real clip can run a little long
LEAST_WORDS = 3             # a limit under this is no line at all: the block is left to the cue and the count

# No "go", "rest" or "switch" in these: the listener would take it for the cue.
# Each was said clearly by all eight stock coaches, 20 takes each (2026-12-26); Coach Chris's "Last ten seconds." was
# lost by the take check in 15 of 20.
TIME_LEFT = ("Ten seconds left.", "Ten seconds to finish.", "Ten more seconds.", "Just ten seconds more.")
HALFWAY = ("That's halfway.", "Halfway there.", "You're halfway through.")


@dataclass(frozen=True)
class Line:
    role: str   # "cue", or the wrapper's: safety, setup, after, story, extra
    text: str   # as written, [pause] and all, without the wrapper


def is_blocks(text):
    return draft.is_blocks(text)


def lines(seg):
    """One Line per paragraph of a parsed block segment (draft.role_lines)."""
    return [Line(role, text) for role, text in draft.role_lines(seg)]


@dataclass(frozen=True)
class Item:
    at: float       # seconds from the block's start
    seconds: float
    kind: str       # cue, chime, count, time or line
    text: str


@dataclass(frozen=True)
class Placement:
    items: list[Item]
    added: list[Line]     # the extras used
    dropped: list[Line]   # the cues given up
    over: float           # seconds of talk that don't fit; above 0, items overlap
    quiet: float          # the longest silence


@dataclass(frozen=True)
class _Span:
    """A stretch between two marks. `opened`: something is heard just before it, so its first line needs a gap."""
    start: float
    end: float
    opened: bool


@dataclass(frozen=True)
class _Said:
    """A line as it will be heard: its spoken pieces, [pause] kept between them, as (offset, seconds, text)."""
    pieces: tuple
    seconds: float   # pauses and all
    lead: float      # silence before its first word, and after its last
    tail: float


@dataclass(frozen=True)
class _Unit:
    """Lines never parted by a mark or by quiet: a story, a setup, or any other line alone."""
    role: str
    said: tuple


@dataclass(frozen=True)
class _Laid:
    """One way to lay a block out, and how far it misses."""
    items: list[Item]
    over: float
    excess: float   # seconds of silence past the limit, all told
    quiet: float


def opens(seg, before):
    """The cue word a block starts with, or "". Only work can be rested from, so a rest or a talk after anything else
    just carries on."""
    if seg["kind"] in ("work", "change"):
        return "go" if seg["kind"] == "work" else "switch"
    return "rest" if before and before["kind"] == "work" else ""


def _has_story(seg):
    """Whether the block holds a story, or the place for one still to be written."""
    return any(draft.STORY_TAG_RE.search(line) for _, line in seg["lines"])


def _marks(seg, before, after, length, nth_time, halfway):
    """What code says in the block and when: (opening, time checks, count); "halfway" only if asked for."""
    total, word = seg["seconds"], opens(seg, before)
    opening = [Item(0.0, length(word), "cue", word)] if word else []
    if word == "rest":
        opening.append(Item(opening[0].seconds, draft.CHIME_SECONDS, "chime", draft.CHIME))
    checks = []
    if seg["kind"] == "work" and not seg["reps"]:
        if halfway and total >= HALFWAY_LEAST and not _has_story(seg):
            checks.append((total / 2, HALFWAY[nth_time % len(HALFWAY)]))
        if total >= TIME_LEFT_LEAST:
            checks.append((total - TIME_LEFT_AT, TIME_LEFT[nth_time % len(TIME_LEFT)]))
    count = []
    if after and opens(after, seg) and not seg["reps"]:   # a counted set ends when the listener's reps do
        words = [(n, draft.NUMBER_WORDS[n - 1]) for n in range(COUNT, 0, -1)]
        count = [Item(total - n * draft.BEAT, length(w), "count", w) for n, w in words]
    return opening, [Item(at, length(text), "time", text) for at, text in checks], count


def _spans(seg, opening, checks, count):
    """The stretches the marks leave, in order. None is inside the count."""
    stops = [c.at for c in checks] + [count[0].at if count else seg["seconds"]]
    starts = [opening[-1].at + opening[-1].seconds if opening else 0.0] + [c.at + c.seconds for c in checks]
    return [_Span(start, end, bool(opening) or i > 0) for i, (start, end) in enumerate(zip(starts, stops))]


def _said(text, length):
    """A line's words timed, and its pauses exactly as written."""
    pieces, at, end, lead = [], 0.0, 0.0, None
    for words, pause in draft.spans(text):
        if words:
            lead = at if lead is None else lead
            pieces.append((at, length(words), words))
            end = at = at + pieces[-1][1]
        at += pause
    return _Said(tuple(pieces), at, lead or 0.0, at - end)


def _units(rows):
    """[(role, _Said)] as units: a run of story lines is one, and so is a run of setup lines."""
    out = []
    for role, run in itertools.groupby(rows, key=lambda row: row[0]):
        said = [line for _, line in run]
        out += [_Unit(role, tuple(said))] if role in ("story", "setup") else [_Unit(role, (line,)) for line in said]
    return out


def _quiet_places(span, units, leads_in):
    """Where a span's spare seconds may go, best first, each as the number of lines said before it: after the talk
    (where the listener works, or gets ready), then after the word that opened the span, then after a story. In a
    block that leads into a set, "after the talk" is before its setup, which runs straight into the count."""
    ends = list(itertools.accumulate(len(u.said) for u in units))
    last = ends[-1] - len(units[-1].said) if leads_in and units[-1].role == "setup" else ends[-1]
    places = [last] + ([0] if span.opened else []) + [end for u, end in zip(units, ends) if u.role == "story"]
    return list(dict.fromkeys(places))


def _breaths(units):
    """The breaks between a talk block's paragraphs, last first, as _quiet_places counts them: never inside a story or
    a setup (each is one unit), nor between two safety lines."""
    ends = itertools.accumulate(len(u.said) for u in units)
    return [end for end, a, b in zip(ends, units, units[1:]) if not a.role == b.role == "safety"][::-1]


def _fill(span, units, kind, limit):
    """One span's lines on the clock: (items, seconds that don't fit, whether its gaps are tight)."""
    said = [line for u in units for line in u.said]
    if not said:
        return [], max(span.start - span.end, 0.0), False
    room = span.end - span.start - sum(line.seconds for line in said)
    breaks = len(said) + span.opened   # one after every line, and one before the first if something is said there
    tight = room < GAP * breaks
    gap = TIGHT if tight else GAP
    gaps = [gap if span.opened else 0.0] + [gap] * len(said)   # gaps[n] comes after n lines
    spare = room - gap * breaks
    over, spare = max(-spare, 0.0), max(spare, 0.0)
    places = [(n, limit - ROOM) for n in _quiet_places(span, units, kind in ("rest", "change"))]
    if kind == "talk":
        places += [(n, BREATH) for n in _breaths(units)]
    for n, most in places:
        silent = gaps[n] + (said[n - 1].tail if n else 0.0) + (said[n].lead if n < len(said) else 0.0)
        given = min(spare, max(most - silent, 0.0))
        gaps[n] += given
        spare -= given
    gaps[places[0][0]] += spare   # past the limit, so the block is reported as too quiet
    items, at = [], span.start + gaps[0]
    for line, after in zip(said, gaps[1:]):
        items += [Item(at + offset, seconds, "line", text) for offset, seconds, text in line.pieces]
        at += line.seconds + after
    return items, over, tight


def _silences(items, total):
    """Every silence in a block, its edges included."""
    out, end = [], 0.0
    for item in items:
        out.append(max(item.at - end, 0.0))
        end = max(end, item.at + item.seconds)
    return out + [max(total - end, 0.0)]


def _lay(seg, marks, units, limit):
    """The best way to share the units, in order, among the spans: first one where they fit, then the least silence
    past the limit, then breathing gaps, then as much as possible said early, leaving the last ten seconds alone."""
    opening, checks, count = marks
    spans = _spans(seg, *marks)
    told = max((i for i, u in enumerate(units, 1) if u.role == "story"), default=0)   # units up to the last story
    best = None
    for cuts in itertools.combinations_with_replacement(range(len(units) + 1), len(spans) - 1):
        if checks and cuts[-1] < told:
            continue   # a story is over before the time check
        edges = (0, *cuts, len(units))
        filled = [_fill(span, units[a:b], seg["kind"], limit)
                  for span, a, b in zip(spans, edges, edges[1:])]
        items = sorted(opening + checks + count + [i for got, _, _ in filled for i in got], key=lambda i: i.at)
        silences = _silences(items, seg["seconds"])
        over = round(sum(o for _, o, _ in filled), 6)   # rounded: a hair over from adding up lengths is none
        excess = round(sum(max(s - limit, 0.0) for s in silences), 6)
        score = (over, excess, sum(tight for _, _, tight in filled), [-c for c in cuts])
        if best is None or score < best[0]:
            best = (score, _Laid(items, over, excess, max(silences)))
    return best[1]


def place(seg, before, after, length, limit, nth_time=0, extras=0, keep=False):
    """Everything heard in block `seg` and when, as a Placement. `before` and `after` are the segments beside it, or
    None; `length(text)` gives the seconds a phrase takes to say (each count word under a beat); `limit` is the
    longest silence allowed (draft.max_silence); `nth_time` picks the time check's words, so a session can rotate
    them. A cue or a count is never moved, and of the written lines only cues are ever left out. An extra is used only
    against a silence over the limit, or to make up `extras` of them, for a silence that runs on into a block beside it
    (place_all). `keep` leaves no cue out, so `over` is all that's too much for the block (check); nor does a session's
    first block, its opening, ever lose one."""
    written = lines(seg)
    said = functools.cache(lambda i: _said(written[i].text, length))   # an extra is timed only if it's needed
    turn = {"after": 0, "setup": 2} if seg["kind"] == "rest" else {}   # a rest looks back first and sets up last

    def lay(chosen, halfway=False):
        order = sorted(chosen, key=lambda i: (turn.get(written[i].role, 1), i))
        marks = _marks(seg, before, after, length, nth_time, halfway)
        return _lay(seg, marks, _units([(written[i].role, said(i)) for i in order]), limit)

    kept = [i for i, line in enumerate(written) if line.role != "extra"]
    cues = [i for i in kept if written[i].role == "cue"]
    first = next((i for i in cues if said(i).pieces), None)   # a line of only [pause] is no first cue
    spare = [] if keep or before is None else [i for i in cues if i != first]
    added, dropped = [], []
    laid = lay(kept, halfway=True)
    if laid.over or laid.excess:   # "halfway" is the one mark that gives way, before a cue is dropped or an extra added
        laid = lay(kept)
    while laid.over and spare:
        dropped.append(spare.pop())
        kept.remove(dropped[-1])
        laid = lay(kept)
    for i in (i for i, line in enumerate(written) if line.role == "extra"):
        wanted = len(added) < extras
        if not laid.excess and not wanted:
            break
        fuller = lay([*kept, i])
        helps = fuller.excess <= laid.excess if wanted else fuller.excess < laid.excess
        if not fuller.over and helps:   # one that can't fit, or doesn't help, stays out
            laid = fuller
            kept.append(i)
            added.append(i)
    return Placement(laid.items, [written[i] for i in added], [written[i] for i in dropped], laid.over, laid.quiet)


@dataclass(frozen=True)
class Silence:
    """A stretch with nothing said, in block `first` up to block `last` (counted from 0), after the words `said`."""
    seconds: float
    first: int
    last: int
    said: str


def long_silences(segs, placed, limit):
    """Every silence over `limit` seconds in a session, as the listener hears it: `placed` holds each block's Placement,
    and a silence that ends one block runs on into the next when no cue opens that one."""
    heard, start = [], 0.0
    for n, (seg, one) in enumerate(zip(segs, placed)):
        heard += [(start + item.at, item, n) for item in one.items]
        start += seg["seconds"]
    out, end, first, said = [], 0.0, 0, ""
    for at, item, n in [*heard, (start, None, len(segs) - 1)]:
        if round(at - end - limit, 6) > 0:
            out.append(Silence(at - end, first, n, said))
        if item:
            end, first = max(end, at + item.seconds), n
            said = item.text if item.kind in ("line", "time") else said
    return out


def _turns(segs):
    """How many sets with a time check come before each block, which picks its words (place's `nth_time`)."""
    timed = [seg["kind"] == "work" and not seg["reps"] and seg["seconds"] >= TIME_LEFT_LEAST for seg in segs]
    return list(itertools.accumulate(timed, initial=0))[:len(segs)]


def time_checks(segs):
    """Every time check a session may say, "halfway" where it could be said included."""
    return [item.text for seg, nth in zip(segs, _turns(segs)) for item in _marks(seg, None, None, len, nth, True)[1]]


def place_all(segs, length, limit, keep=False):
    """[Placement] for a whole session, each block placed by place(). Where a silence is over the limit only because it
    runs across the seam between two blocks, the blocks it runs over are asked for more extras, the fewest that shorten
    it. What still misses is each Placement's `over`, and long_silences(). `keep` is place()'s."""
    turns = _turns(segs)

    def lay(i, extras=0):
        after = segs[i + 1] if i + 1 < len(segs) else None
        return place(segs[i], segs[i - 1] if i else None, after, length, limit, turns[i], extras, keep)

    def past(every):
        return sum(quiet.seconds - limit for quiet in long_silences(segs, every, limit))

    def fuller():
        for quiet in long_silences(segs, placed, limit):
            for i in range(quiet.first, quiet.last + 1):
                for extras in range(len(placed[i].added) + 1, sum(x.role == "extra" for x in lines(segs[i])) + 1):
                    every = [*placed[:i], lay(i, extras), *placed[i + 1:]]
                    if past(every) < past(placed) - 1e-6:
                        return every
        return None

    placed = [lay(i) for i in range(len(segs))]
    while more := fuller():   # it ends: the silence past the limit only ever shrinks, an extra at a time
        placed = more
    return placed


def word_limit(seg, before, after, words_per_second, length):
    """The most words to write for block `seg`: FILL of what its talking time holds at the coach's pace (which counts
    the breaks between paragraphs, tts_build.sample_wpm). "Halfway" isn't allowed for, since it gives way; nor are the
    seconds after "ten seconds left" offered, since few lines fit there and a story never may."""
    span = _spans(seg, *_marks(seg, before, after, length, 0, halfway=False))[0]
    room = max(span.end - span.start - GAP * (1 + span.opened), 0.0)
    words = int(FILL * words_per_second * room)
    return words if words >= LEAST_WORDS else 0


def _pace(voice):
    """(a phrase's predicted seconds, as a function; the words this voice speaks a second; its pace; whether that's
    measured)."""
    import tts_build
    import voices
    rate, exact = voices.pace(voice)
    return (lambda text: voices.clip_seconds(text, voice, rate)), tts_build.sample_wpm(voice, rate) / 60, rate, exact


def word_limits(segs, voice):
    """word_limit() for every block of a session, at `voice`'s own pace."""
    length, a_second, _, _ = _pace(voice)
    return [word_limit(seg, before, after, a_second, length)
            for before, seg, after in zip([None, *segs], segs, [*segs[1:], None])]


EMPTY_ROLE = re.compile(r"\[\s*(\w+)\s*\]\s*\[\s*/\s*\1\s*\]", re.IGNORECASE)


def unwritten(seg, most):
    """Whether a block still waits for its words, `most` being its word limit: it has none, or the empty place of one of
    its lines ("[story] [/story]"). A change, or a block with room for no words, needs none."""
    if seg["kind"] == "change" or not most:
        return False
    said = any(re.search(r"\w", draft.PAUSE_RE.sub("", line.text)) for line in lines(seg))
    return not said or bool(EMPTY_ROLE.search("\n".join(line for _, line in seg["lines"])))


# what a host says that code says itself, each a whole sentence: a cue, a count down to one, or a time left
_CUE = r"(?:(?:and|now|then|ok|okay|so) )*(?:go|rest|switch(?: sides)?)(?: now)?"
CUE = re.compile(rf"\s*{_CUE}\s*[.!]*\s*", re.IGNORECASE)
COUNTDOWN = rf"\s*(?:(?:five|four|three|two|one)[,.\s]+){{2,}}{_CUE}\s*[.!]+\s*"


@functools.cache
def _patterns():
    """(one sentence, or a countdown into its cue; one that code says for itself, and nothing more)."""
    import retime
    import tts_build
    time = (r"(?:(?:and|now|just|only|about|that['’]s|you['’]re|there['’]s) )*"
            rf"(?:{tts_build.TIME_LEFT.pattern}|half ?way(?: there| through)?)(?: now)?")
    return (re.compile(rf"{COUNTDOWN}|{retime.SENTENCE.pattern}", re.IGNORECASE),
            re.compile(rf"{COUNTDOWN}|\s*(?:{_CUE}|{time})\s*[.!]+\s*", re.IGNORECASE))


def _tidied(text, begun):
    """(a stretch of a host's words without the sentences code says itself, those sentences). `begun`: it carries on a
    sentence, or answers a question ("Any pain? Rest."), so its first sentence is only the end of one. Every sentence
    kept is kept word for word."""
    import tts_build
    sentence, codes = _patterns()
    kept, taken = [], []
    for said in (m.group(0) for m in sentence.finditer(text)):
        (kept if begun or not codes.fullmatch(said) else taken).append(said)
        begun = not said.rstrip().endswith((".", "!"))
    left = "".join(kept)
    if re.search(r"\w", left) and tts_build.short_clip(left):   # one word on its own is worse than a cue said twice
        return text, []
    return left, [" ".join(said.split()) for said in taken]


def tidy(text):
    """(a block draft's text without what code says for itself, a line on what was taken out or ""): a sentence that
    is only a cue ("And rest."), a countdown into one or a time left ("Ten seconds left."). A sentence that says more
    stays word for word, since a cue heard twice is a small fault and a changed instruction isn't. Never a word of a
    story or a safety line."""
    import retime
    head, segs = retime._split(text)
    taken = []
    for n, seg in enumerate(segs, 1):
        role, paras, last = "", [], ""
        for para in re.split(r"\n[ \t]*\n", "\n".join(seg["lines"])):
            pieces, cut = [], []
            for piece in re.split(r"(\[[^\]]*\])", para):   # talk, then a tag or a pause, in turn
                tag = draft.ROLE_TAG_RE.fullmatch(piece)
                if tag:
                    role = "" if tag.group(1) else tag.group(2).lower()
                elif re.search(r"\w", piece) and not piece.startswith("["):
                    begun, last = bool(last) and not last.endswith((".", "!")), piece.rstrip()
                    if role not in ("story", "safety"):
                        piece, gone = _tidied(piece, begun)
                        cut += gone
                pieces.append(piece)
            if cut:
                para = " ".join(x.strip() for x in pieces if x.strip())
                para = EMPTY_ROLE.sub("", para).strip()
                taken += [f'"{x}" (#{n})' for x in cut]
            paras.append(para)
        seg["lines"] = "\n\n".join(paras).split("\n")
    if not taken:
        return text, ""
    return retime._join(head, segs), "Taken out, since code says it: " + ", ".join(taken) + "."


def check(segments, voice, bed):
    """(issues, notes) for a parsed block draft in `voice`, each (block number, text). Issues: talk that doesn't fit its
    block with every cue said, a silence over half as long again as the limit wherever it falls once every extra that
    helps is used (`bed`: the pulse bed is on), a setup for no movement, and any line, an extra included, that a voice
    can't read. A silence between the limit and that is a note, and so is a cue or a countdown inside a longer sentence,
    which tidy() leaves. The silences are read a little fast, as an ordinary draft's are (tts_build.MEASURED_FAST), and
    only once every block has its words."""
    import tts_build
    length, a_second, rate, exact = _pace(voice)
    limit = draft.max_silence(bed)
    out, notes = [], []
    for n, (seg, one) in enumerate(zip(segments, place_all(segments, length, limit, keep=True)), 1):
        where = f"  #{n} {seg['label']}"
        written = lines(seg)
        if one.over:
            out.append((n, f"{where}: its talk runs {one.over:.1f} s over what fits; cut about "
                           f"{max(math.ceil(one.over * a_second), 1)} words"))
        if seg["kind"] == "rest" and not seg["movement"] and any(line.role == "setup" for line in written):
            out.append((n, f"{where}: a [setup] in a rest that names no movement; name the one it leads into "
                           "(\"rest <movement id> <set number>\")"))
        for line in written:
            for text in (text for text, _ in draft.spans(line.text) if text):
                out += [(n, x) for x in [tts_build.long_clip(text, voice, rate)] if x]
                (notes if CUE.fullmatch(text) else out).extend((n, x) for x in [tts_build.short_clip(text)] if x)
            if line.role == "story":
                continue
            run = tts_build.written_countdown(draft.PAUSE_RE.sub(" ", line.text))
            if run:
                notes.append((n, f"{where}: \"{run}\" counts down, which code does into each cue; take it out"))
        out += [(n, issue) for lineno, line in seg["lines"] for issue in tts_build.lint_line(lineno, line)]
    if any(map(unwritten, segments, word_limits(segments, voice))):
        return out, notes
    fast = tts_build.MEASURED_FAST if exact else tts_build.ESTIMATED_FAST
    quick = place_all(segments, lambda text: length(text) / fast, limit, keep=True)
    for quiet in long_silences(segments, quick, limit):
        n, last = quiet.first + 1, quiet.last + 1
        if quiet.last and opens(segments[quiet.last], segments[quiet.last - 1]):
            last -= 1   # it ended as that block's cue was heard
        after = f" after \"{' '.join(quiet.said.split()[:6])}...\"" if quiet.said else ""
        found = out if quiet.seconds > limit * 1.5 else notes
        found.append((n, f"  #{n} {segments[quiet.first]['label']}: {quiet.seconds:.1f}s of silence{after}"
                       + (f", on into #{last} {segments[quiet.last]['label']}" if last > n else "")
                       + f"; a listener with no screen hears more than {limit:.0f}s as a dropped earbud. Write a line more "
                       "there, or an [extra] for code to use"))
    return sorted(out, key=lambda issue: issue[0]), notes
