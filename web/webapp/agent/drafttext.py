"""A draft's text, read and mended without the engine (0.111.0, out of tools.py): its segments and their clock, its
word count, the clock settled to the request and held while the words are written, the contractions a coach would
say, a missing go put back and long clips split at a sentence. Pure functions over strings: tested without a
worker, a model or a folder."""
import json
import re
from collections import Counter

from ..clock import over_ok

SECONDS = re.compile(r"^@@\s*(\d+)\s*\|", re.MULTILINE)
EDIT_MAX = 40   # segments one edit may carry


MARK = re.compile(r"\[[^\]]*\]")
WORD = re.compile(r"[A-Za-z0-9']+")


BODIES = re.compile(r"^@@[^\n]*$", re.MULTILINE)
# A block draft, known by its header as tools/draft.py reads it: its [extra] may never be heard, and a change needs
# no words.
CLOCKED = re.compile(r"^\s*clock\s*:\s*blocks\s*$", re.MULTILINE | re.IGNORECASE)
EXTRA = re.compile(r"\[\s*extra\s*\].*?\[\s*/\s*extra\s*\]", re.DOTALL | re.IGNORECASE)
# a block with nothing to write: a change, or one so short that code's cue, chime and count fill it. The engine knows
# each block's room at the coach's pace, and refuses a draft that leaves out words it wanted.
WORDLESS = 8   # seconds
BLOCK = re.compile(r"@@\s*(\d+)\s*\|\s*(\w+)")


def is_block_draft(text: str) -> bool:
    return bool(CLOCKED.search(BODIES.split(text, 1)[0]))


def _words(text: str) -> int:
    """A draft's spoken words: every line but the header and the @@ lines, markers taken out. A block draft's extras
    aren't counted."""
    if is_block_draft(text):
        text = EXTRA.sub(" ", text[len(BODIES.split(text, 1)[0]):])
    spoken = [MARK.sub(" ", ln) for ln in text.split("\n") if not ln.startswith(("@@", "movements:"))]
    return sum(len(WORD.findall(ln)) for ln in spoken)


def _wordless(marker: str, body: str) -> bool:
    """Whether a block with no words needs none; the empty place of a story still does."""
    m = BLOCK.match(marker)
    return bool(m) and (m.group(2).lower() == "change" or int(m.group(1)) <= WORDLESS and not MARK.search(body))


def empty_segments(text: str) -> tuple[int, int]:
    """(segments, those with no spoken words yet) in a draft. A block draft's block that needs no words (_wordless)
    isn't counted while it has none."""
    bodies = BODIES.split(text)[1:]
    if is_block_draft(text):
        bodies = [EXTRA.sub(" ", body) for body in bodies]
        bodies = [b for marker, b in zip(BODIES.findall(text), bodies) if _words(b) or not _wordless(marker, b)]
    return len(bodies), sum(_words(b) == 0 for b in bodies)


def is_skeleton(text: str) -> bool:
    """A draft with its @@ segments (and their markers) but no words yet: written first, so its build gives each
    segment's word budget before the words are written."""
    n, empty = empty_segments(text)
    return n > 0 and empty == n


LABEL = re.compile(r"^@@\s*(\d+)\s*\|\s*(.*?)\s*$", re.MULTILINE)
NOT_BUILT = " Not built:"


def segments_of(text: str) -> list:
    """A draft's segments as (seconds, label): a block draft's label without what its block is."""
    blocks = is_block_draft(text)
    return [(int(m.group(1)), m.group(2).split("|", 1)[-1].strip() if blocks else m.group(2))
            for m in LABEL.finditer(text)]


def _request_seconds(full: str) -> int | None:
    """The request's seconds from the menu beside the draft at `full` (brief --save wrote both), or None."""
    try:
        with open(full[:-len(".draft.txt")] + ".menu.json", encoding="utf-8") as f:
            seconds = json.load(f).get("seconds")
    except (OSError, ValueError, AttributeError):
        return None
    return seconds if isinstance(seconds, int) and seconds > 0 else None


# a skeleton this close to the request is settled here: the difference spread over its rests (0.59.0: ten percent;
# at three, skeletons 3 to 6 percent off went back to the agent up to three times, about 18 s, 2026-11-03)
SETTLE = 0.10
LONGEST_REST = 120   # no dose in sessions.toml rests longer than two minutes: a rest past it is padding
REST_LABEL = re.compile(r"rest|transition|breath|recover|walk|set-?up|shake", re.IGNORECASE)


