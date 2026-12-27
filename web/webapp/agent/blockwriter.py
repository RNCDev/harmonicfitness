"""The writers' room for a block draft (docs/script-clock-design.md), which writers.write hands over by its header: code
runs the clock, the host only talks. Code chooses where a few stories go and what each set still has to teach; the
researcher finds the stories (tales.md); then one host request, by knowledge/host.md, writes the whole session, each
paragraph with its role; code puts the paragraphs into the draft and the build checks it. A clean script is done. What
stops the build goes back to the host once, those blocks alone with the check's own words, and what is still wrong
after that is handed on as any draft with issues is. The check's warnings never cause a request."""
import asyncio
import itertools
import random
import re
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import BaseModel, Field, computed_field, field_validator
from pydantic_ai import Agent

from . import tools, writers


class HostLine(BaseModel):
    role: Literal["safety", "setup", "cue", "story"] = Field(
        description="setup: how to get into the movement coming next. story: from the block's story notes. "
                    "safety: the welcome's safety words, and a limit's reminder wherever it's said. cue: all other talk")
    text: str = Field(description="one paragraph as it is spoken, no tags")

    @field_validator("role", mode="before")
    @classmethod
    def _older(cls, role):
        """The draft's other roles, no longer asked for: talk like any other."""
        return "cue" if role in ("after", "extra") else role


class BlockTalk(BaseModel):
    number: int = Field(description="the block's number in the plan")
    lines: list[HostLine]
    spare: list[str] = Field(default=[], description="only where the plan asks for spare paragraphs: talk past the "
                             "block's words, heard just before its last paragraph if there's quiet left")


class Tale(BaseModel):
    """One story's notes, in the shape a story has."""
    number: int = Field(description="its number in the request")
    topic: str = Field(description="its topic as the plan names it, or - for none")
    title: str = Field(description="a short title, for the log")
    source: str = Field(description="a link, or the sheet it came from")
    theirs: str = Field(description="why this listener would care")
    wants: str = Field(description="who it's about and what they wanted (a puzzle: what it asks)")
    against: str = Field(description="what stood in the way (a puzzle: what makes it hard)")
    turn: str = Field(description="what changed, and how it ended (a puzzle: the answer and why)")
    picture: str = Field(description="the one thing to picture, as the source has it")
    parts: list[str] = Field(min_length=1, description="what happens in each of its places, in order, as short lines "
                             "of fact: one entry for a story told whole, else one for each part")
    happened: str = Field(default="", description="for news, the day the event itself happened, YYYY-MM-DD, else empty")

    @computed_field
    @property
    def format(self) -> str:
        return "serial" if len(self.parts) > 1 else "profile"

    @computed_field
    @property
    def text(self) -> str:
        return "\n".join((f"Why it's theirs: {self.theirs}", f"Wanted: {self.wants}", f"In the way: {self.against}",
                          *self.parts, f"To picture: {self.picture}", f"How it ends: {self.turn}"))


class Tales(BaseModel):
    stories: list[Tale]


class Script(BaseModel):
    blocks: list[BlockTalk]


HOST = Agent(output_type=Script, retries=2)
TELLER = Agent(output_type=Tales, retries=2)

# a block's second field, as tools/draft.py reads it (BLOCK_SPEC)
SPEC = re.compile(r"(?P<kind>talk|rest|work|change)"
                  r"(?: (?!(?:left|right|first|second)(?: |$))(?P<movement>(?=[^ =]*[a-z])[^ =]+))?"
                  r"(?: (?P<set>[1-9]\d*))?(?: (?P<side>left|right|first|second))?(?: reps=(?P<reps>[1-9]\d*))?")
