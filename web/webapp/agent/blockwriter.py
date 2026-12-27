"""The writers' room for a block draft (docs/script-clock-design.md), which writers.write hands over by its header: code
runs the clock, the host only talks. One research request finds a few true stories as rich raw material, and short items for the rests (find.md); one
host request, by knowledge/host.md and a single page (the listener, the movements, the material, a running order of a
line a block), writes the whole session, and nothing is sent back to be written again: code turns it into the draft and
the build makes that ready to record (tools/mend.py), taking out a sentence that runs over or isn't safe for them, and
saying what the welcome left out."""
import asyncio
import collections
import itertools
import json
import re
import unicodedata
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import BaseModel, Field, computed_field, model_validator
from pydantic_ai import Agent, ModelRetry, UnexpectedModelBehavior

from . import tools, writers


# each kind as the told log knows it (knowledge/content.toml): news and what's on may come back with something new
FORMATS = {"story": "profile", "on": "whats_on", "news": "quick_hit", "fact": "profile"}


class Tale(writers.About, BaseModel):
    """One story's raw material, or a short item, in the shape writers.stories and the told log read."""
    number: int = Field(description="its number, from 1")
    title: str = Field(description="a short title, for the log")
    topic: str = Field(description="its topic as their list names it, or - for none")
    source: str = Field(description="the source addresses")
    material: str = Field(description="a story: 250 to 350 words of plain factual sentences, in time order; a short item: "
                                      "20 to 40 words")
    surprise: str = Field(default="", description="a story's surprise, and what mustn't be given away before it; empty if there's none")
    ending: str = Field(default="", description="how a story came out, in a sentence or two: the deciding thing itself (who won, what was "
                                                "ruled, what the fix was) and what followed; empty if your results don't say it, or for a short item")
    kind: Literal["story", "on", "news", "fact"] = Field(default="story", description="a story, or which short item: on (near them), news or fact")
    happened: str = Field(default="", description="for news, the day it happened, YYYY-MM-DD, as the source gives it; empty otherwise")
    about: str = Field(default="", description=writers.ABOUT)

    @model_validator(mode="after")
    def _kind_from_topic(self):
        """A short item with its kind put in its topic, as a small model may: the log refuses a topic that isn't theirs."""
        if self.topic.strip().lower() in KINDS:
            self.kind, self.topic = self.topic.strip().lower(), "-"
        return self

    @computed_field
    @property
    def format(self) -> str:
        return FORMATS[self.kind]

    @computed_field
    @property
    def text(self) -> str:
        return (self.material + (f"\nThe surprise: {self.surprise}" if self.surprise else "")
                + (f"\nHow it ends, always told: {self.ending}" if self.ending else ""))


class Tales(BaseModel):
    stories: list[Tale]


class BlockTalk(BaseModel):
    number: int = Field(description="the block's number in the running order")
    text: str = Field(description="everything said in it, but for a set's last line")
    last: str = Field(default="", description="a set's last line, where the running order gives it one")


class Script(BaseModel):
    blocks: list[BlockTalk]
    used: list[int] = Field(default=[], description="the numbers of the stories told and the short items said")


HOST = Agent(output_type=Script, retries=2)
THINKS = "LOW"   # how hard the host does: medium cost Sonnet half as much again, and its scripts read no better (2026-12-27)
UNTOLD = "the coach's own talk"   # a session's topics in the log code writes, until its stories are told
TELLER = Agent(output_type=Tales, retries=2)

# a block's second field, as tools/draft.py reads it (BLOCK_SPEC)
SPEC = re.compile(r"(?P<kind>talk|rest|work|change)"
                  r"(?: (?!(?:left|right|first|second)(?: |$))(?P<movement>(?=[^ =]*[a-z])[^ =]+))?"
                  r"(?: (?P<set>[1-9]\d*))?(?: (?P<side>left|right|first|second))?(?: reps=(?P<reps>[1-9]\d*))?")
STORIES = 3        # the stories find.md asks for
MOST_STORIES = 5   # and the most a session has places for
KINDS = {"on": "on near them", "news": "news", "fact": "fact"}   # as the host reads them
SHORT = (4, 8)     # the fewest and most short items asked for, one for each later round's rest without a story
STORY_ROOM = 110   # words: with less than this a story is squeezed into a summary, so it isn't asked for (a 90-second rest holds 119)
STORY_GAP = 420    # seconds without a story before one is looked for between the long rests
APART = 75         # and the least between two
LONG_REST = 60     # seconds: a rest this long carries a story
CLOSING = 200      # words: the story told across the end of the session. At 280 it began in the last round and came in six pieces (2026-12-27)
OPENING = 240      # seconds: with no story begun by here, one is told in the warm-up. The first came after eight minutes (2026-12-27)
SHARE = {"rest": 0.7, "work": 0.8}   # of a block's words, its story's: the rest set up what's next, or coach
# paragraphs past a long rest's words, for a coach who talks fast: one for this many of its words, and one in the welcome
# and the goodbye. None in a short rest: a host counts a spare in the block's words, and most of its talk went unheard
SPARE = 80
PASSAGE = 50       # the most words in a paragraph, which is spoken in one go
BURSTS = 0.7       # a set whose fewest words are under this share of its most is hard: said in bursts, as a counted one is
BREATHS = 0.4      # breathing work's words, as a share of what would fill it: pauses take most of the rest
# a sheet's sentences about the other side, for a movement today's menu allows on one side only
OTHER_SIDE = re.compile(r"\b(?:each|per|other|both|either|opposite) (?:side|arm|leg)s?\b|\bswitch|\bsides\b", re.IGNORECASE)
# what the plan was made from, not what it holds: a host shown these promises a finisher the session hasn't got
PLANNERS = re.compile(r"^- (?:Preferred format|Usual length|Time of day):.*\n?", re.MULTILINE)
# a first session here isn't a first session ever: a host told only the one greeted two years of training as a start
FIRST = ("this is the first one, so welcome them to it",
         "their first session here, whatever training they've done before (above)")