def _retime(text: str, seconds: list[int]) -> str:
    """`text` with its @@ lines' seconds replaced, in order."""
    fixed = iter(seconds)
    return LABEL.sub(lambda m: f"@@ {next(fixed)} | {m.group(2)}", text)


def settle_clock(text: str, want: int | None) -> tuple[str, str]:
    """A skeleton within SETTLE of the request, settled to it: the difference spread over its rests (every segment
    when none is labelled as one), in steps of five seconds, since a writer told "add 15 s" re-planned the whole
    skeleton five or six times (0.50.0's loops); (the text, a note). Further off, or where a rest would end under
    ten seconds or change by more than half its length, it's left to the writer."""
    segs = segments_of(text)
    total = sum(s for s, _ in segs)
    if not want or over_ok(total, want) or abs(total - want) > SETTLE * want:
        return text, ""
    diff = want - total
    idx = [i for i, (_, label) in enumerate(segs) if REST_LABEL.search(label)] or list(range(len(segs)))
    weight = sum(segs[i][0] for i in idx)
    shares = [round(diff * segs[i][0] / weight / 5) * 5 for i in idx]
    shares[-1] += diff - sum(shares)
    seconds = [s for s, _ in segs]
    for i, share in zip(idx, shares):
        seconds[i] += share
    if any(seconds[i] < 10 or abs(seconds[i] - segs[i][0]) > segs[i][0] / 2 for i in idx):
        return text, ""
    changed = [f"{segs[i][1]} {segs[i][0]} to {seconds[i]}" for i, share in zip(idx, shares) if share]
    return _retime(text, seconds), (f" The segments added up to {total} s: {abs(diff)} s {'given to' if diff > 0 else 'taken from'} "
                                    f"the rests ({'; '.join(changed)}), so they add up to the request's {want} s.")


def long_rests(text: str) -> str:
    """A note naming a skeleton's rests over LONGEST_REST seconds, or ""."""
    long = [f"{label} ({secs} s)" for secs, label in segments_of(text) if REST_LABEL.search(label) and secs > LONGEST_REST]
    return (f" Rests over two minutes: {', '.join(long)}. No dose rests longer than that: give the time to work "
            "(another set, or a movement the week hasn't trained).") if long else ""


def _missing(these: list, those: list, blocks: bool) -> list[str]:
    """The segments of `these` that `those` hasn't, said for the writer. Every rest of a block draft is labelled
    "Rest", so one of those dropped is told by how many there are."""
    left = Counter(label for _, label in those)
    out = []
    for secs, label in these:
        if not left[label]:
            out.append(f"{label} ({secs} s)")
        elif blocks and label == "Rest":
            left[label] -= 1
    return out


def hold_clock(text: str, skeleton: list | None, want: int | None) -> tuple[str, str]:
    """The draft held to the request's clock: (the text, a note). A draft whose segments add up to the request
    passes as written. One that keeps its skeleton's segments but not their seconds gets the skeleton's back
    (it was written to those budgets). Any other draft off the clock isn't built: the note says how far off and
    which of the skeleton's segments it dropped or added, for one edit, since a writer told only the total
    rewrote the whole draft two or three times (0.50.0's loops)."""
    segs = segments_of(text)
    total = sum(s for s, _ in segs)
    if not want or over_ok(total, want):
        return text, ""
    if skeleton and len(skeleton) == len(segs):
        fixed = iter(skeleton)
        text = LABEL.sub(lambda m: f"@@ {next(fixed)[0]} | {m.group(2)}", text)
        return text, (f" The @@ seconds came to {total} s; the skeleton's ({want} s, the request) are restored, since "
                      "the words were written to its budgets.")
    off = want - total
    note = (f"{NOT_BUILT} the segments add up to {total} s, but the request is {want} s: "
            f"{'add' if off > 0 else 'take'} {abs(off)} s.")
    if skeleton:
        dropped, added = (_missing(a, b, is_block_draft(text)) for a, b in ((skeleton, segs), (segs, skeleton)))
        if dropped:
            note += f" The skeleton had {len(skeleton)} segments; this draft dropped " + ", ".join(dropped) + "."
        if added:
            note += " New since the skeleton: " + ", ".join(added) + "."
    return text, note + (" Give those seconds, and the words that fill them, to the segments where they belong in "
                         "one edit_segments (each edit the whole segment, its @@ seconds first); the build runs with it.")