CUES = 18         # words a set keeps for its cues before a story, and a rest for a breath before one
LESSON = 30       # and the words a movement's first setup takes, and a later one's
AGAIN = 12
SHORT_REST = 30   # seconds: a rest this long is asked for a spare paragraph, against a silence at its end
LONG_REST = 60    # seconds: a rest this long carries a story whatever is told beside it
STORY_MOST = 150  # words: past about a minute, a story leaves a long rest no talk of its own
WHOLE = 75        # words: about the least a story is told whole in
PART = 40         # and the least of a part of one
TOLD = 0.8        # a story's words are longer than coaching's: the share of a block's words that fit when it holds one
ROOM_TO_TEACH = 90   # seconds: a newcomer's first set this long can teach the movement and tell a story after it
TRIM = 12         # words: a block over by no more than this loses a sentence rather than asking the host again
PASSAGE = 50      # the most words in a paragraph, which is spoken in one go
SPARE = 0.5       # and past its words, this share of them again in a long talk or rest, for a coach who talks fast
SPARE_WORDS = 40  # in paragraphs of about this many
BURSTS = 0.7      # a set whose fewest words are under this share of its most is hard: said in bursts, as a counted one is
BREATHS = 0.5     # and one with no fewest is breathing work, whose range leaves out its pauses: this share is plenty
# a sheet's sentences about the other side, for a movement today's menu allows on one side only
OTHER_SIDE = re.compile(r"\b(?:each|per|other|both|either|opposite) (?:side|arm|leg)s?\b|\bswitch|\bsides\b", re.IGNORECASE)
# what the plan was made from, not what it holds: a host shown these promises a finisher the session hasn't got
PLANNERS = re.compile(r"^- (?:Preferred format|Usual length|Time of day):.*\n?", re.MULTILINE)
# the check-in's own lists, which the brief keeps for the chat: a host shown them recites them
CHECK_IN = re.compile(r"^(?:Red flags|Emergencies), for the check-in\b.*\n?", re.MULTILINE)
# and its headings that hold nothing, or hand over a line ready to be recited
NO_RULES = re.compile(r"^Clinician rules\b.*\n- None given\.\n?", re.MULTILINE)
RECITED = re.compile(r'^(  - )(?:Opening \([^)]*\)|Say): "([^"\n]*)"', re.MULTILINE)
NO_LIMITS = re.compile(r"^- No limits today\.", re.MULTILINE)
PRAISE = re.compile(r"^(  In this coach's own words.*?) \(\"[^)\n]*\"\)", re.MULTILINE)   # sample praise, said back word for word
SENTENCES = re.compile(r"(?<=[.!?])\s+")


# what a short rest can open on, dealt out by code, a different deal each session: left to itself a host opens every
# one on the set that just ended
OPENERS = ("the next move itself: what it's for, or what's good or awkward about it",
           "something from the thread, or a thought of your own that isn't about training",
           "getting them where they need to be, straight off",
           "a question they can answer in their head",
           "what's still ahead ({at} of {of} minutes are done)",
           "something they like, taken up as you would with a friend")


@dataclass(frozen=True)
class Block:
    number: int
    kind: str       # talk, rest, work or change
    seconds: int
    label: str
    movement: str   # its id: the one a rest or change leads into, or a set's own
    set: int
    side: str
    reps: int
    story: bool     # the skeleton marks a place for one here
    least: int      # words to write, at the coach's pace
    most: int
    closing: int = 0   # and the most of one short last line over and above them, for a set's last seconds; 0 for none


def read_blocks(skeleton: str, words: list[dict]) -> list[Block]:
    """A block skeleton's blocks, with each one's room in words as the engine gives it (tools.block_words)."""
    out = []
    for n, (_, marker, seconds, body) in enumerate(writers.split(skeleton)[1], 1):
        spec, _, label = marker.partition("|")
        m = SPEC.fullmatch(" ".join(spec.split()))
        if not m or n > len(words):
            raise writers.NotReady(f"the skeleton's block {n} couldn't be read: {marker.strip()}")
        out.append(Block(n, m["kind"], seconds, label.strip(), m["movement"] or "", int(m["set"] or 0), m["side"] or "",
                         int(m["reps"] or 0), bool(writers.PLACE.search("\n".join(body))),
                         *(int(words[n - 1][k]) for k in ("least", "most", "closing"))))
    return out


def _story_words(b: Block, novice: bool) -> int:
    """How long a story block `b` could carry beside its own talk; 0 where none belongs: counted and hard work, a
    breathing set, a short rest (the coach's), and a newcomer's first go at a movement, which is for learning it."""
    if b.kind == "rest":
        own = CUES + (LESSON if b.set == 1 else AGAIN) if b.seconds >= LONG_REST else b.most
    elif b.kind != "work" or b.reps or not b.least or b.least < BURSTS * b.most or \
            (novice and b.set == 1 and b.side != "second" and b.seconds < ROOM_TO_TEACH):
        return 0
    else:
        own = CUES
    return max(0, min(round(b.most * TOLD) - own, STORY_MOST))