# the check-in's own lists, which the brief keeps for the chat: a host shown them recites them
CHECK_IN = re.compile(r"^(?:Red flags|Emergencies), for the check-in\b.*\n?", re.MULTILINE)
# and its headings that hold nothing, or hand over a line ready to be recited
NO_RULES = re.compile(r"^Clinician rules\b.*\n- None given\.\n?", re.MULTILINE)
RECITED = re.compile(r'^(  - )(?:Opening \([^)]*\)|Say(, [^:\n]*)?): "([^"\n]*)"', re.MULTILINE)
NO_LIMITS = re.compile(r"^- No limits today\.", re.MULTILINE)
PRAISE = re.compile(r"^(  In this coach's own words.*?) \(\"[^)\n]*\"\)", re.MULTILINE)   # sample praise, said back word for word
SENTENCES = re.compile(r"(?<=[.!?])\s+")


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
    least: int      # words to write, at the coach's pace
    most: int
    closing: int = 0   # and the most of one short last line over and above them, for a set's last seconds; 0 for none
    work: str = ""     # how a set is worked, as the engine says: easy, steady, hard or breathing

    @property
    def long(self) -> bool:
        return self.kind == "rest" and self.seconds >= LONG_REST

    @property
    def room(self) -> float:
        """The words it has for a story, once it's marked as holding one."""
        return self.most * SHARE.get(self.kind, 0)


def read_blocks(skeleton: str, words: list[dict]) -> list[Block]:
    """A block skeleton's blocks, with each one's room in words as the engine gives it (tools.block_words)."""
    out = []
    for n, (_, marker, seconds, _) in enumerate(writers.split(skeleton)[1], 1):
        spec, _, label = marker.partition("|")
        m = SPEC.fullmatch(" ".join(spec.split()))
        if not m or n > len(words):
            raise writers.NotReady(f"the skeleton's block {n} couldn't be read: {marker.strip()}")
        out.append(Block(n, m["kind"], seconds, label.strip(), m["movement"] or "", int(m["set"] or 0), m["side"] or "",
                         int(m["reps"] or 0),
                         *(int(words[n - 1][k]) for k in ("least", "most", "closing")), words[n - 1].get("work", "")))
    return out


def _run(blocks: list[Block], first: Block) -> list[Block]:
    """The blocks a story starting in this rest is told over, none where it has no room: the rest alone, or with the
    steady set after it and the rest after that, all in a later round, since a first one is for teaching."""
    out: list[Block] = []
    for b in blocks[first.number - 1:]:
        if b.kind == "change":
            continue
        if out and (min(first.set, b.set) < 2 or b.long or b.reps or b.kind == "work" and b.work not in ("easy", "steady")):
            return []
        out.append(b)
        if sum(x.room for x in out) >= STORY_ROOM:
            return out
        if b.kind == "rest" and b is not first:
            return []
    return []


def story_places(blocks: list[Block]) -> list[list[Block]]:
    """Where the stories go, each the blocks it's told over: the long rests, then one in each stretch over STORY_GAP that
    has a place, at most MOST_STORIES. A stretch with none goes without: a gap is better than a squeezed story."""
    starts = dict(zip((b.number for b in blocks), itertools.accumulate((b.seconds for b in blocks), initial=0)))
    runs = [run for b in blocks if b.kind == "rest" and (run := _run(blocks, b))]
    out = [run for run in runs if run[0].long]
    if len(out) > MOST_STORIES:
        out = [out[round(i * (len(out) - 1) / (MOST_STORIES - 1))] for i in range(MOST_STORIES)]

    def span(run: list[Block]) -> tuple[int, int]:
        return starts[run[0].number], starts[run[-1].number] + run[-1].seconds

    def between() -> list[Block] | None:
        """The run that best halves the first stretch that needs one and has one."""
        told = [(0, 0), *map(span, out), (sum(b.seconds for b in blocks),) * 2]
        for (_, a), (z, _) in zip(told, told[1:]):
            fits = [run for run in runs if a + APART <= span(run)[0] and span(run)[1] <= z - APART]
            if z - a > STORY_GAP and fits:
                return min(fits, key=lambda run: max(span(run)[0] - a, z - span(run)[1]))
        return None

    while len(out) < MOST_STORIES and (run := between()):
        out = sorted([*out, run], key=span)
    return out


def with_closing(blocks: list[Block], places: list[list[Block]]) -> list[list[Block]]:
    """The stories' places with one that ends in the cool-down's last hold, told in pieces: a story of its own, counted
    back from there over the holds, the later sets and the rests between until there's room for a whole one; or, where
    another's place comes first, that one carried on. Listeners' attention went when the stories did, with a third of
    the session left (2026-12-27). Where the cool-down is breathing alone it ends in the last sets instead."""
    taken = {b.number: run for run in places for b in run}
    out: list[Block] = []
    before, waited = None, 0
    for b in reversed(blocks):
        cool = b.label.lower().startswith("cool")
        if b.number in taken or sum(x.room for x in out) >= CLOSING or waited > APART * 2 and sum(x.room for x in out) >= STORY_ROOM:
            before = taken.get(b.number)
            break
        if b.kind == "work" and not b.reps and (cool and b.work == "easy" or b.set > 1 and b.work in ("easy", "steady")) or \
                out and b.kind == "rest" and b.set > 1:
            out.append(b)
            waited = 0
        elif out:
            waited += b.seconds   # a story left for a new move's lesson and not much more is still one story
    out.reverse()
    if sum(x.room for x in out) >= STORY_ROOM:
        return [*places, out]
    return [*(run for run in places if run is not before), [*before, *out]] if out and before else places


def with_opening(blocks: list[Block], places: list[list[Block]]) -> list[list[Block]]:
    """The stories' places with one told in the warm-up where none begins by OPENING: its last easy move, and those before it
    until there's room for a whole one. The rests between still teach the moves. As they were where there's no room."""
    first = min((run[0].number for run in places), default=len(blocks) + 1)
    if sum(b.seconds for b in blocks if b.number < first) <= OPENING:
        return places
    out: list[Block] = []
    for b in reversed([b for b in blocks if b.number < first and b.kind == "work" and b.label.lower().startswith("warm")]):
        if b.work != "easy" or b.reps:
            break
        out.insert(0, b)
        if sum(x.room for x in out) >= STORY_ROOM:
            return [out, *places]
    return places


def with_places(skeleton: str, places: set[int] | None) -> str:
    """The skeleton with a story's mark in those blocks and nowhere else, or in every one (None). A mark changes a
    block's room in words, so one the host isn't told of would have it write to the wrong number."""
    out, n = [], 0
    for line in writers.PLACE.sub("", skeleton).split("\n"):
        out.append(line)
        if writers.SEGMENT.match(line):
            n += 1
            if places is None or n in places:
                out.append("[story] [/story]")
    return "\n".join(out)