def _adds_up(text: str) -> str:
    """What a draft's segments add up to, and its spoken words, said for the writer to check against the request."""
    total = sum(int(m) for m in SECONDS.findall(text))
    words = _words(text)
    return (f"{len(SECONDS.findall(text))} segments adding up to {total} s ({total / 60:g} min), "
            + ("no words yet (a skeleton)" if not words else f"about {words} words"))


# A coach talks in contractions, and a web voice reads exactly what's written: "Let us go, that is one" sounds
# like a letter read aloud. Gemini wrote two or three dozen of these a script with a rule against them (0.50.2's
# loop, every judge quoting them), so the site contracts the forms that read one way only, as it splits long
# paragraphs. A form before a pause ("that is, the hips"; "where you are.") is left alone.
CONTRACT = [(re.compile(rf"\b{a}\b{after}", re.IGNORECASE), b) for a, after, b in (
    (r"let us", r"(?!\s+know\b)", "let's"),
    (r"do not", "", "don't"), (r"does not", "", "doesn't"), (r"did not", "", "didn't"),
    (r"is not", "", "isn't"), (r"are not", "", "aren't"), (r"was not", "", "wasn't"), (r"were not", "", "weren't"),
    (r"cannot", "", "can't"), (r"can not", "", "can't"), (r"will not", "", "won't"),
    (r"should not", "", "shouldn't"), (r"could not", "", "couldn't"), (r"would not", "", "wouldn't"),
    (r"(that|it|there|here|what|who|where|she|he) is", r"(?=\s+[a-z])", r"\1's"),
    (r"(we|you|they) are", r"(?=\s+[a-z])", r"\1're"),
    (r"i am", r"(?=\s+[a-z])", "I'm"),
    (r"(i|you|we|they|it|that|she|he) will", r"(?=\s+[a-z])", r"\1'll"))]


# "stay where you are or drop a plate": after one of these the verb ends its clause, and "where you're or" can't
CLAUSE_FINAL = re.compile(r"\b(where|wherever|how|however|what|whatever|who|as|than)\s+$", re.IGNORECASE)
# nor can "what's good about it's that": left alone too, in a block draft only while those are on trial
PREPOSITION = re.compile(r"\b(about|with|of|for|to|on|in|from|behind)\s+$", re.IGNORECASE)
NEGATIVE = re.compile(r"not$|^cannot$|^can not$", re.IGNORECASE)


def _contract_words(text: str, blocks: bool = False) -> tuple[str, int]:
    n = 0
    for pattern, short in CONTRACT:
        def swap(m, short=short):
            before = m.string[max(0, m.start() - 12):m.start()]
            if not NEGATIVE.search(m.group(0)) and (CLAUSE_FINAL.search(before) or blocks and PREPOSITION.search(before)):
                return m.group(0)
            out = m.expand(short)
            return out[0].upper() + out[1:] if m.group(0)[0].isupper() else out
        text, k = pattern.subn(swap, text)
        n += k
    return text, n


GO = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)(?:go|switch(?:\s+sides)?)\s*\]|\b(?:go|switch)\b", re.IGNORECASE)
REPS = re.compile(r"\[reps\s+\d+\s*\]", re.IGNORECASE)   # as tools/tts_build.py reads a set's go and reps


def add_missing_go(skeleton: str) -> tuple[str, int]:
    """A skeleton with `[count 3 go] ` put before each `[reps N]` whose segment has no go before or after it (the
    lint's own fix, which it names exactly), and how many were added. Only a skeleton is changed."""
    if not is_skeleton(skeleton):
        return skeleton, 0
    out, added = [], 0
    for seg in re.split(r"(?m)^(?=@@\s*\d+\s*\|)", skeleton):
        m = REPS.search(seg)
        if m and not GO.search(seg[:m.start()]) and not GO.search(seg[m.end():]):
            seg = seg[:m.start()] + "[count 3 go] " + seg[m.start():]   # the segment's first reps; its go then serves the rest
            added += 1
        out.append(seg)
    return "".join(out), added