def _spread(those: list, n: int) -> list:
    """`n` of `those`, evenly through the session, the last among them."""
    return [those[(i + 1) * len(those) // n - 1] for i in range(n)] if 0 < n < len(those) else those[:max(n, 0)]


def places(blocks: list[Block], novice: bool, parts: bool = True) -> list[dict[int, int]]:
    """Where the session's stories go, each as {block: its words there}, in the order they start: a few, about one for
    every six minutes, told whole where there's room, and (`parts`) one or two in two or three parts across the sets
    between those. Every other place is the host's own talk. A set told in halves takes its part on the second side,
    once the movement is going."""
    minutes = sum(b.seconds for b in blocks) / 60
    most = max(1, round(minutes / 6))
    fits = {b.number: w for b in blocks if (w := _story_words(b, novice)) >= PART}
    whole = [{n: fits[n]} for n in _spread([n for n, w in fits.items() if w >= WHOLE], most)]
    taken = {n for one in whole for n in one}
    runs: list[list[int]] = [[]]
    for b in blocks:   # the sets between two whole stories, where a story in parts can run
        if b.number in taken:
            runs.append([])
        elif b.kind == "work" and b.number in fits and b.side != "first":
            runs[-1].append(b.number)
    again = [[n for n in run if blocks[n - 1].set > 1] for run in runs]   # a set they know already, where there are enough
    runs = [late if len(late) > 1 else run for late, run in zip(again, runs)]
    serials = sorted((run for run in runs if len(run) > 1), key=lambda run: (-min(len(run), 3), -run[0]))
    room = min(most - len(whole), max(1, round(minutes / 15))) if parts else 0
    told = whole + [{n: fits[n] for n in _spread(run, 3)} for run in serials[:max(room, 0)]]
    return sorted(told, key=min)


def ask_for(told: list[dict[int, int]], blocks: list[Block]) -> str:
    """What the researcher is asked for: each story, its places and their words, and one spare."""
    lines = []
    for i, one in enumerate(told, 1):
        words, work = round(sum(one.values()) / len(one)), blocks[min(one) - 1].kind == "work"
        where = "while they move" if work else "in a rest"
        lines.append(f"{i}. " + (f"in {len(one)} parts, each {where}, about {words} words a part once told" if len(one) > 1
                                 else f"whole, {where}, about {words} words once told"))
    return ("# What to write\n\nThe stories, in the order they start:\n\n" + "\n".join(lines)
            + f"\n\nOne for each, numbered as they are, then one spare, number {len(told) + 1}, told whole in about 100 "
              f"words if another is dropped. Search the web at most {writers.SEARCHES} times in all.")


def cast(told: list[dict[int, int]], found: list[Tale]) -> dict[int, tuple[Tale, int, int]]:
    """{block: (its story, which part of it, of how many)}. A story dropped as told before gives a whole one's place to
    the spare; notes that came in fewer parts than asked fill the last of its places, so it ends where it should."""
    own = {s.number: s for s in found}
    spare = [s for s in found if s.number > len(told)]
    out = {}
    for i, one in enumerate(told, 1):
        story = own.get(i) or (spare.pop(0) if spare and len(one) == 1 else None)
        if story is None:
            continue
        where = sorted(one)[-len(story.parts):]
        if len(where) < len(story.parts):   # more parts than places: the last place takes what's left
            story = story.model_copy(update={"parts": [*story.parts[:len(where) - 1],
                                                       "\n".join(story.parts[len(where) - 1:])]})
        out.update({n: (story, k, len(where)) for k, n in enumerate(where, 1)})
    return out


def _notes(story: Tale, part: int, of: int, ends: int) -> str:
    """What the host tells from in one place. The ending is given where it's told, and nowhere before."""
    if of == 1:
        return (f"Its story, whole: {story.title}.\n  Who, and what they want: {story.wants}\n  In the way: {story.against}\n"
                f"  What happens: {story.parts[0]}\n  To picture: {story.picture}\n  How it ends: {story.turn}")
    head = f"Its story, part {part} of {of}: {story.title}.\n"
    if part == 1:
        head += (f"  Who, and what they want: {story.wants}\n  In the way: {story.against}\n"
                 f"  To picture: {story.picture}\n")
    return head + f"  What happens in this part: {story.parts[part - 1]}\n" + (
        f"  How it ends: {story.turn}" if part == of else f"  Leave it open: it ends in block {ends}.")


def one_side(blocks: list[Block]) -> dict[str, str]:
    """The movements today's menu allows on one side only, and the side."""
    return {b.movement: b.side for b in blocks if b.kind == "work" and b.side in ("left", "right")}


def sheets(about: str, menu: str, sides: dict[str, str]) -> dict[str, str]:
    """Each planned movement's catalog sheet (`movements --about`) and its line on today's menu, by id."""
    found = {writers._plain(m.group(1)): m for m in writers.ABOUT_HEAD.finditer(about)}
    starts = sorted(m.start() for m in found.values()) + [len(about)]
    out = {}
    for entry in filter(None, map(writers.MENU_ENTRY.match, menu.split("\n"))):
        name, one = entry.group(1), entry.group(2)
        m = found.get(writers._plain(name))
        text = about[m.start():next(s for s in starts if s > m.start())].strip("\n") if m else f"  {name}"
        text += "\n    Menu: " + entry.string.split("): ", 1)[-1]
        if one in sides:
            text = "\n".join(" ".join(s for s in SENTENCES.split(ln) if not OTHER_SIDE.search(s)) if ln.startswith("    ")
                             else re.sub(r", one side at a time", "", ln) for ln in text.split("\n"))
            text += f"\n    Today: the {sides[one]} side only."
        out[one] = text
    return out


def lessons(sheet: str, level: str) -> tuple[list[str], list[str], list[str]]:
    """A movement's sheet as (what the way in needs, what its first set needs, what later sets can each bring, one at a
    time), sized to the listener's level. The one correction a first set gets is the likeliest, or the one that says
    when to stop."""
    line = {m.group(1): m.group(2) for m in re.finditer(r"^    ([A-Z]\w+): (.+)$", sheet, re.MULTILINE)}
    faults = SENTENCES.split(line["Faults"]) if "Faults" in line else []
    faults.sort(key=lambda s: not re.search(r"dizz|faint|numb|\bpain\b", s, re.IGNORECASE))
    cues = SENTENCES.split(line["Cues"]) if "Cues" in line else []
    setup, rep, feel = (f"{k}: {line[k]}" if k in line else "" for k in ("Setup", "Rep", "Feel"))
    if level == "novice":
        way, first, later = [setup, rep], ["Cues: " + " ".join(cues), feel, *faults[:1]], faults[1:]
    elif level == "advanced":
        way, first, later = [setup], cues[:1], [*cues[1:], *faults[:1], feel, *faults[1:]]
    else:
        way, first, later = [setup], ["Cues: " + " ".join(cues[:2]), *faults[:1]], [*cues[2:], feel, *faults[1:]]
    return ([x for x in [*way, *(f"{k}: {line[k]}" for k in ("Menu", "Today") if k in line)] if x],
            [x for x in first if x.strip() not in ("", "Cues:")], [x for x in later if x])


def _words(b: Block) -> str:
    """How much to write for a block, as the host is told it: near the most, but in hard work and breathing."""
    if b.kind == "work" and not b.least:
        said = f"about {round(b.most * BREATHS)} words, the rest in pauses"
    elif b.kind == "work" and (b.reps or b.least < BURSTS * b.most):
        said = f"{b.least} to {b.most} words, in short bursts"
    elif not b.least:
        said = f"up to {b.most} words"
    else:
        many = -(-b.most // PASSAGE)
        said = f"{b.most} words, never under {b.least}: {many} paragraph{'s' if many > 1 else ''} of about {round(b.most / many)}"
        if b.kind == "rest" and SHORT_REST <= b.seconds < LONG_REST:
            said += "; and past those, one `spare` paragraph of about 25"
        elif b.kind != "work" and b.seconds >= LONG_REST:
            said += (f"; and past those, {max(2, round(b.most * SPARE / SPARE_WORDS))} `spare` paragraphs of about "
                     f"{SPARE_WORDS} words")
    return said + (f"; then a closing line of its own, {b.closing} words at most" if b.closing else "")


def _names(menu: str) -> dict[str, str]:
    return {m.group(2): m.group(1) for m in map(writers.MENU_ENTRY.match, menu.split("\n")) if m}


def _positions(menu: str) -> dict[str, str]:
    """Each planned movement's position, by id: the first word of its line on the menu."""
    return {m.group(2): re.split(r"[,;.]", m.string.split("): ", 1)[-1], maxsplit=1)[0].strip()
            for m in map(writers.MENU_ENTRY.match, menu.split("\n")) if m}


def limits_of(brief: str) -> str:
    """Today's limits as the host needs them: the facts, with no line to recite, no list that's the check-in's, and no
    section at all where nothing is limited."""
    text = NO_RULES.sub("", CHECK_IN.sub("", writers._section(brief, "Today's limits")))
    text = RECITED.sub(r"\1What they need to know, in your own words: \2", text)
    text = text.replace("the one short reminder", "the one reminder")   # how long is the coach's to judge
    body = NO_LIMITS.sub("", text).partition("\n")[2].strip()
    return re.sub(r"\n{3,}", "\n\n", text).strip() if body else ""


def openers(blocks: list[Block], told, seed: str) -> dict[int, str]:
    """What each short rest without a story opens on, by block: every one of OPENERS before any comes again."""
    dice, deck, out = random.Random(seed), [], {}
    of = round(sum(b.seconds for b in blocks) / 60)
    for b in blocks:
        if b.kind == "rest" and b.least and b.seconds < LONG_REST and b.number not in told:
            if not deck:
                last = next(reversed(out.values()), None)
                deck = dice.sample(OPENERS, len(OPENERS))
                if deck[-1] == last:
                    deck.reverse()
            out[b.number] = deck.pop()
    return {n: said.format(at=round(sum(b.seconds for b in blocks[:n - 1]) / 60), of=of) for n, said in out.items()}


def plan(blocks: list[Block], names: dict, at: dict, sheet: dict, room: dict[int, int], told: dict, level: str,
         pushed: bool, opens: dict[int, str]) -> str:
    """The whole session as the host reads it, a block at a time in the order it's heard, each with only what it
    still has to teach."""
    sets, ends = {}, {}
    for b in blocks:
        sets[b.movement] = max(sets.get(b.movement, 0), b.set)
    for n, (story, _, _) in told.items():
        ends[story.title] = max(n, ends.get(story.title, 0))
    limited = next((b.number for b in blocks if b.kind == "work" and "load on today's limits" in sheet.get(b.movement, "")), 0)
    taught = {one: lessons(text, level) for one, text in sheet.items()}
    shown: set[str] = set()

    def which(b: Block) -> str:
        return (f"{names.get(b.movement, b.movement)}, set {b.set} of {sets[b.movement]}"
                + (f", {b.side} side" if b.side else ""))

    def way_in(movement: str) -> list[str]:
        if movement in shown or movement not in taught:
            return []
        shown.add(movement)
        return ["\n".join([f"The way into the {names.get(movement, movement)}:"] + [f"  {x}" for x in taught[movement][0]])]

    def new(movement: str) -> list[str]:
        """The next thing nobody has told them about a movement they know."""
        later = taught.get(movement, ([], [], []))[2]
        return [f"Not said yet, if it helps: {later.pop(0)}"] if later else []
    out = []
    for b in blocks:
        before = next((x for x in reversed(blocks[:b.number - 1]) if x.kind == "work"), None)
        after = next((x for x in blocks[b.number:] if x.kind == "work"), None)
        if b.kind == "change" or not b.most:
            out.append(f"## Block {b.number}. {b.label}, {b.seconds} seconds. Code's alone: write nothing for it.")
            continue
        part = [f"## Block {b.number}. {b.kind.capitalize()}, {b.seconds} seconds: {_words(b)}"]
        if b.kind == "work":
            part.append(f"The set: {which(b)}. In the plan: {b.label}.")
            if b.reps:
                part.append(f"Counted: {b.reps} reps in about {b.seconds} seconds, {b.seconds / b.reps:.1f} a rep. That's "
                            "its tempo: a slower one doesn't fit.")
            part += way_in(b.movement)
            if b.set == 1 and b.side != "second":
                part += [f"For this set: {x}" for x in taught.get(b.movement, ([], [], []))[1]]
            elif b.number not in told and (b.side == "second" or b.set == 1):
                part += new(b.movement)
            if b.number == limited:
                part.append("The first set that loads their limit: the reminder goes here or in the rest before, "
                            "as `safety`.")
            if pushed and b.set == sets[b.movement] > 1 and b.side != "second":
                part.append("Their last of these, and they asked to be pushed (unless a limit touches it): ask for something the others didn't"
                            + (", inside the same tempo." if b.reps else ", such as a pause, a slower way down or a rep more."))
        else:
            first, last = b.number == 1, b.number == len(blocks)
            if first:
                part.append("The welcome. It holds the safety words.")
            elif last:
                part.append("The close.")
            elif b.kind == "talk":
                part.append(b.label + ".")
            if before and not first:
                part.append(f"Where they are now: {at.get(before.movement, 'where the last set left them')}, "
                            f"from the {names.get(before.movement, before.movement)}.")
            if b.kind == "talk" and not last and b.label.startswith("Learn"):   # every move of the part, taught at once
                ahead = itertools.takewhile(lambda x: x.kind != "talk", blocks[b.number:])
                for one in dict.fromkeys(x.movement for x in ahead if x.movement):
                    part += way_in(one)
            elif after and not last:
                part.append(f"What's next: {which(after)}, {at.get(after.movement, '')}".rstrip(", ")
                            + (f" ({after.label})" if b.kind == "rest" else "") + ".")
                if b.kind == "rest":
                    part += way_in(b.movement) or new(b.movement)
                if b.number in opens:
                    part.append(f"It opens on {opens[b.number]}.")
        if b.number in told:
            story, k, of = told[b.number]
            part.append(f"Of its words about {room[b.number]} are a story, and {b.most - room[b.number]} your own beside it"
                        + (": a cue to start them off, and a way back out of it" if b.kind == "work" else "") + ". " + _notes(story, k, of, ends[story.title]))
        out.append("\n".join(part))
    return "\n\n".join(out)


MARK = re.compile(r"\[([^\[\]]*)\]")
PAUSE = re.compile(r"\s*pause(?: for)?\s+(\d+(?:\.\d+)?|[a-z]+)\s*(ms|milliseconds?|s|secs?|seconds?)?\s*", re.IGNORECASE)
COUNTS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
SAFETY = re.compile(r"\[safety\].*?\[/safety\]", re.IGNORECASE | re.DOTALL)


def spoken(text: str) -> str:
    """The host's words with each pause as the build reads it ("[pause three seconds]" is [pause 3s]) and any other
    bracket gone: one it can't read fails the whole draft, and names no block to fix."""
    def mark(m) -> str:
        p = PAUSE.fullmatch(m.group(1))
        if not p:
            return " "
        said, unit = p.group(1).lower(), (p.group(2) or "s").lower()
        n = COUNTS.index(said) + 1 if said in COUNTS else float(said) if said[0].isdigit() else 0
        n = min(n / 1000 if unit.startswith("m") else n, 10)
        return f"\0pause {n:g}s\1" if n else " "
    return re.sub(r"[\[\]]", " ", MARK.sub(mark, text)).replace("\0", "[").replace("\1", "]")


def joined(talk: list[BlockTalk]) -> list[BlockTalk]:
    """One entry a block: one the host returned twice is both, in turn, since either may hold the safety words."""
    out: dict[int, BlockTalk] = {}
    for t in talk:
        had = out.get(t.number)
        out[t.number] = t if had is None else BlockTalk(
            number=t.number, lines=[*had.lines, *(x for x in t.lines if x not in had.lines)],
            spare=[*had.spare, *(x for x in t.spare if x not in had.spare)])
    return list(out.values())


def keeping_safety(edits: list[writers.Edited], text: str) -> list[writers.Edited]:
    """A fix's blocks, each with the safety words it stood with when it came back with none."""
    segs, out = writers.split(text)[1], []
    for e in edits:
        had = SAFETY.findall("\n".join(segs[e.number - 1][3]))
        if had and not SAFETY.search(e.text):
            e = e.model_copy(update={"text": "\n\n".join([*had, e.text])})
        out.append(e)
    return out


def written(blocks: list[Block], talk: list[BlockTalk], told: dict) -> tuple[list[writers.Edited], list[int]]:
    """The host's blocks as draft text, each run of paragraphs of one role in that role's tags; and the blocks where a
    story was told that nobody researched, taken out."""
    known, out, unasked = {b.number: b for b in blocks}, [], []
    for t in joined(talk):
        b = known.get(t.number)
        if b is None or b.kind == "change" or not b.most:   # code's own block: anything said there is one line too many
            continue
        lines = []
        for line in t.lines:
            role = "cue" if line.role == "setup" and (b.kind == "work" or b.kind == "rest" and not b.movement) else line.role
            if role == "story" and b.number not in told:
                unasked.append(b.number)
                continue
            for para in re.split(r"\n\s*\n", spoken(line.text)):
                para = " ".join(ln for ln in para.split("\n") if not ln.lstrip().startswith("@@"))
                if re.search(r"\w", para):
                    lines.append((role, " ".join(para.split())))
        if t.spare and b.kind != "work":   # before the last paragraph, which leads on to what's next or says goodbye
            at = max(len(lines) - 1, 0)
            while at and lines[at][0] == lines[at - 1][0] == "setup":
                at -= 1
            lines[at:at] = [("extra", " ".join(spoken(x).split())) for x in t.spare if re.search(r"\w", x)]
        parts = []
        for role, run in itertools.groupby(lines, key=lambda x: x[0]):
            text = "\n\n".join(para for _, para in run)
            parts.append(text if role == "cue" else f"[{role}]\n{text}\n[/{role}]")
        out.append(writers.Edited(number=b.number, text="\n\n".join(parts)))
    return out, sorted(set(unasked))


ROW = re.compile(r"^\s*(\d+)\s+\d+\s+\d+(?: to \d+)?\s+\d+")
HEAD = re.compile(r"^\s*#\s+secs\s")   # and the table's header
MENU_LINE = re.compile(r'\(line (\d+)\)')
NAMED = re.compile(r'the script names "([^"]+)"')


def stops(check: str, text: str, blocks: list[Block]) -> dict[int, list[str]]:
    """What stops the build, by block, in the check's own words: each row's issues, the menu check's, and any block
    left without words. Its warnings and notes aren't among them."""
    found: dict[int, list[str]] = {}
    if check.startswith("clean"):
        return found
    segs = writers.split(text)[1]
    starts = [i for i, line in enumerate(text.split("\n"), 1) if writers.SEGMENT.match(line)]
    row, reading = 0, True   # the table of blocks and the menu check: what else a report holds is notes
    for line in check.split("\n"):
        if line.strip() and not line.startswith(" ") and not (reading and ROW.match(line)):   # block 100 has no indent
            row, reading = 0, line.startswith("Menu check")
        reading = reading or bool(HEAD.match(line))
        if not reading:
            continue
        m = ROW.match(line)
        if m:
            row = int(m.group(1))
            continue
        said = line.strip()
        if not line.startswith("  ") or said.startswith("warning:"):
            continue
        at, named = MENU_LINE.search(said), NAMED.search(said)
        if at:
            where = [sum(1 for s in starts if s <= int(at.group(1)))]
        elif named:
            where = [n for n, seg in enumerate(segs, 1) if named.group(1).lower() in "\n".join(seg[3]).lower()]
        else:
            where = [row]
        for n in where:
            if 1 <= n <= len(segs):
                found.setdefault(n, []).append(re.sub(r"^line \d+: ", "", said))
    for b, seg in zip(blocks, segs):
        if b.kind != "change" and b.least and not tools._words("\n".join(seg[3])):
            found.setdefault(b.number, []).append("no words yet")
    return found


OVER = re.compile(r"cut about (\d+) words")


def trimmed(wrong: dict[int, list[str]], text: str) -> str:
    """The draft with a sentence of plain talk taken out of each block that only runs a few words over, the shortest
    that makes the room, so it costs no request. Safety, a setup and a story are never cut."""
    segs = writers.split(text)[1]
    lines, at = text.split("\n"), [i for i, line in enumerate(text.split("\n")) if writers.SEGMENT.match(line)]
    for n, said in wrong.items():
        m = OVER.search(said[0]) if len(said) == 1 else None
        if not m or int(m.group(1)) > TRIM or n == 1 or n == len(segs):
            continue
        rows, tag, found = range(at[n - 1] + 1, at[n]), False, []
        for i in rows:
            if re.match(r"\s*\[/?[a-z]+\]\s*$", lines[i]):
                tag = "/" not in lines[i]
            elif not tag and "[" not in lines[i]:
                found += [(len(x.split()), i, x) for x in SENTENCES.split(lines[i]) if len(x.split()) >= int(m.group(1))]
        if found and min(found)[0] <= int(m.group(1)) + TRIM and sum(bool(re.search(r"\w", lines[i])) for i in rows) > 1:
            _, i, x = min(found)
            lines[i] = " ".join(lines[i].replace(x, "", 1).split())
    return "\n".join(lines)


def fix_prompt(wrong: dict[int, list[str]], text: str, blocks: list[Block]) -> str:
    """The one fix: the blocks that stop the build, the check's words for each, and each as it stands."""
    segs, known = writers.split(text)[1], {b.number: b for b in blocks}
    parts = []
    for n, said in sorted(wrong.items()):
        b = known[n]
        parts.append(f"## Block {n}: {_words(b)}\nThe check says:\n" + "\n".join(f"- {x}" for x in said)
                     + "\nAs it stands:\n" + ("\n".join(segs[n - 1][3]).strip() or "(nothing)"))
    return ("The build stops on these blocks; the rest of the script passed. Write each of them again, whole, putting "
            "right what the check says and keeping the rest of it as it is, its story's facts included. Return only "
            "these blocks.\n\n" + "\n\n".join(parts))


async def _lay_places(deps, path: str, skeleton: str, coach: str, novice: bool, parts: bool):
    """(the skeleton with a mark in each block that will hold a story and in no other, its blocks with their room in
    words, the stories' places). A story's mark changes a block's room, so the engine is asked again once they're in."""
    async def read(text: str) -> list[Block]:
        await asyncio.to_thread(tools.write_file, deps, path, text)
        try:
            return read_blocks(text, await asyncio.to_thread(tools.block_words, deps, path, coach))
        except ValueError as e:
            raise writers.NotReady(f"the skeleton's words couldn't be measured: {e}") from None
    bare = writers.PLACE.sub("", skeleton)
    blocks = await read(bare)
    chosen = places(blocks, novice, parts)
    if not chosen:
        return bare, blocks, chosen
    marked, n = [], 0
    for line in bare.split("\n"):
        marked.append(line)
        if writers.SEGMENT.match(line):
            n += 1
            if any(n in one for one in chosen):
                marked.append("[story] [/story]")
    text = "\n".join(marked)
    return text, await read(text), chosen


async def _tales(deps, model, usage, path: str, search, chosen: list, blocks: list[Block]) -> list[Tale]:
    """The researcher's stories for those places; none when it failed twice, and the session is the coach's talk."""
    ask = writers.Brief(agent=TELLER, guide="tales", ask=ask_for(chosen, blocks), count=len(chosen) + 1)
    minutes = max(1, round(sum(b.seconds for b in blocks) / 60))
    for again in (False, True):
        try:
            return await writers.stories(deps, model, usage, path, minutes, search, brief_for=ask)
        except Exception as e:  # noqa: BLE001 - narrowed below, as writers.placed_stories does
            if not writers.transient(e):
                raise
            writers.logline(deps, "research failed: " + ("the coach talks instead" if again else "written again"))
    return []


async def write(deps, model, usage, path: str, search=(), name: str | None = None,
                coach: str | None = None) -> tuple[str, str]:
    """writers.write for a block skeleton: (the draft, a note for the agent)."""
    full, rel = tools._mine(deps, path)
    if full is None:
        raise writers.NotReady(rel)
    skeleton = writers._read(full)
    plain = replace(deps, say=None)
    name, coach = name or tools.build_name(path), coach or deps.brief_coach
    if not (name and coach):
        raise writers.NotReady("build the skeleton first (write_file with build_name and coach): its word budgets come next")
    try:
        brief = writers._read(full[:-len(".draft.txt")] + ".brief.md")
    except OSError:
        raise writers.NotReady("no brief beside this draft: run brief with --save for it first") from None
    level = (re.search(r"^- Level: (\w+)", brief, re.MULTILINE) or ["", ""])[1]
    hard = re.search(r"^- (?:Intensity: .*\bhard|Level: .*\bpushed)\b", brief, re.MULTILINE)
    likes = writers._home_text(deps, "content.md")
    skip = re.search(r"^skip_formats\s*=\s*\[([^\]]*)\]", likes, re.MULTILINE)
    skeleton, blocks, chosen = await _lay_places(deps, path, skeleton, coach, level == "novice",
                                                 not (skip and '"serial"' in skip[1]))
    ids = list(dict.fromkeys(b.movement for b in blocks if b.movement))
    room = {n: w for one in chosen for n, w in one.items()}
    about, feeds = await asyncio.gather(asyncio.to_thread(tools.run, plain, ["movements", "--about", ",".join(ids)]),
                                        asyncio.to_thread(tools.run, plain, ["feeds"]))
    weather = writers._section(feeds.output if feeds.code == 0 else "", "Weather") or "not known"
    told = cast(chosen, await _tales(deps, model, usage, path, search, chosen, blocks)) if chosen else {}

    menu = writers._menu_entries(writers.sections(brief).get("Safe menu", ""), ids)
    loads = re.search(r"^- Loads on hand: [^\n]*", brief, re.MULTILINE)
    prompt = "\n\n".join(filter(None, (
        f"Now: {deps.now}.",
        brief.split("\n", 1)[0].lstrip("# ").strip() + ".",
        PRAISE.sub(r"\1", PLANNERS.sub("", writers._section(brief, "The listener"))),
        writers._section(brief, "Today in the week"),
        "\n\n".join(filter(None, (writers._section(likes, head) for head in ("Topics", "Taste")))),
        writers.never_said(deps).strip(),
        limits_of(brief),
        f"## The weather\n{weather}",
        "## Their kit (nothing else is there)\n" + (loads.group(0) + "\n" if loads else "")
        + writers._section(writers.coach_brief(brief, ids), "Equipment notes").partition("\n")[2],
        "# The session, in the order it's heard\n\n"
        + plan(blocks, _names(menu), _positions(menu), sheets(about.output, menu, one_side(blocks)), room, told, level,
               bool(hard) and level != "novice", openers(blocks, told, f"{path} {coach} {ids}")),
        "Write the whole session as one conversation, and return every block that has words, by its number.")))
    hosted = await writers._ask(deps, "host", HOST, model, prompt, usage, writers.LEVEL["host"], guide="blocks")
    edits, unasked = written(blocks, hosted.output.blocks, told)
    if unasked:
        writers.logline(deps, f"host told {len(unasked)} stories nobody researched: taken out")
    check = await writers._lint(deps, plain, path, full, name, coach, writers.apply_edits(skeleton, edits), blocks=True)
    text = writers._read(full)
    wrong = stops(check, text, blocks)
    if wrong and (shorter := trimmed(wrong, text)) != text:
        check = await writers._lint(deps, plain, path, full, name, coach, shorter, blocks=True)
        text = writers._read(full)
        wrong = stops(check, text, blocks)
    if wrong:
        writers.logline(deps, f"host asked to fix {len(wrong)} of {len(blocks)} blocks")
        fixed = await writers._ask(deps, "host", HOST, model, fix_prompt(wrong, text, blocks), usage,
                                   writers.TOP_UP_LEVEL, history=hosted.all_messages(), label="host fix", guide="blocks")
        edits, _ = written(blocks, [t for t in fixed.output.blocks if t.number in wrong], told)
        check = await writers._lint(deps, plain, path, full, name, coach,
                                    writers.apply_edits(text, keeping_safety(edits, text)), blocks=True)
        text = writers._read(full)
        if (shorter := trimmed(stops(check, text, blocks), text)) != text:
            check = await writers._lint(deps, plain, path, full, name, coach, shorter, blocks=True)
            text = writers._read(full)
    heard = {n for n, seg in enumerate(writers.split(text)[1], 1) if "[story]" in "\n".join(seg[3]).lower()}
    told = {n: one for n, one in told.items() if n in heard}   # one the host left out can still be told another day
    pieces = {min(n for n, (x, _, _) in told.items() if x is s): s for s, _, _ in told.values()}
    writers.keep_told(deps, path, pieces)
    left = len(stops(check, text, blocks))
    ended = (f"{left} block{'s' if left > 1 else ''} still stop{'' if left > 1 else 's'} it. " if left else
             "it passes. " if check.startswith("clean") else "the build says what's left. ")
    note = (f"The writers' room wrote the words: the host told {len(pieces)} stories and wrote {len(blocks)} blocks, and "
            + (f"wrote again the {len(wrong)} the build's check stopped on: {ended}" if wrong else f"by the build's check, {ended}")
            + ("The site logs the stories told itself once the recording is made: no `content log` for them."
               if told else ""))
    return text, note