def one_side(blocks: list[Block]) -> dict[str, str]:
    """The movements today's menu allows on one side only, and the side."""
    return {b.movement: b.side for b in blocks if b.kind == "work" and b.side in ("left", "right")}


def notes(about: str, menu: str, sides: dict[str, str], level: str, light: set[str]) -> str:
    """The planned movements' catalog notes (`movements --about`), once each, with what today's menu says of them. An
    expert's leave out what a rep is, where it's felt and what goes wrong, and an experienced listener's the last two,
    but where a movement touches today's limit."""
    found = {writers._plain(m.group(1)): m.end() for m in writers.ABOUT_HEAD.finditer(about)}
    whole = ("Setup", "Rep", "Cues", "Feel", "Faults")
    known = {"advanced": ("Setup", "Cues"), "experienced": ("Setup", "Rep", "Cues")}.get(level, whole)
    out = []
    for entry in filter(None, map(writers.MENU_ENTRY.match, menu.split("\n"))):
        name, one = entry.group(1), entry.group(2)
        sheet = re.match(r"(?:\n    .*)*", about[found.get(writers._plain(name), len(about)):]).group(0)
        keep = whole if one in sides or one in light else known
        said = [m.group(2) for m in re.finditer(r"^    ([A-Z]\w+): (.+)$", sheet, re.MULTILINE) if m.group(1) in keep]
        if one in sides:
            side = sides[one]
            said = [" ".join(s for s in SENTENCES.split(text) if not OTHER_SIDE.search(s)) for text in said]
            said.append(f"Today: the {side} side only; the {'left' if side == 'right' else 'right'} one rests, for their limit.")
        elif one in light:
            said.append("This one touches today's limit.")
        out.append(f"- {name}: " + " ".join(filter(None, said)))
    return "\n".join(out)