def _go_note(n: int) -> str:
    return f" Added the go before {n} sets' reps." if n else ""


def contract(text: str) -> tuple[str, int]:
    """A draft with its stiff forms contracted ("let us" to "let's", "that is one" to "that's one") in its spoken
    lines, never the movements: or @@ lines nor inside a marker; and how many."""
    out, n = [], 0
    blocks = bool(re.search(r"^clock:\s*blocks\s*$", text, re.MULTILINE))
    for line in text.split("\n"):
        if line.startswith(("@@", "movements:")):
            out.append(line)
            continue
        pieces = re.split(r"(\[[^\]]*\])", line)
        for i in range(0, len(pieces), 2):
            pieces[i], k = _contract_words(pieces[i], blocks)
            n += k
        out.append("".join(pieces))
    return "\n".join(out), n


# A clip (a paragraph's text between markers) the lint finds over draft.MAX_CLIP (22 s) costs a whole round trip to
# split by hand, and first drafts hold one or two nearly every time: the site splits them at a sentence break as
# the draft is written. Characters, not seconds: the slowest web coach speaks about 11.2 a second, so 225 is
# about 20 seconds, and a split clip is inside the limit whoever speaks it.
SPLIT_OVER = 225
SPLIT_TO = 200
# A block draft's paragraph is a passage of two to four sentences, spoken in one go, so it is split only near the
# limit itself, at the pace of the slowest coach the site speaks with (about 13.5 characters a second).
BLOCK_SPLIT = (285, 260)
# never after an initial or an abbreviation of initials ("U.S. Soccer", "D.C."): a break there is a pause mid-name
SENTENCE_END = re.compile(r"(?<![A-Z]\.[A-Z]\.)(?<!\b[A-Z]\.)(?<=[.!?])(?:[\"\u201d'])?\s+(?=[A-Z\"\u201c\[])")


def _clips(line: str) -> list[str]:
    return [c.strip() for c in MARK.split(line) if c.strip()]


def _split_line(line: str, over: int = SPLIT_OVER, to: int = SPLIT_TO) -> list[str]:
    """`line` as one or more paragraphs, each clip at most `to` characters where its sentences allow."""
    if all(len(c) <= over for c in _clips(line)):
        return [line]
    ends = [m.end() for m in SENTENCE_END.finditer(line) if line.count("[", 0, m.end()) == line.count("]", 0, m.end())]
    pieces, start = [], 0
    for end in ends + [len(line)]:
        pieces.append(line[start:end].strip())
        start = end
    out = []
    for piece in (p for p in pieces if p):
        if out and len((_clips(out[-1] + " " + piece) or [""])[-1]) <= to:
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def split_long(text: str) -> tuple[str, int]:
    """The draft with each clip over SPLIT_OVER characters (BLOCK_SPLIT) split into paragraphs at its sentence breaks, and how
    many paragraphs were added. Lines of a paragraph that runs on over several lines are parted first."""
    over, to = BLOCK_SPLIT if is_block_draft(text) else (SPLIT_OVER, SPLIT_TO)
    lines = text.split("\n")
    out: list[str] = []
    added = 0
    group: list[str] = []

    def flush():
        nonlocal added
        spoken = [ln for ln in group if MARK.sub("", ln).strip()]
        joined = " ".join(group)
        apart = len(spoken) > 1 and any(len(c) > over for c in _clips(joined))
        for i, ln in enumerate(group):
            parts = _split_line(ln, over, to)
            added += len(parts) - 1
            for j, part in enumerate(parts):
                if j:
                    out.append("")
                out.append(part)
            if apart and i < len(group) - 1 and MARK.sub("", ln).strip() and MARK.sub("", group[i + 1]).strip():
                out.append("")
                added += 1
        group.clear()

    for ln in lines:
        if not ln.strip() or ln.startswith(("@@", "movements:")):
            flush()
            out.append(ln)
        else:
            group.append(ln)
    flush()
    return "\n".join(out), added


def _split_note(n: int) -> str:
    return (f" The site split {n} long paragraph{'s' if n > 1 else ''} at a sentence break (a clip over about 20 "
            "seconds); nothing to do.") if n else ""