def saved_menu(full: str) -> dict:
    """The menu saved beside a draft (tools/menu.py's record), or {} with none to read."""
    try:
        with open(full[:-len(".draft.txt")] + ".menu.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _names(menu: str) -> dict[str, str]:
    return {m.group(2): m.group(1) for m in map(writers.MENU_ENTRY.match, menu.split("\n")) if m}


def level_of(brief: str) -> str:
    return (re.search(r"^- Level: (\w+)", brief, re.MULTILINE) or ["", ""])[1]


def limits_of(brief: str) -> str:
    """Today's limits as the host needs them: the facts, with no line to recite, no list that's the check-in's, and no
    section at all where nothing is limited."""
    text = NO_RULES.sub("", CHECK_IN.sub("", writers._section(brief, "Today's limits")))
    text = RECITED.sub(r"\1What they need to know\2, in your own words: \3", text)
    text = text.replace("the one short reminder", "the one reminder")   # how long is the coach's to judge
    body = NO_LIMITS.sub("", text).partition("\n")[2].strip()
    return re.sub(r"\n{3,}", "\n\n", text).strip() if body else ""


def about_them(deps) -> str:
    """The listener's own lines on who they are and how they want to be talked to, and the note on their kit: the host
    has only the brief's level otherwise. Lines still blank or a template's hint are left out."""
    who, training = writers._home_text(deps, "profile.md"), writers._home_text(deps, "training.md")
    lines = [m.group(0) for part, heads in ((writers._section(who, "Basics"), "Training background[^:\\n]*|Goals[^:\\n]*"),
                                            (who, "Delivery wanted"), (writers._section(training, "Equipment kits"), "Notes"))
             for m in re.finditer(rf"^- (?:{heads}): *[^\s\[].*$", part, re.MULTILINE)]
    return "## About them, in their own words\n" + "\n".join(lines) if lines else ""


def since_last(brief: str, blocks: list[Block], names: dict[str, str]) -> str:
    """For someone who's trained here before: each movement kept from last time, as it was and as it is today, and what
    to make of it. "" on a first session."""
    week = writers._section(brief, "Today in the week")
    if not re.search(r"^- Last session: ", week, re.MULTILINE):
        return ""
    line = re.search(r"^- Last loads \(.*?\): (.*)$", week, re.MULTILINE)
    before = {m.group(1).strip().lower(): m.group(2).strip() for m in re.finditer(
        r"([^:;]+): (.*?) \(\d{4}-\d\d-\d\d\)(?:; |\.$)", line.group(1) if line else "")}
    today = {}
    for b in blocks:
        if b.kind == "work" and not b.label.startswith("Warm-up:"):
            today.setdefault(names.get(b.movement, b.movement), b.label)
    kept = [f"- {name}: last time {before[name.lower()]}; today {label}" for name, label in today.items() if name.lower() in before]
    return "\n".join(["## Since last time", *(kept or ["- No main movement is kept: today's are new."]),
                      "They've trained with you before. Early in the welcome, say what you remember: what they told you afterwards and "
                      "what you've done about it, and what moves up today. Only what's written here: you don't know how their sets "
                      "went unless they said. Don't teach a kept movement again, and don't define words like rep, set or a part of the body: "
                      "they've had those."])


# how much of the room between a steady set's fewest and most words is asked for, where no story fills it: with all of it,
# a coach with nothing to teach an expert taught them anyway
TALK = {"advanced": 0.0, "experienced": 0.5}


def _words(b: Block, story: list[Block], level: str = "") -> str:
    """How much to write for a block: one number, near the most it holds, since a host given a range writes to its low
    end. `story`: the blocks of the one it's part of."""
    if b.work == "breathing":
        words = round(b.most * BREATHS)
        pauses = max(2, round((b.seconds - 8 - words / 2.5) * 0.75 / 4))   # what the words, about 2.5 a second, leave
        return f"slow breathing: about {words} words in short lines, with {pauses} [pause 4s] in all between them"
    if b.kind == "work" and b.least and (b.reps or b.least < BURSTS * b.most):
        said = f"{b.least}-{b.most} words, in short bursts"
    elif not b.least:
        said = f"up to {b.most} words"
    else:
        said = f"{b.most} words"
        if b.kind == "work" and not story and level in TALK:
            said = f"{round(b.least + TALK[level] * (b.most - b.least))} words, a cue or two of them and the rest company"
    if story:
        words = round(sum(x.room for x in story) / 10) * 10
        said += (f": a story here, about {words} words, and {b.most - words} for talk and what's next" if len(story) == 1 else
                 f": a story runs from here through block {story[-1].number}, about {words} words of these, told in pieces as "
                 "you coach" + (", its end kept for the cool-down" if story[-1].label.lower().startswith("cool") else "") if b.number == story[0].number else ": the story ends here" if b.number == story[-1].number else ": the story goes on")
        since = max((x.number for x in story if x.number < b.number), default=b.number)
        if b.number - since > 4:   # new moves were taught in between
            said += ", picked up again after a while: remind them in a few words"
    if b.long or b.kind == "talk":
        said += f" +{max(1, round(b.most / SPARE)) if b.long else 1} spare"
    return said + (f", and in `last`, once the clock has said ten seconds are left, up to {b.closing}" if b.closing else "")


def running_order(blocks: list[Block], names: dict, at: dict, limited: set[str],
                  places: list[list[Block]], level: str = "") -> dict[int, str]:
    """The session a line a block, as the host reads it: when, how much to write, and what's happening."""
    sets, out, warned = {}, {}, False
    stories = {b.number: run for run in places for b in run}
    for b in blocks:
        sets[b.movement] = max(sets.get(b.movement, 0), b.set)
    work = {(b.movement, b.set): b.label.startswith("Warm-up:") for b in blocks if b.kind == "work"}
    main = {m for (m, _), light in work.items() if not light}
    light = collections.Counter(m for (m, _), warm in work.items() if warm and m in main)   # light sets before its own
    for b in blocks:
        if b.kind == "change" or not b.most:
            out[b.number] = f"{b.number} | clock: {b.label.lower()}"
            continue
        what, after = b.label, next((x for x in blocks[b.number:] if x.kind == "work"), None)
        name = b.kind.capitalize()
        if b.number == 1 or b.number == len(blocks):
            name, what = ("Welcome", "") if b.number == 1 else ("Goodbye", "")
        elif b.kind == "talk":   # every move of the part, taught at once
            ahead = itertools.takewhile(lambda x: x.kind != "talk", blocks[b.number:])
            what += ": " + ", ".join(dict.fromkeys(names.get(x.movement, x.movement) for x in ahead if x.movement))
        elif b.kind == "work" and b.reps:
            what += f" ({b.reps} reps in {b.seconds} s, {b.seconds / b.reps:.1f} s each)"
        elif b.kind == "rest" and after:
            own = light[after.movement]
            what = (f"then: {names.get(after.movement, after.movement)}, "
                    + (f"set {after.set - own} of {sets[after.movement] - own}" if after.set > own else "its light warm-up set")
                    + (f", {after.side} side" if after.side else "")
                    + (f", {at[after.movement]}" if at.get(after.movement) and after.set < 2 else "") + f" ({after.label})")
            if after.set > 1:
                what += "; they know it: name it, and its weight if it has one" + (
                    "" if b.number in stories else "; the other words are a short item, or company")
            if after.movement in limited and not warned:
                what, warned = what + "; the first to load their limit", True
        out[b.number] = f"{b.number} | {name}, {b.seconds} s | {_words(b, stories.get(b.number, []), level)}" + (f" | {what}" if what else "")
    return out


# --- the host's words, as draft text

MARK = re.compile(r"\[([^\[\]]*)\]")
PAUSE = re.compile(r"\s*pause(?: for)?\s+(\d+(?:\.\d+)?|[a-z]+)\s*(ms|milliseconds?|s|secs?|seconds?)?\s*", re.IGNORECASE)
COUNTS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
ROLE = re.compile(r"\[\s*(/?)\s*(story|extra|safety|setup)\s*\]", re.IGNORECASE)   # the last two are code's own
LETTERS = str.maketrans({"\u00f8": "o", "\u00d8": "O", "\u0142": "l", "\u0141": "L", "\u00df": "ss", "\u00e6": "ae",
                         "\u00c6": "Ae", "\u0153": "oe", "\u0152": "Oe", "\u0111": "d", "\u0110": "D", "\u0131": "i",
                         "\u00f0": "d", "\u00d0": "D", "\u00fe": "th", "\u00de": "Th", "\u00a0": " ", "\u2011": "-"})
READABLE = set("\u2019\u2018\u201c\u201d\u2014\u2013\u00e9")   # what the build allows past plain letters (tts_build.ALLOWED_NON_ASCII)
TITLES = {"Dr.": "Doctor", "Mr.": "Mister", "Mrs.": "Missus"}   # "Dr." stops the build


# the long forms nobody says aloud, as people say them. The host is asked for these and one script in three came without
# (2026-12-27). Never where the sentence ends or turns on the long form ("what it is", "as strong as you are"), nor in a quote
PRONOUNS = {"am": "'m", "are": "'re", "is": "'s", "will": "'ll"}
SHORT_NOT = {"cannot": "can't", "can not": "can't", "will not": "won't"}
LONG_IS = re.compile(r"\b(?:(I) (am|will)|(we|you|they) (are|will)|(it|that|here|there|she|he) (is)|(it|she|he) (will))(?= [a-z])", re.IGNORECASE)
ASKS = re.compile(r"\b(?:how|what|whatever|where|wherever|who|whoever|than|as)(?: [\w']+){0,2} $", re.IGNORECASE)   # "how far you are from"
LONG_NOT = re.compile(r"\b(cannot|can not|will not|(?:do|does|did|is|are|was|were|has|have|had|could|would|should) not)(?= [a-z])", re.IGNORECASE)
LET_US = re.compile(r"((?:^|[.!?,]\s+|\bso |\band |\bnow )[Ll]et) us(?= (?!know\b)[a-z])", re.MULTILINE)
QUOTED = re.compile(r'("[^"]*")')


def contracted(text: str) -> str:
    """The words with their long forms said the way people say them, whatever is in quotes left as it was said."""
    def is_(m) -> str:
        if ASKS.search(m.string[:m.start()]):
            return m.group(0)
        who, verb = (x for x in m.groups() if x)
        return who + PRONOUNS[verb.lower()]

    def not_(m) -> str:
        said = m.group(1)
        short = SHORT_NOT.get(said.lower()) or said.lower().replace(" not", "n't")
        return said[0] + short[1:]
    return "".join(part if part.startswith('"') and len(part) > 1 else LONG_IS.sub(is_, LONG_NOT.sub(not_, LET_US.sub(r"\1's", part)))
                   for part in QUOTED.split(text))


def spoken(text: str) -> str:
    """The host's words with each pause as the build reads it ("[pause three seconds]" is [pause 3s]), any other
    bracket gone (one it can't read fails the whole draft, and names no block to fix), and letters a voice trips on
    written plainly ("Erd\u0151s" is Erdos), titles in full."""
    def mark(m) -> str:
        p = PAUSE.fullmatch(m.group(1))
        if not p:
            return " "
        said, unit = p.group(1).lower(), (p.group(2) or "s").lower()
        n = COUNTS.index(said) + 1 if said in COUNTS else float(said) if said[0].isdigit() else 0
        n = min(n / 1000 if unit.startswith("m") else n, 10)
        return f"\0pause {n:g}s\1" if n else " "
    text = "".join(c if ord(c) < 128 or c in READABLE else
                   "".join(x for x in unicodedata.normalize("NFKD", c) if ord(x) < 128) for c in text.translate(LETTERS))
    text = re.sub(r"\.{3,}", ",", re.sub(r"\.{3,}(?=\s*$)", ".", re.sub(r"[*_#`]", "", text), flags=re.MULTILINE))
    text = re.sub(r"\b(?:Dr|Mr|Mrs)\.(?= )", lambda m: TITLES[m.group(0)], text)
    return re.sub(r"[\[\]]", " ", MARK.sub(mark, text)).replace("\0", "[").replace("\1", "]")


def _in_one_go(para: str) -> list[str]:
    """A paragraph too long to speak in one go, as two or more, parted at the sentence nearest its middle."""
    said = SENTENCES.split(para)
    if len(para.split()) <= PASSAGE or len(said) < 2:
        return [para]
    half = [len(" ".join(said[:i]).split()) for i in range(1, len(said))]
    cut = 1 + min(range(len(half)), key=lambda i: abs(half[i] - len(para.split()) / 2))
    return _in_one_go(" ".join(said[:cut])) + _in_one_go(" ".join(said[cut:]))


def _no_lone_word(para: str) -> str:
    """A paragraph with no pause beside a word on its own, which a voice garbles."""
    para = re.sub(r"(^|\] )(\S+) \[pause [^\]]*\] ", r"\1\2 ", para)
    return re.sub(r" \[pause [^\]]*\] (\S+)$", r" \1", para)


Said = list[tuple[str, str]]   # a block's paragraphs, each with its role: "" is plain talk


def paragraphs(text: str) -> Said:
    """A block's text, the host's or a draft's own, as paragraphs with their roles. A tag left open ends with the block."""
    out, stack, at = [], [], 0
    for m in [*ROLE.finditer(text), None]:
        role = stack[-1] if stack else ""
        for para in re.split(r"\n\s*\n", spoken(text[at:m.start() if m else len(text)])):
            para = " ".join(" ".join(ln for ln in para.split("\n") if not ln.lstrip().startswith("@@")).split())
            if re.search(r"\w", para):
                out += [(role, _no_lone_word(p)) for p in _in_one_go(para)]
        if m:
            at = m.end()
            if not m.group(1):
                stack.append(m.group(2).lower())
            elif stack:
                stack.pop()
    return out


def draft_text(said: Said) -> str:
    """Paragraphs as the draft has them, each run of one role in its tags."""
    parts = []
    for role, run in itertools.groupby(said, key=lambda x: x[0]):
        text = "\n\n".join(para for _, para in run)
        parts.append(f"[{role}]\n{text}\n[/{role}]" if role else text)
    return "\n\n".join(parts)


# --- safety: found in the host's own words, so the host marks nothing

STOP_SIGN = re.compile(r"\b(?:pains?|painful|hurts?|pinch\w*|numb(?:ness)?|tingl\w*|dizz\w*|faint\w*|light-?headed|surgeon|doctor|"
                       r"clinician|physio\w*)\b", re.IGNORECASE)
MADE_BY_AI = re.compile(r"(?<![A-Za-z])(?:AI|A\.? ?I\b)(?![A-Za-z])|\b[Aa]rtificial [Ii]ntelligence\b")
HEART = re.compile(r"\bchest\b[^.!?]*\b(?:pain|tight|pressure|hurt)|\b(?:pain|tight\w*|pressure)\b[^.!?]*\bchest\b|\bfaint|"
                   r"\blight-?headed|\bpass(?:ing)? out", re.IGNORECASE)
LIMIT = re.compile(r"^- \*\*([a-z-]+) [a-z-]+(?:, (left|right) side)?\*\*(?: \([^)\n]*\))?:.*(?:\n  .*)*", re.MULTILINE)


@dataclass(frozen=True)
class Limit:
    """One of today's limits: how the coach may name it."""
    side: str
    parts: tuple[str, ...]   # "shoulder", and what the brief's opening calls it ("arm")

    def named(self, text: str) -> bool:
        parts = "|".join(map(re.escape, self.parts))
        return bool(re.search(rf"\b{self.side or '(?:your|the|that|low|lower)'}\s+(?:\w+\s+)?(?:{parts})s?\b", text, re.IGNORECASE))


def todays_limits(limits: str) -> list[Limit]:
    """The limits in the brief's own section (limits_of)."""
    out = []
    for m in LIMIT.finditer(limits):
        area, side = m.group(1).split("-")[-1], m.group(2) or ""
        called = re.search(rf"\b{side} ([a-z]+)", m.group(0).partition("in your own words: ")[2]) if side else None
        out.append(Limit(side, tuple(dict.fromkeys([area, *([called.group(1)] if called else [])]))))
    return out


def with_safety(said: Said, limits: list[Limit], welcome: bool) -> Said:
    """The paragraphs that hold safety words marked so, which code never cuts or drops. In the
    welcome a spare one is always heard too."""
    def safe(role: str, para: str) -> bool:
        if role == "story" or role == "extra" and not welcome:
            return False
        return bool(STOP_SIGN.search(para) or welcome and (MADE_BY_AI.search(para) or HEART.search(para))
                    or any((one.side or welcome) and one.named(para) for one in limits))
    return [("safety" if safe(role, para) else role, para) for role, para in said]


def written(blocks: list[Block], talk: list[BlockTalk], limits: list[Limit], tales: list[Tale]) -> dict[int, Said]:
    """The host's blocks as paragraphs with their roles. A block returned twice is both, in turn, since either may hold
    the safety words; with nothing researched, a story told anyway came from nowhere and is taken out."""
    known, out = {b.number: b for b in blocks}, {}
    for t in talk:
        b = known.get(t.number)
        if b is None or b.kind == "change" or not b.most:   # code's own block: anything said there is one line too many
            continue
        said = [("" if role == "setup" else role, para) for role, para in paragraphs(contracted(t.text))]
        said = [x for x in with_safety(said, limits, b.number == 1) if tales or x[0] != "story"]
        # a rest ends on what's next, which is never what gives way when it runs over
        if b.kind == "rest" and b.movement and [role for role, _ in said if role != "extra"][1:] and not said[-1][0]:
            said[-1] = ("setup", said[-1][1])
        last = " ".join(para for _, para in paragraphs(contracted(t.last)))   # one paragraph of its own, after the time check
        said += [("", last)] if last and (not said or said[-1][1] != last) else []
        out[b.number] = [*out.get(b.number, []), *(x for x in said if x not in out.get(b.number, []))]
    for n, said in out.items():
        b = known[n]
        # a rest too full for its words loses a line of plain talk: never the last, which sets up what's next
        if b.kind == "rest" and b.movement and said and not said[-1][0] and \
                sum(len(para.split()) for role, para in said if role != "extra") > b.most:
            said[-1] = ("setup", said[-1][1])
    # a rest too full for its story's opening line hands it to the set that goes on with the story: cut to fit, it left
    # "she" with no name (2026-12-27)
    for b, after in zip(blocks, blocks[1:]):
        said, then = out.get(b.number, []), out.get(after.number, [])
        if b.kind == "rest" and after.kind == "work" and any(r == "story" for r, _ in said) and then and then[0][0] == "story" \
                and sum(len(para.split()) for role, para in said if role != "extra") > b.most:
            out[after.number] = [x for x in said if x[0] == "story"] + then
            out[b.number] = [x for x in said if x[0] != "story"]
    return out


def with_gaps(said: dict[int, Said], blocks: list[Block], names: dict[str, str]) -> dict[int, Said]:
    """The words with a plain line in any block the host left without its own, so one missed never holds up the rest."""
    for b in blocks:
        if b.kind != "change" and b.least and not any(role != "extra" for role, _ in said.get(b.number, [])):
            name = names.get(b.movement, "")
            said[b.number] = [("", f"Next is the {name}." if b.kind == "rest" and name else "Nice and steady, at your own pace."
                               if b.kind == "work" else "Take a moment, and settle in."), *said.get(b.number, [])]
    return said


def edits(said: dict[int, Said]) -> list[writers.Edited]:
    return [writers.Edited(number=n, text=draft_text(x)) for n, x in said.items()]


def read_back(text: str) -> dict[int, Said]:
    """A draft's blocks as paragraphs with their roles."""
    return {n: paragraphs("\n".join(body)) for n, (_, _, _, body) in enumerate(writers.split(text)[1], 1)}


def told_in(text: str, tales: list[Tale], used: list[int]) -> dict[int, Tale]:
    """What the script tells: what the host says it used, but for a short item with none of its names left in the script
    (the check cuts one from a rest that's too full), and a story it didn't name whose own names are in the script, since one told
    in passing counts as told. A word that only ever opens a sentence of the material is no name."""
    def names(s: str) -> set[str]:
        return set(re.findall(r"(?<=[a-z,;:] )[A-Z][a-z]{3,}", spoken(s)))
    said = set(re.findall(r"\b[A-Z][a-z]{3,}", " ".join(para for block in read_back(text).values() for _, para in block)))
    return {one.number: one for one in tales
            if one.number in used and (one.kind == "story" or not names(one.material) or said & names(one.material))
            or one.kind == "story" and len(said & names(one.material).difference(*(names(x.material) for x in tales if x is not one))) >= 2}


def short_items(blocks: list[Block], places: list[list[Block]]) -> int:
    """How many short items to ask for."""
    told = {b.number for run in places for b in run}
    return min(max(sum(b.kind == "rest" and b.set > 1 and b.number not in told for b in blocks), SHORT[0]), SHORT[1])


FACTS = re.compile(r"^- \*\*.+?\*\* \((.+?)\): [^;,]+(?:, ([^;]+))?; (.*?); [a-z][a-z, ]*(?=; flags: |; load on |\.$)", re.MULTILINE)


def for_planner(brief: str) -> str:
    """The brief as the planner is handed it. The saved file keeps everything, for the writers; a planner picks
    movements and doses by id, so it's spared the muscles, positions and easier and harder names, and how to write a
    script. Never a side, a flag or a limit's load: those are the plan's safety and its arithmetic."""
    head, mark, menu = brief.partition("\n## Safe menu")
    menu, guide, rest = menu.partition("\n## Programming guide")
    menu = FACTS.sub(lambda m: f"- {m[1]}: " + (f"{m[2]}; " if m[2] else "") + m[3], menu)
    menu = re.sub(r"(\d+) s before its first set's go", r"setup \1 s", menu)   # the guide says what a setup is
    menu = re.sub(r"^  (?:Easier|Harder): .*\n|^Coaching notes: .*\n", "", menu, flags=re.MULTILINE)
    return head + mark + menu + guide + rest.partition("\n## Writing it")[0]


def expected(minutes: int) -> tuple[int, int]:
    """(stories, short items) to look for before the plan says how many places it has: about one in eight minutes, and the
    warm-up's."""
    return min(max(round(minutes / 8), 2) + 1, MOST_STORIES), SHORT[1]


WHOLE = 200        # the fewest words of a story's material before it's sent back for more
AN_ITEM = 90       # and with fewer than this it's a short item, whatever it was called
ENDING = 6         # the fewest words that say how a story came out


class Ending(BaseModel):
    number: int
    ending: str = Field(description="how it came out, in a sentence, from its own material; empty if the material doesn't say")


class Fit(BaseModel):
    missing: list[str] = Field(description="each thing they asked to hear that no story or item answers, with the search that "
                                           "would find it; empty when all are")
    flat: list[int] = Field(default=[], description="the numbers of the stories nobody would retell; empty when all are worth it")
    endings: list[Ending] = Field(default=[], description="one for each story marked as having no ending given")


FIT = Agent(output_type=Fit, retries=2)


def teller(deps, model, usage, count: int, wanted=None, flat: set[str] | None = None) -> Agent:
    """The researcher, its answer held to its shape by code: whole stories, enough of them, each with its ending (a small
    model told the ending in the material and left the field empty, so every story it found was dropped, 2026-12-27),
    and, by a fresh read of each answer, on what they asked to hear (`wanted`, a future of planner.asks) and worth
    retelling: the titles that aren't go in `flat`, to be told last. Sent back twice at most: what's still short then is
    used as it is."""
    agent, tries = Agent(output_type=Tales, retries=3), []
    flat = set() if flat is None else flat

    async def read(got: Tales) -> list[str]:
        try:
            talk = [a.want for a in await asyncio.wrap_future(wanted) if a.about == "talk"]
            found = "\n\n".join(f"{s.number} ({s.kind}) {s.title}: " + (f"{s.material}\nHow it ends: {s.ending or 'not given'}" if s.kind == "story" else s.material)
                                for s in got.stories)
            r = (await writers._ask(deps, "research", FIT, model, "What they want to hear:\n" + ("\n".join(f"- {x}" for x in talk) or "- nothing named")
                                    + f"\n\nWhat was found:\n{found}", usage, "MEDIUM", label="fit", guide="fit")).output
            ends = {e.number: e.ending.strip() for e in r.endings}
            for s in got.stories:   # four whole stories were thrown away for a field left empty three times over (2026-12-27)
                if s.kind == "story" and len(s.ending.split()) < ENDING:
                    s.ending = ends.get(s.number, s.ending)
            dull = [s for s in got.stories if s.kind == "story" and s.number in r.flat]
            flat.clear()
            flat.update(s.title for s in dull)
            return ([f"they asked to hear this and nothing here answers it: {x}" for x in (r.missing[:3] if talk else [])]
                    + [f'story {s.number} "{s.title}" is news, not a story: nobody wants something, meets trouble and comes out changed. Bring '
                       "another in its place." for s in dull])
        except Exception as e:  # noqa: BLE001 - a second look only: without it the stories stand
            writers.logline(deps, f"research not read back ({type(e).__name__})")
            return []

    @agent.output_validator
    async def whole(got: Tales) -> Tales:
        for s in got.stories:
            if s.kind == "story" and len(s.material.split()) < AN_ITEM:
                s.kind = "fact"
        wrong = await read(got) if wanted is not None else []
        stories = [s for s in got.stories if s.kind == "story"]
        for s in stories:
            if len(s.ending.split()) < ENDING:
                wrong.append(f'story {s.number} "{s.title}": `ending` is empty. Say how it came out, from your results.')
            if len(s.material.split()) < WHOLE:
                wrong.append(f'story {s.number} "{s.title}": only {len(s.material.split())} words of material; it needs 250 to 350, '
                             "with the names, numbers and turns your results give.")
        if len(stories) < count:
            wrong.append(f"only {len(stories)} whole stories; this session needs {count}.")
        tries.append(len(wrong))
        if wrong and len(tries) < 3:
            writers.logline(deps, f"research sent back: {len(wrong)} to put right")
            raise ModelRetry("Return the whole list again, with these put right (search again only where you need to):\n- "
                             + "\n- ".join(wrong))
        return got
    return agent


async def _tales(deps, model, usage, path: str, search, minutes: int,
                 count: int, short: int, wanted=None) -> list[Tale]:
    """The researcher's stories and short items; none when it failed twice, and the session is the coach's talk."""
    aide = writers.block_model(deps, "research", model)
    left_out = re.search(r"^skip_formats\s*=\s*\[([^\]]*)\]", writers._home_text(deps, "content.md"), re.MULTILINE)
    never = [kind for kind in ("on", "news") if left_out and f'"{FORMATS[kind]}"' in left_out.group(1)]
    asked = deps.asked
    ask = writers.Brief(agent=TELLER, guide="find", count=count + 2, ask=(   # one a place: a repeat is written again
        (f"# What they asked for today, in their words\n\n\"{asked}\"\n\nIf that names something to hear (a story, a subject, a kind of news), "
         "it comes before everything below: search for it first, and again another way if the first search misses. Bring it as story 1, on "
         "that subject and not a neighbor of it (a Tudor story happens in Tudor times), and a spare on it too. Something small they asked "
         "for (an artist, a result) is a short item, with the name or the number that makes it worth hearing.\n\n" if asked else "") +
        "# What to find\n\n" + (f"This session has {count} place{'s' * (count > 1)} for a story: find {count}, not three. " if count != STORIES else "")
        + f"And {short} short items, " + ("of these kinds only: " + ", ".join(k for k in ("on", "news", "fact") if k not in never)) + ". "
        + f"Number everything in one run, the stories first. Search the web at most {writers.SEARCHES} times in all."))
    for again in (False, True):
        one, flat = model if again else aide, set()   # the turn's own model when the small one couldn't
        try:
            found = await writers.stories(deps, one, usage, path, minutes, search,
                                          brief_for=replace(ask, agent=teller(deps, one, usage, count, wanted, flat)))
            # a story whose ending the searches didn't give is never started: "my notes don't say" cost a listener's trust
            kept = [one for one in found if one.kind not in never and (one.kind != "story" or one.ending.strip())]
            return sorted(kept, key=lambda one: one.title in flat)   # the session takes as many as it has places, in order
        except Exception as e:  # noqa: BLE001 - narrowed below, as writers.placed_stories does
            if not writers.stands_in(e, one, model):
                raise
            writers.logline(deps, "research failed: " + ("the coach talks instead" if again else "written again"))
            if not again and aide is model:   # the same service again: give it a moment
                await asyncio.sleep(writers.PAUSE)
    return []


async def write(deps, model, usage, path: str, search=(), name: str | None = None,
                coach: str | None = None) -> tuple[str, str]:
    """writers.write for a block skeleton: (the draft, a note for the agent)."""
    full, rel = tools._mine(deps, path)
    if full is None:
        raise writers.NotReady(rel)
    plain = replace(deps, say=None)
    name, coach = name or tools.build_name(path), coach or deps.brief_coach
    if not (name and coach):
        raise writers.NotReady("build the skeleton first (write_file with build_name and coach): its word budgets come next")
    try:
        brief = writers._read(full[:-len(".draft.txt")] + ".brief.md")
    except OSError:
        raise writers.NotReady("no brief beside this draft: run brief with --save for it first") from None
    skeleton = writers._read(full)

    async def measured(where: set[int] | None) -> tuple[str, list[Block]]:
        marked = with_places(skeleton, where)
        await asyncio.to_thread(tools.write_file, deps, path, marked)
        return marked, read_blocks(marked, await asyncio.to_thread(tools.block_words, deps, path, coach))
    try:
        every = (await measured(None))[1]
        places = with_opening(every, with_closing(every, story_places(every)))
        skeleton, blocks = await measured({b.number for run in places for b in run})
    except ValueError as e:
        raise writers.NotReady(f"the skeleton's words couldn't be measured: {e}") from None
    ids = list(dict.fromkeys(b.movement for b in blocks if b.movement))
    early = deps.content_job if deps.content_for == path else None   # started as the brief was saved (_start_stories)
    minutes = max(1, round(sum(b.seconds for b in blocks) / 60))
    about, feeds, tales = await asyncio.gather(
        asyncio.to_thread(tools.run, plain, ["movements", "--about", ",".join(ids)]),
        asyncio.to_thread(tools.run, plain, ["feeds"]),
        asyncio.wrap_future(early) if early is not None else
        _tales(deps, model, usage, path, search, minutes, max(len(places), 1), short_items(blocks, places)))
    stories = [one for one in tales if one.kind == "story"][:max(len(places), 1)]   # what they asked for is the first
    tales = stories + [one for one in tales if one.kind != "story"]
    for n, one in enumerate(tales, 1):   # a second search numbers its own from 1: the host names each by its number (`used`)
        one.number = n
    if len(stories) < len(places):   # a place with no story to tell had the host make one up: the long rests come first
        ends = [places[-1], *places[:1]][:len(places)]   # the one that ends the session, the one that opens it, then the long rests
        places = sorted((ends + sorted((run for run in places if run not in ends), key=lambda run: not run[0].long))[:len(stories)],
                        key=lambda run: run[0].number)
        skeleton, blocks = await measured({b.number for run in places for b in run})
    prompt, limits = host_prompt(deps, brief, blocks, places, ids, about.output,
                                        feeds.output if feeds.code == 0 else "", tales,
                                        {e["id"]: e for e in saved_menu(full).get("movements", [])})
    host = writers.block_model(deps, "host", model)
    try:
        hosted = await writers._ask(deps, "host", HOST, host, prompt, usage, THINKS, guide="blocks")
    except Exception as e:  # noqa: BLE001 - narrowed below
        if host is model or not writers.stands_in(e, host, model):
            raise
        other = next(m for m in writers.HOSTS.values() if m != writers.BLOCK_MODELS["host"])
        writers.logline(deps, "the host didn't answer: the other writer")
        hosted = await writers._ask(deps, "host", HOST, deps.model_for(other), prompt, usage, THINKS, guide="blocks")

    names = _names(writers._menu_entries(writers.sections(brief).get("Safe menu", ""), ids))
    said = with_gaps(written(blocks, hosted.output.blocks, limits, stories), blocks, names)
    check = await writers._lint(deps, plain, path, full, name, coach, writers.apply_edits(with_places(skeleton, set()), edits(said)),
                                blocks=True)   # its story marks out first: one left in a block with no words reads as unwritten
    text = writers._read(full)
    told = told_in(text, tales, hosted.output.used)   # one the host left out can still be told another day
    writers.keep_told(deps, path, told)
    if deps.pending_log and UNTOLD in deps.pending_log:   # code planned it: its topics are what was told
        topics = ", ".join(dict.fromkeys(t for t in (s.topic.partition(":")[0].strip(" -") for s in tales if s.number in told) if t))
        deps.pending_log = [topics or x if x == UNTOLD else x for x in deps.pending_log]
    note = (f"The writers' room wrote the words: the host told {len(told)} stories and short items and wrote {len(blocks)} blocks, and "
            + ("by the build's check it passes. " if check.startswith("clean") else "the build says what's left. ")
            + ("The site logs the stories told itself once the recording is made: no `content log` for them."
               if told else ""))
    return text, note


def host_prompt(deps, brief: str, blocks: list[Block], places: list[list[Block]], ids: list[str], about: str, feeds: str,
                tales: list[Tale], facts: dict) -> tuple[str, list[Limit]]:
    """(the one page the host writes from, today's limits). `facts` is the saved menu's entries, by id."""
    level = level_of(brief)
    likes, limits = writers._home_text(deps, "content.md"), limits_of(brief)
    menu = writers._menu_entries(writers.sections(brief).get("Safe menu", ""), ids)
    light = {one for one in ids if facts.get(one, {}).get("light")}
    loads = re.search(r"^- Loads on hand: [^\n]*", brief, re.MULTILINE)
    order = running_order(blocks, _names(menu), {one: e.get("position", "") for one, e in facts.items()}, light - set(one_side(blocks)),
                          places, level)
    return "\n\n".join(filter(None, (
        f"Now: {deps.now}.",
        f"What they asked for today, in their words: \"{deps.asked}\"\nIf they asked for something to hear and the "
        "material has it, it gets the longest place, whatever else is left out." if deps.asked else "",
        brief.split("\n", 1)[0].lstrip("# ").strip() + ".",
        PRAISE.sub(r"\1", PLANNERS.sub("", writers._section(brief, "The listener"))),
        about_them(deps),
        writers._section(brief, "Today in the week").replace(*FIRST),
        since_last(brief, blocks, _names(menu)),
        *(writers._section(likes, head) for head in ("Topics", "Taste")),
        writers.never_said(deps).strip(),
        limits,
        f"## The weather\n{writers._section(feeds, 'Weather') or 'not known'}",
        "## Their kit (nothing else is there)\n" + (loads.group(0) + "\n" if loads else "")
        + writers._section(writers.coach_brief(brief, ids), "Equipment notes").partition("\n")[2],
        "# Movement notes\n" + notes(about, menu, one_side(blocks), level, light),
        "# Material\n" + ("\n\n".join(f"## {s.number}. {s.title}\n{s.text}" for s in tales if s.kind == "story") or "None today: tell no stories, and talk."),
        "\n".join(["# Short items", *(f"- {s.number} ({KINDS[s.kind]}): {s.text}" for s in tales if s.kind != "story")])
        if any(s.kind != "story" for s in tales) else "",
        "# Running order\n" + "\n".join(order.values())))), todays_limits(limits)
