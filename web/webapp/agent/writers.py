"""The writers' room for one script, the site's way since 0.51.0 (HARMONICFITNESS_WRITERS=one has the agent write it),
divided as a show's team divides it since 0.55.0. The agent plans the session (the skeleton: every segment's seconds,
counts, holds and reps, and an empty [story] [/story] in each steady timed set that carries a piece). Then, side by
side, a researcher finds what the steady work and the rests carry, from the listener's topics, the day's sheets and
its own searches (started as the brief is saved), and returns notes, not the telling; and code lays each segment's
catalog sheet beside them (since 0.105.3, ONE_WRITER: a trainer's notes before). The host, the coach's voice, writes
every word from both, the coaching and the safety points included, so the script is one person talking; the review,
only when the build's check finds something, fixes what it names, safety first and the host's voice left alone. Each reads only its own material; code holds what
must hold (the clock, the silences, what was told, where each story goes)."""
import asyncio
import collections
import datetime
import functools
import json
import os
import re
import time
import unicodedata
from dataclasses import dataclass, replace

from pydantic import BaseModel, Field
from pydantic_ai import Agent, UnexpectedModelBehavior
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError
from pydantic_ai.messages import NativeToolCallPart, RetryPromptPart

from .. import costs
from . import tools

HERE = os.path.dirname(os.path.abspath(__file__))
# Of a rest's words, about the story's: a rest whose share is under SMALLEST_STORY carries none. Raised from 0.7 and
# 0.55 in 0.82.0: the listener asked for half the session to be stories (content.toml's story_share), and their
# sessions measured 28 to 30 percent; COACHING_FLOOR still keeps a short slot's breath, setup and cues whole.
STORY_SHARE = 0.8
WORK_STORY_SHARE = 0.65   # of a steady timed set's: its setup, go, first cue, time checks and finish take the rest
SMALLEST_STORY = 40
# The fewest words a story slot leaves its coaching: a breath, the self-check where one falls and what's next (or a
# set's setup, go and time checks) took about this many wherever they went, so a short rest's 30 percent was written
# 80 percent over (0.59.0's bench, 2026-11-03); the story gives way to it rather than the segment running long, down
# to SMALLEST_STORY: a session of thirty-second rests with the floor in full carried no story at all.
COACHING_FLOOR = 60
# The fewest words a slot needs to carry a story at all: under it, a SMALLEST_STORY story would leave the breath and
# the handback under twenty words. The 0.7 share kept a slot under about 57 words story-free; 0.82.0's 0.8 would
# have told a 40-word story in a 50-word rest, so the cutoff is said outright.
SHORTEST_SLOT = 60
STORY_WORDS = 140      # what a story is asked to run to, before the skeleton says how long each rest is
# The host writes over the words it is asked for, and paragraph breaks add time of their own, so it's asked for this
# share of each segment's words (all of them where a bare [hold] keeps the segment its length, since a word short
# there is a second of silence). Gemini's wrote about 1.4 times the ask at 0.85 (the bench's 2026-11-10 runs: 1.23 to
# 1.53), so it's asked for 0.85 / 1.4 = 0.6 of the budget less a little, 0.7, to land near the budget itself.
# A model measured on its own gets its own share, by a part of its id ("claude-haiku": 0.8), ahead of its family's.
AIMS = {"gemini": 0.7, "other": 0.85}
SILENCE = 8.0          # draft.MAX_SILENCE: a fixed hold or pause past it is refused, so the coach talks through it
PLACE = re.compile(r"[ \t]*\[story\]\s*\[/story\]", re.IGNORECASE)   # a skeleton's mark for a piece told during the work
STORY_REST = re.compile(r"\b(rest|transition|recover\w*)\b", re.IGNORECASE)
NOT_STORY = re.compile(r"\b(welcome|close|cool[- ]?down|warm[- ]?up)\b", re.IGNORECASE)
# a set's changeover as a skeleton names it in the set's label ("Seated twist, 30 seconds, then 10 seconds' rest"):
# the set's, never a rest of its own (a stretch's sets were all taken for rests, their stories told in the 10 s
# after the rest cue, 2026-12-16)
CHANGEOVER = re.compile(r",\s*then\s+\d+\s+seconds?'?\s+rest\s*$", re.IGNORECASE)


def rest_label(label: str) -> bool:
    """A label naming a rest or transition segment, not a set with its changeover."""
    return bool(STORY_REST.search(CHANGEOVER.sub("", label)))
ROW = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(.+?)\s*$", re.MULTILINE)
SEGMENT = re.compile(r"^@@\s*(\d+)\s*\|\s*(.*?)\s*$")
TIMED = re.compile(r"\[(?:hold|pause) (\d+(?:\.\d+)?)s\]")
TOLD = re.compile(r"^- (?:\d{4}-\d{2}-\d{2} )?[^/\n]+/ [a-z_]+: (.+)$", re.MULTILINE)
# a stock piece in the content plan, as tools.run hands it on: its path is me/... by then (0.76.0; the absolute path
# the engine prints is rewritten before the room sees it)
STOCK = re.compile(r"\((me/[^,()]+\.md), slug [\w-]+[,)]")
COMMAND = re.compile(r"\s*\([^()]*`\./harmonicfitness[^`]*`[^()]*\)")
# a passage the engine's files mark for a computer only: the web's copy leaves it out
NOT_WEB = re.compile(r"<!-- web: skip -->\n.*?<!-- web: end -->\n?", re.DOTALL)
LEVELS = ("HIGH", "MEDIUM", "LOW")
# The longest each writer's call is waited for before it's asked again thinking less: Gemini's own deadline (504) is
# about 180 s, and a call that thinks that long is rare but whole (a final writer's 179 s against its usual 26 to 37, before 0.55.0's review).
PATIENCE = {"research": 160, "trainer": 110, "host": 150, "review": 80, "top-up": 90}
# How hard each writer thinks. The review is a checklist, and at MEDIUM its first pass ran past its patience in four
# of six timed 10-minute runs (2026-11-02), each time asked again at LOW, which answered in about ten seconds: the
# turn waited 80 s for nothing. The trainer stays at MEDIUM: at LOW it dropped the self-check a limit adds. The
# researcher thinks at LOW (0.58.0): at MEDIUM it took 78 to 160 s, ran past its patience in five of fifteen timed
# 15-minute runs and held the room up a median 110 s; at LOW it took 17 to 27 s, with six sourced stories every run.
# The host stays at MEDIUM: at LOW its scripts ran long, with silences. Asked again at LOW on five recorded 20-minute
# prompts (2026-11-22) it thought nothing and a blind read found it level, but its drafts landed
# 9% off plan on average against MEDIUM's 6%. MEDIUM's 4,000-token budget isn't held: 2 of 15 paid runs thought
# 18,500 and 27,000 tokens (9 and 12.5 cents for the host, against its usual 2 to 4).
LEVEL = {"research": "LOW", "trainer": "MEDIUM", "host": "MEDIUM", "review": "LOW"}
# A writer's own model, by its OpenRouter id, where it isn't the turn's: {"research": "anthropic/claude-haiku-5.5"}.
# Empty until the bench's blind judging finds a cheaper model level for a writer: Gemini 3.8
# Flash cost about eight times Claude Haiku 5.5's and GPT-6 Luna's token rates on 2026-12-16, and a search 0.7 cents
# against their 1. A top-up goes on from the researcher's conversation, so it is always the researcher's model.
MODELS: dict[str, str] = {}
REVIEWS = 3   # the review's rounds at most: the first reads the whole script, each after it fixes what the check names
# The host can't hear the clock, so nearly every draft it writes says "halfway" or "ten seconds left" where the
# build's check finds it untrue, and the review was paid to take them out (293 in 28 scripts, 283 of them deleted,
# 2026-12-16). With RETIME the room's check places them by code first (build --retime, tools/retime.py): made true
# with a fixed hold where the segment has the room, taken out where not, no other word changed. The check then reads
# the draft as rewritten, and so does the review, when one is still needed: a quarter less review a script, about
# one script in five with none, and judged level with the reviewed scripts (2026-12-16).
RETIME = True
# A movement's short name ("push-ups" for its incline push-ups, "deadlifts" for its kettlebell deadlifts) is a
# movement of its own the menu gate refuses, and the review was paid to fix it and often didn't (6 of 32 scripts
# still named one when the room was done, 2026-12-17). With NAMES the check says it in full by code first (build
# --names, tools/shortnames.py), where it ends the name of exactly one declared movement.
NAMES = True
# Phonon reads a lone one-sentence clip too fast (15 percent of them ran under 85 percent of their length against 6.5
# of longer clips, every seed alike, 2026-12-20), and most coaching is a sentence a paragraph. With JOIN the check
# speaks each lone sentence with the paragraph beside it by code (build --join, tools/rejoin.py), across a plain
# paragraph break only, after --fill; no word changes.
JOIN = True
# The lean harness (on since 0.104.0): the agent sends the plan and code lays out the skeleton
# (`skeleton`), the room's check holds a segment short of words to its seconds with code's quiet (build --fill), the
# host is asked once for the words the clock still needs, the review reads only the segments the check names, and
# the agent is handed a line, not the draft: what's left to fix, with only those segments. On the bench (2026-12-16)
# a 30-minute strength script landed on its plan (0.0 % against -3.5 %) at the same cost on Gemini 3.8 Flash and was
# preferred 4 to 0; on Sonnet 5.5 it cost $0.87 against $1.49 and its slowest took 6 minutes against 14. A 15-minute
# stretch was preferred the other way, 2 to 6, on its stories.
LEAN = True
# One writer from facts (on since 0.105.3): no trainer call. Code hands the host each segment's catalog sheet
# (`sheets`), and the host's instructions carry the coaching guidance and the safety rules (onewriter.md), with the
# listener's kit in its prompt; the review, when the check sends one, reads the same sheets. On the bench
# (2026-12-17) against the trainer's notes on 18 settings: judged 24 to 12, then 23 to 13 after
# the judges' faults went into onewriter.md, with fewer safety slips (4 and 7 against 12 and 11); the room cost 4.0
# and 4.6 cents against 9.4 and took about 60 s against 153. Off, the room asks the trainer as before (the bench's
# control).
ONE_WRITER = True
LEAN_REVIEWS = 2   # the review's rounds at most in the lean harness; what's left goes to the agent
# code's skeleton puts a count at each set's go and rest, and the rules' "[hold 5s] between two cues of timed work"
# had the host time every set itself: a hold between each cue, "Halfway." alone between two, sets 20 % long, and
# both review rounds and the agent spent on them (two lean bench runs, 2026-12-16). In the lean harness code places
# the quiet, so the writers are told so. Its last line: a lean host made up "I know Blue in Green is one of your
# favorite pieces" (2026-12-16).
LEAN_QUIET = ("In this script the build places the quiet: between a set's go and its rest, write the coaching as "
              "short paragraphs of whole spoken sentences, one warm coach talking (never clipped fragments or a list), "
              "and never a [hold 5s] or a bare [hold] of your own. The build spreads the paragraphs over the work, "
              "holds a segment short of words to its seconds, and puts each time check where it's true. A segment's "
              "label is the plan's, never a line to read out: no \"first set of the seated twist\", \"here's our "
              "second set\"; name the movement as a coach would. Leave a [fill] where you find it. Say they love something, or that it's a "
              "favourite, only where the listener's section or a story's notes say so.")


def web_copy(text: str) -> str:
    """A skill or knowledge file as the web gives it: without its computer-only passages."""
    return NOT_WEB.sub("", text)


class Note(BaseModel):
    number: int = Field(description="the segment's number in the plan")
    notes: str = Field(description="the trainer's notes for the host, short plain lines, never the lines themselves "
                                   "and never a label in front of one: the host says the safety points in its own words")


class Notes(BaseModel):
    segments: list[Note]


# a story's fingerprint, which the repeat check compares (retellings) and the told log keeps. A small model given who, what
# and when as three fields put all of it in the first, and given one line left out what happened (2026-12-27): so a new
# story is asked for its names and its time alone, and what happened is its own ending or opening words
NAMES_IN = ("the full names it's about, one to four, the main one first, parted by ; (the person, or else the event, work, place or "
            "thing; a team only when the story is the team's own; never a league, a city or a subject it merely belongs to)")
ABOUT = f"who | when. Who: {NAMES_IN}. When: a day, a year or years, or - if it isn't said. For example: Ada Quill; The Kites | 1959"
ABOUT_TOLD = (f"who | what happened | when. Who: {NAMES_IN}. What happened: one sentence of at most 25 words. When: a day, a year or "
              "years. A - for what the line doesn't say. For example: Ada Quill; The Kites | She won the final with a broken hand | 1959")


def about_parts(line: str) -> list[str]:
    """An `about` line's parts, "" for one not said."""
    return ["" if x.strip() == "-" else x.strip()[:300] for x in line.split("|")]


class About:
    """Who a new story is about, what happened and when, for its fingerprint."""
    @property
    def who(self) -> list[str]:
        return [w for x in about_parts(self.about)[0].split(";") if (w := x.strip()) and len(w.split()) <= 8][:6]

    @property
    def what(self) -> str:
        return " ".join((getattr(self, "ending", "") or getattr(self, "material", "") or self.text).split()[:45])[:300]

    @property
    def when(self) -> str:
        parts = about_parts(self.about)
        return parts[-1] if len(parts) > 1 and parts[-1] else self.happened


class Told(About, BaseModel):
    number: int = Field(description="its number, from 1, in the order told")
    topic: str = Field(description="its topic as the plan names it, or - for none")
    format: str = Field(description="its format's id in the plan")
    title: str = Field(description="a short title, for the log")
    source: str = Field(description="a link, or the sheet it came from")
    text: str = Field(description="the notes the host tells it from, as short lines: why it's theirs, the facts "
                                  "(names, numbers, dates and quotes exactly as the source gives them), and the "
                                  "point it lands on; never the telling")
    lands: str = Field(default="rest", description="steady if it's easy to follow while moving (a story's beat, a "
                                                   "profile, an explainer), rest if it needs a moment (a quiz asked or "
                                                   "answered, a myth checked, a quick hit)")
    happened: str = Field(default="", description="for news, the day the event itself happened or happens (the game's "
                                                  "day, not the article's), YYYY-MM-DD, as the source gives it; for "
                                                  "several events, the latest; empty when it isn't news or the source "
                                                  "doesn't say")
    about: str = Field(default="", description=ABOUT)


class Stories(BaseModel):
    stories: list[Told]


class Edited(BaseModel):
    number: int = Field(description="the segment's number")
    text: str = Field(description="the whole segment as it should read, its markers and [story] tags in place, "
                                  "without its @@ line")


class Edits(BaseModel):
    segments: list[Edited]


RESEARCHER = Agent(output_type=Stories, retries=2)
TRAINER = Agent(output_type=Notes, retries=2)
HOST = Agent(output_type=Edits, retries=2)
REVIEW = Agent(output_type=Edits, retries=2)


@dataclass(frozen=True)
class Brief:
    """Another request to the researcher than the plan's formats: what it's asked, and by whose guide."""
    agent: Agent
    guide: str
    ask: str
    count: int


class NotReady(Exception):
    """write_script can't run on this draft yet: the message says what to do first."""


def sections(text: str) -> dict[str, str]:
    """A Markdown file's `## ` sections, by heading."""
    out = {}
    for part in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        head, _, body = part.partition("\n")
        out[head.strip()] = body.strip()
    return out


def bullets(section: str, *titles: str) -> str:
    """The bullets of `section` whose bold title starts with one of `titles`, in that order."""
    found = []
    for title in titles:
        m = re.search(rf"^- \*\*{re.escape(title)}.*?(?=^- \*\*|\Z)", section, re.MULTILINE | re.DOTALL)
        if not m:   # a bullet renamed in script.md would drop out of a writer's prompt unnoticed
            raise ValueError(f"no bullet titled {title!r} in the guide")
        found.append(m.group(0).strip())
    return "\n".join(found)


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


@functools.lru_cache(maxsize=4)
def guides(engine_root: str) -> dict[str, str]:
    """Each writer's instructions: its short task (beside this file), then the parts of script.md and tts-rules.md it
    writes by, so the guidance lives in one place."""
    script = sections(web_copy(_read(os.path.join(engine_root, "knowledge", "script.md"))))
    tts = sections(web_copy(_read(os.path.join(engine_root, "knowledge", "tts-rules.md"))))
    safety, done, engaged = script["Safety: the rules"], script["Getting the workout done"], script["Keeping them engaged"]

    def voice(*heads):
        return "\n\n# What a voice can read\n\n" + "\n\n".join(f"## {h}\n{tts[h]}" for h in heads if h in tts)

    def task(name):
        return _read(os.path.join(HERE, name)).strip()
    said = ("Characters", "Numbers and abbreviations", "Words that trip a voice")
    out = {
        "research": task("researcher.md") + "\n\n## What makes a good piece\n" + bullets(
            engaged, "Tell it the way a friend would", "Where stories go", "Their taste counts", "Time-proof it",
            "Weave threads") + "\n" + bullets(safety, "Never invent facts"),
        "trainer": task("trainer.md") + f"\n\n## Safety: the rules\n{safety}\n\n## Getting the workout done\n{done}"
                   "\n\n## The shape\n" + bullets(engaged, "Where stories go", "A shape"),
        "host": task("host.md") + f"\n\n## Getting the workout done\n{done}\n\n## Keeping them engaged\n{engaged}"
                + "\n" + bullets(safety, "Never invent facts") + voice(*(h for h in tts if h != "The draft")),
        "review": task("review.md") + f"\n\n## Safety: the rules\n{safety}" + voice(*said, "Markers"),
    }
    if ONE_WRITER:
        out["host"] = (task("host.md").replace("A trainer planned the session and left you notes for each segment.",
                                               "The plan gives each segment the catalog's sheet for its movements.")
                       .replace("the trainer's notes", "the sheet") + "\n\n" + task("onewriter.md")
                       + f"\n\n## Safety: the rules\n{safety}\n\n## Getting the workout done\n{done}\n\n"
                       f"## Keeping them engaged\n{engaged}" + "\n" + bullets(safety, "Never invent facts")
                       + voice(*(h for h in tts if h != "The draft")))
    out["top-up"] = out["research"]
    out["find"] = task("find.md")   # and its researcher's
    planning = sections(_read(os.path.join(engine_root, "knowledge", "planner.md")))   # and its planner's (planner.py)
    out.update({"asks": planning["Asks"], "plan": planning["Plan"], "check-plan": planning["Check"], "fit": planning["Fit"],
                "same": planning["Same"], "describe": planning["Describe"]})
    out["blocks"] = _read(os.path.join(engine_root, "knowledge", "host.md")).strip()   # a block draft's (blockwriter)
    return {k: COMMAND.sub("", v) for k, v in out.items()}


def budgets(report: str) -> dict[int, int]:
    """A lint report's word budgets (a skeleton's) by segment number."""
    return {int(m.group(1)): int(m.group(3)) for m in ROW.finditer(report)}


def split(text: str) -> tuple[list[str], list[tuple[str, str, int, list[str]]]]:
    """A draft as (its lines before the first segment, its segments as (the @@ line, label, seconds, body lines))."""
    head, segs = [], []
    for line in text.split("\n"):
        m = SEGMENT.match(line)
        if m:
            segs.append((line, m.group(2), int(m.group(1)), []))
        elif segs:
            segs[-1][3].append(line)
        else:
            head.append(line)
    return head, segs


def steady(segs: list) -> set[int]:
    """The segments the skeleton marks for a piece told during the work (an empty [story] [/story])."""
    return {n for n, (_, _, _, body) in enumerate(segs, 1) if PLACE.search("\n".join(body))}


def slots(segs: list, budget: dict[int, int]) -> dict[int, tuple[int, int]]:
    """The segments that carry a story: the rests, and the steady timed sets the skeleton marks, by number, as (the
    coach's words, the story's)."""
    out, marked = {}, steady(segs)
    for n, (_, label, _, _) in enumerate(segs, 1):
        if n not in marked and (n in (1, len(segs)) or not rest_label(label) or NOT_STORY.search(label)):
            continue
        whole = budget.get(n, 0)
        if whole < SHORTEST_SLOT:
            continue
        story = round(whole * (WORK_STORY_SHARE if n in marked else STORY_SHARE))
        if whole - story < COACHING_FLOOR:   # the coaching's floor, as far as a short story still fits
            story = max(whole - COACHING_FLOOR, min(story, SMALLEST_STORY))
        if story >= SMALLEST_STORY:
            out[n] = (whole - story, story)
    return out


def coach_brief(brief: str, ids: list[str]) -> str:
    """The brief as the trainer needs it: all but the safe menu, whose entries it keeps only for the plan's
    movements, and only the Counts and Voice lines of Writing it."""
    parts, menu = [], ""
    for head, body in sections(brief).items():
        if head == "Safe menu":
            body = _menu_entries(body, ids)
            menu = " ".join(ln.split("; ")[1] for ln in body.split("\n") if ln.startswith("- **") and ln.count("; ") > 1).lower()
        elif head == "Equipment notes":   # the kit's own note, and those for equipment the plan uses
            notes = [p for p in re.split(r"\n(?=\*\*)", body) if p.strip()]
            body = "\n".join(p for i, p in enumerate(notes) if i == 0 or any(
                w.rstrip("s") in menu for w in re.findall(r"[a-z]{4,}", p.split("**")[1].lower() if "**" in p else "")))
        elif head == "Writing it":
            body = "\n".join(ln for ln in body.split("\n") if ln.startswith(("- Counts:", "- Voice:")))
        parts.append(f"## {head}\n{body}")
    return brief.split("\n## ", 1)[0].strip() + "\n\n" + "\n\n".join(parts)


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


# a movement's line, whatever the brief tags it with after its id ("liked", "in the last session"): read without the tags,
# a repeated movement reached the writers with no notes, no side and no limit
MENU_ENTRY = re.compile(r"^- \*\*(.+?)\*\* \(`([^`]+)`(?:, [^)]*)?\)")


def _menu_entries(menu: str, ids: list[str]) -> str:
    """The safe menu's entries for the plan's movements, each named on the movements: line by its id or its name
    ("wall-slide" or "wall slide": the agent writes either, and the build reads both)."""
    keep, group, entry, side_note = [], "", [], ""
    lines = menu.split("\n")
    wanted = {_plain(i) for i in ids}

    def flush():
        m = MENU_ENTRY.match(entry[0]) if entry else None
        if m and (_plain(m.group(1)) in wanted or _plain(m.group(2)) in wanted):
            keep.extend(entry)
    for i, ln in enumerate(lines):
        if ln.startswith("### "):
            flush()
            entry = []
            group = ln[4:].strip()
            if group == "Healthy side only" and i + 1 < len(lines) and not lines[i + 1].startswith("- "):
                side_note = lines[i + 1]
        elif ln.startswith("- **"):
            flush()
            entry = [ln + (" (healthy side only)" if group == "Healthy side only" else "")]
        elif ln.startswith("  ") and entry:
            entry.append(ln)
        elif "LIGHT ONLY" in ln and not entry:
            keep.insert(0, ln)
    flush()
    return "\n".join(keep + ([side_note] if side_note and any("healthy side only" in k for k in keep) else []))


ABOUT_HEAD = re.compile(r"^  (\S[^\n]*?) \([^)\n]*\):$", re.MULTILINE)


def sheets(segs: list, about: str, menu: str) -> dict[int, str]:
    """Design A's notes, by code: each segment's movements (named in its label, longest name first) with their
    catalog sheet (`movements --about`) and menu flag, marked first set or later, and what comes next."""
    blocks = {}
    for m in ABOUT_HEAD.finditer(about):
        nxt = ABOUT_HEAD.search(about, m.end())
        blocks[_plain(m.group(1))] = about[m.start():nxt.start() if nxt else len(about)].rstrip()
    flags, entries = {}, {}
    for ln in menu.split("\n"):
        e = MENU_ENTRY.match(ln)
        if e:
            entries[_plain(e.group(1))] = "Menu: " + ln.split("): ", 1)[-1]
        if e and "healthy side only" in ln:
            flags[_plain(e.group(1))] = "Healthy side only: work the one side today's limits allow, start to finish."
    last = menu.rstrip().rsplit("\n", 1)[-1]
    side_note = last.strip() if flags and last.strip() and not last.startswith(("- ", "  ")) else ""
    seen, out = set(), {}
    names = sorted(blocks, key=len, reverse=True)
    for n, (_, label, _, _) in enumerate(segs, 1):
        text, found = " " + _plain(label) + " ", []
        for name in names:
            if f" {name} " in text:
                found.append(name)
                text = text.replace(f" {name} ", " | ")
        lines = []
        if n == 1:
            lines.append("The welcome: the session's shape, and the rules this session needs (see your guide).")
        for name in found:
            block = blocks[name] if name not in seen else "\n".join(
                ln for ln in blocks[name].split("\n") if not ln.lstrip().startswith(("Setup:", "Rep:", "Feel:", "Harder:")))
            lines.append(("First set of it: the lesson." if name not in seen else
                          "A later set of it: the target and the one point.") + "\n" + block)
            if name in entries:
                lines.append(entries[name])
            if name in flags:
                lines.append(flags[name] + (f" ({side_note})" if side_note else ""))
            seen.add(name)
        if n == len(segs):
            lines.append("The close.")
        elif not found and n > 1:
            lines.append(f"Next: {segs[n][1]}.")
        out[n] = "\n".join(lines)
    return out


def _section(sheet: str, start: str) -> str:
    m = re.search(rf"^## {re.escape(start)}.*?(?=^## |\Z)", sheet, re.MULTILINE | re.DOTALL)
    return m.group(0).strip() if m else ""


def told_titles(plan: str) -> list[str]:
    """The titles the content plan lists as told (news in the last thirty days, the rest in the last six months).
    Its stock is written in the same shape and is no told title: read as one, a stock piece the researcher is
    handed to tell from would stand on the never-again list."""
    plan = re.sub(r"\n## Stock\b.*?(?=\n## |\Z)", "", "\n" + plan, flags=re.DOTALL)
    return list(dict.fromkeys(m.group(1).strip() for m in TOLD.finditer(plan)))


def plan_facts(plain, minutes: int) -> dict:
    """The content plan as JSON, read whole: read through tools.run it is cut at the model's limit (120,000
    characters), which a year of told stories passes, and the cut JSON couldn't be read, so the told check fell
    back to nothing (2026-12-17). {} when it can't be read."""
    from .. import engine
    r = engine.run(plain.engine_root, plain.home, ["content", "plan", "--minutes", str(minutes), "--json"],
                   timeout=tools.TIMEOUT, cancel=plain.cancel)
    try:
        got = json.loads(r.stdout) if r.code == 0 else {}
    except ValueError:
        got = {}
    return got if isinstance(got, dict) else {}


def checked_told(plain, minutes: int, facts: dict | None = None) -> list[dict]:
    """What a story is checked against (retellings): every item told in the last year, each {title, keys} with its
    fingerprint (content plan's told_checked), far more than the plan lists for the researcher to read; none when that can't
    be read."""
    got = (plan_facts(plain, minutes) if facts is None else facts).get("told_checked")
    if not isinstance(got, list):   # the stories are then checked against the plan's told list alone
        logline(plain, "told check: content plan --json gave no told list; checking against the plan's list only")
        return []
    return [{"title": t["title"], "keys": [k for k in t.get("keys") or [] if isinstance(k, str)],
             **{k: t[k] for k in ("date", "format", "news", "source", "who", "what", "when") if t.get(k)}}
            for t in got if isinstance(t, dict) and isinstance(t.get("title"), str)]


# the days news told still counts as told in the researcher's never-again list (still_told)
NEWS_FRESH = 3
ON = "whats_on"   # the format of an event near them (knowledge/content.toml)
NEAR = 6          # the most told items a story is compared with: the latest that share a name


TRACKING = re.compile(r"^(utm_\w*|fbclid|gclid|mc_cid|mc_eid)$", re.IGNORECASE)


def article(url: str) -> str:
    """A link that names one article (its host and path, lowercase, "www." and a trailing / left off), or "": a
    page that lists many (a query string, or a last segment with no dash or digit, as a calendar or a schedule)
    names no one story."""
    m = re.match(r"https?://(?:www\.)?([^/?#]+)(/[^?#]*)?(\?[^#]*)?", str(url or "").strip(), re.IGNORECASE)
    # a feed's tracking parameters (utm_source and the like) name no page: a link told with them is its article
    if not m or (m.group(3) and not all(TRACKING.match(p.split("=", 1)[0]) for p in m.group(3)[1:].split("&") if p)):
        return ""
    path = (m.group(2) or "").rstrip("/")
    last = path.rsplit("/", 1)[-1]
    return f"{m.group(1).lower()}{path.lower()}" if len(last) >= 8 and re.search(r"[-0-9]", last) else ""


def still_told(index) -> list[str]:
    """The told titles that still count as told: every lasting piece, and news of the last NEWS_FRESH days.
    The researcher's never-again list: news of an older game or show is no repeat, and listing it had it steer away
    from its topics' new news (2026-12-17)."""
    return list(dict.fromkeys(t["title"] for t in index.items if not t.get("news") or fresh(t.get("date"), index.today)))


def plain_name(name: str) -> str:
    """A name as it's compared: lowercase, no accents, punctuation or leading "the"."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"^the ", "", " ".join(re.findall(r"[a-z0-9]+", text)))


def same_name(one: str, other: str) -> bool:
    """Whether two plain names can be the same one's: equal, or one the last words of the other ("Plante", "Jacques
    Plante"), four letters at least; never the first, which are as often a city ("Philadelphia", "Philadelphia Union")."""
    if one == other:
        return bool(one)
    short, long = sorted((one, other), key=len)
    return len(short) >= 4 and long.endswith(" " + short)


def names_of(story) -> list[str]:
    """Who a new story is about: the names it was given, else the ones its title and what happened hold (a small model
    leaves a field empty, and a story is never dropped for that)."""
    given = [n for w in story.who if (n := plain_name(w))]
    return given or [plain_name(m) for m in re.findall(r"[A-Z][\w'\u2019.-]+(?: [A-Z][\w'\u2019.-]+)+",
                                                       f"{story.title}. {story.what}")]


class ToldIndex:
    """What's been told, for the repeat check: each item (title, date, format, source and its fingerprint: who, what,
    when) or a bare title from the plan's list. `today` says how fresh a told news item is."""

    def __init__(self, told: list, today: str | None = None):
        dicts = [t for t in told if isinstance(t, dict)]
        named = {t["title"] for t in dicts}
        self.items = dicts + [{"title": t} for t in dict.fromkeys(x for x in told if isinstance(x, str)) if t not in named]
        self.names = [[n for w in t.get("who") or () if (n := plain_name(w))] for t in self.items]
        self.today = today


def told_same(story, index: ToldIndex) -> str | None:
    """The told title a story surely repeats, by code alone: the same article, or the same title. For news and what's on,
    whose titles and pages come round (a venue's calendar lists every show), the title only in its first days."""
    link, title = article(story.source), plain_name(story.title)
    for t in index.items:
        passing = t.get("news") or t.get("format") == ON
        if link and link == article(t.get("source")) and t.get("format") != ON:
            return t["title"]
        if title and title == plain_name(t["title"]) and (not passing or fresh(t.get("date"), index.today)):
            return t["title"]
    return None


def near(story, index: ToldIndex) -> list[dict]:
    """The told items a story might repeat: those that share a name with it, or whose full name it mentions. The rarest
    name first, then the latest: a team told every day never crowds out the one item about the story's own person. One
    told with no fingerprint is matched by its article and title alone (told_same)."""
    mine, said = names_of(story), f" {plain_name(story.title + ' ' + story.text)} "
    shared = [{n for n in theirs if any(same_name(m, n) for m in mine) or " " in n and f" {n} " in said} for theirs in index.names]
    often = collections.Counter(n for names in shared for n in names)
    hits = sorted((t for t, names in zip(index.items, shared) if names), key=lambda t: str(t.get("date") or ""), reverse=True)
    rarest = {id(t): min(often[n] for n in names) for t, names in zip(index.items, shared) if names}
    return sorted(hits, key=lambda t: rarest[id(t)])[:NEAR]


class Verdict(BaseModel):
    number: int = Field(description="the new story's number")
    repeats: int = Field(default=0, description="the number of the told story it is again, or 0 when it's new or you're unsure")


class Verdicts(BaseModel):
    stories: list[Verdict]


SAME = Agent(output_type=Verdicts, retries=1)


def _print_line(who, what: str, when: str, title: str) -> str:
    return f"{title} | about: {'; '.join(who or []) or '-'} | what happened: {what or '-'} | when: {when or '-'}"


async def retellings(deps, model, usage, found: list, index: ToldIndex) -> dict[int, str]:
    """{a story's number: the told title it repeats}. Code settles the same article and the same title; a story that
    shares a name with one told is compared with it by a small model, in one request for them all, by who, what and when
    (0.120.0: before, by the words they shared, and "team" and "year" made a player's story a year-end round-up). One
    it's unsure of, and all of them when it doesn't answer, are new: a repeat costs less than a good story lost."""
    out = {s.number: t for s in found if (t := told_same(s, index))}
    maybe = {s.number: (s, hits) for s in found if s.number not in out and (hits := near(s, index))}
    if not maybe:
        return out
    told = list({id(t): t for _, hits in maybe.values() for t in hits}.values())
    ref = {id(t): n for n, t in enumerate(told, 1)}
    prompt = ("# Told before\n" + "\n".join(f"{n}. ({t.get('date') or 'no date'}) "
                                            + _print_line(t.get("who"), t.get("what") or "", t.get("when") or "", t["title"])
                                            for n, t in enumerate(told, 1))
              + "\n\n# New\n" + "\n".join(
                  f"{n}. " + _print_line(getattr(s, "who", None), s.what, s.when, s.title)
                  + f"\n   compare with told: {', '.join(str(ref[id(t)]) for t in hits)}" for n, (s, hits) in maybe.items()))
    try:
        got = (await _ask(deps, "research", SAME, model, prompt, usage, "LOW", label="same", guide="same")).output.stories
    except Exception as e:  # noqa: BLE001 - a check only: the stories stand
        logline(deps, f"told check: not compared ({type(e).__name__})")
        return out
    for v in got:
        if v.number in maybe and 1 <= v.repeats <= len(told) and any(told[v.repeats - 1] is t for t in maybe[v.number][1]):
            out[v.number] = told[v.repeats - 1]["title"]
    return out


class Print(BaseModel):
    number: int = Field(description="the item's number")
    about: str = Field(description=ABOUT_TOLD)


class Prints(BaseModel):
    items: list[Print]


PRINTER = Agent(output_type=Prints, retries=1)
A_BATCH = 20   # told items described in one request (of 55, a small model left out more than half)
A_TURN = 100   # and in one workout, the latest first: 431 at once took 83 s and 9 cents (2026-12-27)
DESCRIBE_WAIT = 45   # seconds a batch may take before it's left for the next workout


async def described(deps, model, usage, told: list[dict]) -> list[dict]:
    """`told` with fingerprints: items told before 0.120.0 are described once, from their title and key words, and saved
    (content describe), the latest A_TURN of them a workout. A batch that fails or drags is left for the next one."""
    bare = sorted((t for t in told if not t.get("who") and t.get("date")), key=lambda t: t["date"], reverse=True)[:A_TURN]
    if not bare:
        return told
    batches = [bare[i:i + A_BATCH] for i in range(0, len(bare), A_BATCH)]

    async def one(batch):
        try:
            r = await asyncio.wait_for(_ask(deps, "research", PRINTER, model, "\n".join(
                f"{n}. ({t['date']}) {t['title']} | words it used: {' '.join(t.get('keys') or []) or '-'}"
                for n, t in enumerate(batch, 1)), usage, "LOW", label="describe", guide="describe"), DESCRIBE_WAIT)
        except Exception as e:  # noqa: BLE001 - left for next time
            logline(deps, f"told check: {len(batch)} told items not described ({type(e).__name__})")
            return []
        return [(batch[p.number - 1], got) for p in r.output.items if 1 <= p.number <= len(batch)
                and (got := [*about_parts(p.about), "", ""])[0]]
    rows = []
    for t, (who, what, when, *_) in (x for got in await asyncio.gather(*map(one, batches)) for x in got):
        t.update(who=[w.strip() for w in who.split(";") if w.strip()][:6], what=what, when=when)
        rows.append({k: t[k] for k in ("date", "title", "who", "what", "when")})
    if rows:
        await asyncio.to_thread(_save_prints, deps, rows)
    return told


def _save_prints(deps, rows: list[dict]) -> None:
    from .. import engine
    at = os.path.join(deps.home, "workouts", "research", ".describe.json")
    try:
        with open(at, "w", encoding="utf-8") as f:
            json.dump(rows, f)
        r = engine.run(deps.engine_root, deps.home, ["content", "describe", "--from", at], timeout=tools.TIMEOUT)
        logline(deps, f"told check: {len(rows)} told items described, exit {r.code}")
    except OSError as e:
        logline(deps, f"told check: descriptions not saved ({type(e).__name__})")
    finally:
        if os.path.exists(at):
            os.remove(at)


def fresh(date, today) -> bool:
    """Whether a told item's day is within NEWS_FRESH days of today (or either is unknown, when it's matched as
    before)."""
    try:
        return (datetime.date.fromisoformat(str(today)) - datetime.date.fromisoformat(str(date))).days <= NEWS_FRESH
    except ValueError:
        return True


def open_holds(skeleton: str, limit: float = SILENCE) -> tuple[str, dict[int, float]]:
    """The skeleton with each fixed hold or pause over `limit` seconds taken out, and those seconds by segment: the
    coach talks through them instead (a skeleton's set of "go", forty seconds of hold, "rest" was kept as written
    and the whole draft rewritten after, in 0.50.3's loop)."""
    freed: dict[int, float] = {}
    out, n = [], 0
    for line in skeleton.split("\n"):
        if SEGMENT.match(line):
            n += 1
        elif n:
            def drop(m):
                if float(m.group(1)) <= limit:
                    return m.group(0)
                freed[n] = freed.get(n, 0) + float(m.group(1))
                return ""
            line = TIMED.sub(drop, line)
            if not line.strip() and freed.get(n):
                continue
        out.append(line)
    return "\n".join(out), freed


def words_a_second(segs: list, budget: dict) -> float:
    """The coach's pace, from the budgets of the segments that hold no markers."""
    plain = [(n, s) for n, (_, _, s, body) in enumerate(segs, 1) if not tools.MARK.search("\n".join(body))]
    seconds = sum(s for _, s in plain)
    return sum(budget.get(n, 0) for n, _ in plain) / seconds if seconds else 2.5


# The places a session has for a piece, by its minutes, before the skeleton says: since timed sets carry pieces too
# (0.82.0) five 20-minute sessions had 15 to 22 (2026-11-22), where minutes / 2.6 asked for 8, so every session
# paid for a second research request, with searches of its own, to write the other 7 to 14. At 0.9 (18 for 20
# minutes) the skeletons' 20 to 23 places still sent 7 of 14 paid runs to a top-up (2026-11-22), whose one search
# isn't held: told "at most 1", it made 2 and 4, and OpenRouter doesn't hold max_uses on Gemini's search either (3 of
# 3 with max_uses 1). A piece more costs about a twenty-fifth of a cent in words; a top-up, 2 to 6 cents.
PIECES_A_MINUTE = 1.15
# The web searches one research request may make. A search is the dearest thing a script buys (about 1.4 cents each
# through OpenRouter, against a cent or so for the whole request's tokens), and a session made 6 to 10 across its two
# requests: one page on a topic feeds a serial's beats, a quiz and a profile, so the researcher is told to make each count.
# Three since 0.102.3 (four before): through the bench's gate on 2026-12-16 the cap held at 3.0 a session against 4.4,
# research cost 1.4 cents less and the scripts were judged level twice (15 of 30 each time, stories 0.15 of a point
# lower); two saved a cent more and lost 0.4 of a point on stories for a listener with no feeds.
SEARCHES = 3
TOP_UP_SEARCHES = 1


def pieces_for(minutes: int) -> int:
    """How many stories to ask for before the skeleton exists."""
    return max(2, round(minutes * PIECES_A_MINUTE))


def aim(model) -> float:
    """The share of a segment's budget the host is asked for: its model's own where one was measured (AIMS, by a
    part of the model's id), else its family's."""
    name = str(getattr(base_model(model), "model_name", "") or "")
    for part, share in AIMS.items():
        if part not in ("gemini", "other") and part in name:
            return share
    return AIMS["gemini" if is_gemini(model) else "other"]


def asked(n: int, body: list[str], budget: dict, model) -> int:
    """The words the host is asked for in segment `n`: a share of its budget, since the host writes long (all of
    them where a bare [hold] keeps the segment its length, since a word short there is a second of silence)."""
    return round(budget.get(n, 0) * (1 if "[hold]" in "\n".join(body) else aim(model)))


def shares(n: int, words: int, budget: dict, rests: dict) -> tuple[int, int]:
    """A story slot's words as (the coaching's, the story's), in proportion to the slot's budget."""
    story = round(words * rests[n][1] / budget[n]) if budget.get(n) else 0
    return words - story, story


def place(told: list, rests: dict, marked: set, in_order: bool = False) -> dict:
    """The stories by slot, in the order told: each slot takes the first story left that suits it (steady work or a
    rest), else the next one, so a quiz isn't told mid-set while a story waits for a rest. `in_order`: the researcher
    wrote piece i for the i-th place, so each takes its own, and a piece dropped as told before leaves its place to
    the spares, never moving the later ones up (a lean stretch whose places were all rests took only the pieces
    marked rest, every one on one topic, 2026-12-16)."""
    if in_order:
        own = {s.number: s for s in told}
        spares = [s for s in told if s.number > len(rests)]
        out = {}
        for i, n in enumerate(sorted(rests), 1):
            pick = own.get(i) or (spares.pop(0) if spares else None)
            if pick is not None:
                out[n] = pick
        return out
    left, out = list(told), {}
    for n in sorted(rests):
        if not left:
            break
        kind = "steady" if n in marked else "rest"
        pick = next((s for s in left if s.lands.strip().lower() == kind), left[0])
        left.remove(pick)
        out[n] = pick
    return out


def _plan_table(segs: list, budget: dict, rests: dict, marked: frozenset = frozenset(), model=None) -> str:
    """The plan as the trainer reads it: each segment's time, label, words and markers, and where a story goes and
    how many of the words are left for the coaching around it (0.59.0: without the words, notes ran as long as the
    segment, and the host wrote about as many words as the notes held)."""
    rows, at = [], 0
    for n, (_, label, secs, body) in enumerate(segs, 1):
        marks = " ".join(m for m in tools.MARK.findall("\n".join(body))
                         if m.lower() not in ("[story]", "[/story]")) or "none"
        words = asked(n, body, budget, model)
        size = f" About {words} words."
        if n in rests:
            coaching, story = shares(n, words, budget, rests)
            size = (f" About {words} words: {story} for a story, told "
                    + ("during the set, after its first cue" if n in marked else "in the rest")
                    + f", and {coaching} for the coaching around it.")
        rows.append(f"#{n} at {at // 60}:{at % 60:02d}, {secs} s, {label}.{size} Markers: {marks}.")
        at += secs
    return "\n".join(rows)


# a set's switch to the other side, as a skeleton marks it: its two sides must last the same, so its story is
# told half on each (a stretch told its whole story on the first side, which ran three times the second, 2026-11-30)
SWITCHES = re.compile(r"\[(?:count\s+\d+\s+|cue\s+)switch(?:\s+sides)?\s*\]", re.IGNORECASE)


def host_plan(segs: list, budget: dict, notes: dict[int, str], placed: dict, marked: frozenset = frozenset(),
              rests: dict | None = None, model=None) -> str:
    """The plan as the host reads it: each segment's time, label, words and markers, the trainer's notes, and the
    story told there, as the researcher's notes, with its share of the words (`rests`: slots' (coach, story) words),
    so a story is told whole rather than summed up and the rest padded with breathing lines."""
    out, at = [], 0
    for n, (_, label, secs, body) in enumerate(segs, 1):
        marks = " ".join(m for m in tools.MARK.findall("\n".join(body))
                         if m.lower() not in ("[story]", "[/story]")) or "none"
        words = asked(n, body, budget, model)
        story = placed.get(n)
        share = ""
        if story is not None and rests and n in rests and budget.get(n):
            coaching, told = shares(n, words, budget, rests)
            share = (f" About {told} of them are the story, told whole with its detail, and about {coaching} the "
                     "coaching around it (the trainer's notes for it), nothing more.")
        elif story is None and (n in marked or (rests is not None and n in rests)
                                or (1 < n < len(segs) and rest_label(label))):
            share = (" No story here: the coaching from the trainer's notes fills it, and nothing from outside "
                     "them. The label names the segment; it's never a story to tell.")
        part = [f"## #{n} at {at // 60}:{at % 60:02d}, {secs} s, {label}",
                f"Write about {words} words.{share} Markers, in order: {marks}.",
                "Trainer's notes:\n" + (notes.get(n, "").strip() or "none")]
        if story is not None:
            where = ("in two halves, one on each side: the first after the first cue and the rest after the switch, "
                     "each half in its own [story] ... [/story], so both sides last the same" if n in marked
                     and SWITCHES.search("\n".join(body)) else
                     "during the set, after the first cue" if n in marked else "in the rest")
            part.append(f"Tell this story here ({where}; {story.format}, {story.topic}):\n{story.text.strip()}")
        out.append("\n".join(part))
        at += secs
    return "\n\n".join(out)


def _home_text(deps, rel: str) -> str:
    """A file of the listener's, without its +++ settings block (the tools' settings, not the writer's)."""
    try:
        text = _read(os.path.join(deps.home, rel))
    except OSError:
        return ""
    return text.split("+++", 2)[2] if text.startswith("+++") and text.count("+++") >= 2 else text


def never_said(deps) -> str:
    """The listener's Never bring up lines as a section for the writers who speak (the host and the review): the
    researcher reads them with the rest of content.md, but the host is handed the date and the weather beside them,
    and named the weekday to a listener whose list rules it out (2026-11-22). Template hints and "nothing" left
    out, as interests.never reads them; "" when there are none."""
    lines = []
    for ln in _section(_home_text(deps, "content.md"), "Never bring up").split("\n")[1:]:
        text = ln.strip().lstrip("-* ").strip()
        if text and not text.startswith("[") and text.casefold() not in ("nothing", "none"):
            lines.append(f"- {text}")
    if not lines:
        return ""
    return ("# Never bring up\n\nThe listener's own list: none of it is said anywhere in the script, in a story or "
            "a line of coaching, whatever the notes, the time or the weather here give.\n" + "\n".join(lines) + "\n\n")


def _stock(deps, plan: str) -> str:
    """Each stock piece the plan names, read from the listener's folder (a path that leaves it is skipped)."""
    out = []
    for path in STOCK.findall(plan):
        real, _ = tools._mine(deps, path)
        if real is None:
            continue
        try:
            out.append(f"### {os.path.basename(path)}\n{_read(real).strip()}")
        except OSError:
            pass
    return "\n\n".join(out)


def transient(e: BaseException) -> bool:
    """A failure worth carrying on past, as the places' coaching only: a server error, a 429 that isn't a quota, a
    timeout or a dropped connection. A refused key, a quota, a usage limit or a bug is the turn's, as providers.explain
    tells them apart."""
    from ..providers import _QUOTA_WORDS
    if isinstance(e, ModelHTTPError):
        body = str(e.body).lower()
        return e.status_code >= 500 or (e.status_code == 429 and not any(w in body for w in _QUOTA_WORDS))
    return isinstance(e, (ModelAPIError, TimeoutError, ConnectionError, asyncio.TimeoutError))


def logline(deps, text: str) -> None:
    """A line for the worker's log: what the room did and how long it took, never what it read or wrote."""
    if getattr(deps, "log", None) is not None:
        try:
            deps.log("room " + text)
        except Exception:  # noqa: BLE001 - a log line never fails the turn
            pass


def _tokens(result) -> tuple[int, int]:
    """The tokens in and out of one writer's run (its own requests, not the turn's)."""
    got_in = got_out = 0
    for m in result.new_messages():
        u = getattr(m, "usage", None)
        if u is not None:
            got_in += u.input_tokens or 0
            got_out += u.output_tokens or 0
    return got_in, got_out


def base_model(model):
    """The provider's own model under any wrappers (the turn's Narrated, the site's costs.Metered), so a
    check on its kind sees the model that answers, never the wrapper."""
    seen = 0
    while hasattr(model, "wrapped") and seen < 8:
        model, seen = model.wrapped, seen + 1
    return model


# A block draft's own models, through OpenRouter: one plans and researches, held up by code (planner.py, blockwriter.teller),
# and one writes every word. The writer is the setting HARMONICFITNESS_WRITER: "helium" unless it says "sonnet". From one
# prompt (2026-12-27) Helium wrote a 30-minute script for 5 cents and Sonnet for 13; more thinking (12 and 20 cents) read
# no better, and what made Helium stiff was the long forms ("I am", "let us"), which host.md now asks it to leave out.
HOSTS = {"helium": "google/gemini-helium", "sonnet": "anthropic/claude-sonnet-5.6"}
AIDE = "meta/muse-ember-1.1"
PAUSE = 4   # seconds before a request the service turned away is sent again: a busy model refused two in half a second
BLOCK_MODELS = {"plan": AIDE, "research": AIDE, "host": HOSTS.get(os.environ.get("HARMONICFITNESS_WRITER", "").strip().lower(), HOSTS["helium"])}


def block_model(deps, who: str, model):
    """The model a block draft's `who` (BLOCK_MODELS) works with; the turn's own where it isn't OpenRouter's (a test's, the
    bench's CLI) or nothing can make another."""
    make = getattr(deps, "model_for", None)
    return make(BLOCK_MODELS[who]) if make is not None and type(base_model(model)).__name__ == "OpenRouterModel" else model


def stands_in(e: BaseException, model, own) -> bool:
    """Whether another model should do what `model` failed at: any refusal of its own (withdrawn, a prompt it won't
    take, its host's limit), a failure to answer or an answer of the wrong shape. Not the site's key refused or out of
    credit, which every model shares, and with only the turn's `own` model, just what passes (transient)."""
    if transient(e) or isinstance(e, UnexpectedModelBehavior):
        return True
    return model is not own and isinstance(e, ModelHTTPError) and e.status_code not in (401, 402)


def writer_model(deps, who: str, model):
    """The model writer `who` writes with: its own (MODELS), made by the turn (deps.model_for: on the site's key,
    and counted in the job's cost), else `model`, the turn's. A top-up is the researcher's, whose conversation it
    goes on from."""
    wanted = MODELS.get("research" if who == "top-up" else who)
    make = getattr(deps, "model_for", None)
    return make(wanted) if wanted and make is not None else model


def is_gemini(model) -> bool:
    """A Gemini model, on a Gemini key (GoogleModel) or through OpenRouter ("google/..."): the models whose word
    aim and patience were measured (AIMS, PATIENCE)."""
    model = base_model(model)
    name = type(model).__name__
    return name == "GoogleModel" or (name == "OpenRouterModel" and str(model.model_name).startswith("google/"))


# OpenRouter's reasoning for each of Gemini's thinking levels. Through OpenRouter effort "medium" thinks far longer than
# Gemini direct's MEDIUM (4,800 to 9,500 tokens on agent requests, the trainer past its patience) and "low" thinks
# nothing on the trainer and host, so MEDIUM and HIGH are a budget of tokens, which OpenRouter passes on to Gemini.
# Any other model through OpenRouter is sent the same (its `reasoning` is one setting for every maker's models), so a
# writer moved to another model thinks about as hard as the one it replaced.
OPENROUTER_REASONING: dict[str, dict] = {
    "HIGH": {"max_tokens": 8000},
    "MEDIUM": {"max_tokens": 4000},
    "LOW": {"effort": "low"},
}
# A model that doesn't keep to a budget is sent an effort in its place, at MEDIUM and HIGH: a part of its id, and
# the effort (Claude Haiku 5.5 thought 11,500 tokens on a budget of 4,000, 2026-12-16).
EFFORT: dict[str, str] = {"muse-ember": "medium"}
# The host that serves a model through OpenRouter, by a part of its id: {"qwen": "Alibaba"}, or several by commas.
# An open-weight model is served by many hosts at different prices and precisions, and the cheapest one answering
# changes from request to request (Qwen 3.8 Flash's first probe went to a host that refused it as rate-limited,
# 2026-12-16), so a writer moved to one names its host and takes no other. Empty on the site.
ROUTE: dict[str, str] = {}
# A writer reads the listener's limits and who they are, so its request goes only to hosts that don't keep or train on it.
PRIVATE = {"data_collection": "deny"}


def thinking_settings(model, level: str | None) -> dict | None:
    """The model settings that set a model's thinking at `level` (HIGH, MEDIUM or LOW): Google's own thinking
    level on a Gemini key, or OpenRouter's reasoning for any model through it. None for any other model, which
    thinks at its provider's default."""
    kind = type(base_model(model)).__name__
    if not level or kind not in ("GoogleModel", "OpenRouterModel"):
        return None
    if kind == "GoogleModel":
        return {"google_thinking_config": {"thinking_level": level}}
    name = str(getattr(base_model(model), "model_name", ""))
    effort = next((e for part, e in EFFORT.items() if part in name), None)
    if effort and ("max_tokens" in OPENROUTER_REASONING[level] or effort == "none"):   # "none": no thinking at any level
        return {"openrouter_reasoning": {"effort": effort}}
    return {"openrouter_reasoning": dict(OPENROUTER_REASONING[level])}


def cache_settings(model) -> dict:
    """The cache marks for a request through OpenRouter: Gemini there honours one mark, the last, and caches the
    prefix up to it. Marked on the instructions (with the tools), each request of a turn reads them from cache, and
    even a first one is billed at the cache's price (0.37 cents against 2.34 for 31k tokens, the key's spend
    agreeing, 2026-12-17). A mark on the conversation's last message, as the agent sent, moved every request, so
    nothing was ever read back, and counted the prompt twice. The mark is placed only on instructions given to the
    run as a fixed string: pydantic-ai drops it when a function made any of them (agent.instructions). Another model
    keeps both marks; any other provider gets none."""
    base = base_model(model)
    if type(base).__name__ != "OpenRouterModel":
        return {}
    if is_gemini(base):
        return {"openrouter_cache_instructions": True}
    return {"openrouter_cache_instructions": True, "openrouter_cache_messages": True}


def _thinking(model, level: str) -> dict | None:
    settings = {**(thinking_settings(model, level) or {}), **cache_settings(model)} or None
    base = base_model(model)
    name = str(getattr(base, "model_name", ""))
    hosts = next((h for part, h in ROUTE.items() if part in name), None) if type(base).__name__ == "OpenRouterModel" else None
    if not hosts:
        return {**settings, "openrouter_provider": dict(PRIVATE)} if type(base).__name__ == "OpenRouterModel" else settings
    only = [h.strip() for h in hosts.split(",") if h.strip()]
    return {**(settings or {}), "openrouter_provider": {**PRIVATE, "only": only, "allow_fallbacks": False}}


async def _ask(deps, who: str, agent: Agent, model, prompt: str, usage, level: str, capabilities=(), history=None,
               label: str | None = None, guide: str | None = None):
    """One writer's call, on its own model where it has one (writer_model); cut off by Gemini's own deadline (504,
    thinking too long), it's asked again a level lower, as it is when it runs past its PATIENCE. Only a Gemini model
    is asked again (0.76.0): the patience is Gemini's, measured, and any other model's second ask would be a request
    paid for twice on a guess, so it gets one ask with no patience, within the client's own timeout and the turn's
    clock. `label` names its requests in the cost items in place of `who` (the researcher's second pass);
    `guide` the instructions it writes by, where they aren't its own (the host's of a block draft)."""
    model = writer_model(deps, who, model)
    lower = LEVELS[LEVELS.index(level) + 1:] if level in LEVELS and is_gemini(model) else ()
    began = time.monotonic()
    try:
        with costs.asking(label or who):   # its requests itemized as this writer's (the task below copies the context)
            result = await asyncio.wait_for(
                agent.run(prompt, model=model, instructions=guides(deps.engine_root)[guide or who],
                          model_settings=_thinking(model, level), usage=usage, capabilities=list(capabilities),
                          message_history=history),
                timeout=PATIENCE.get(who) if lower else None)
    except (ModelHTTPError, asyncio.TimeoutError) as e:
        if isinstance(e, ModelHTTPError) and e.status_code != 504 or not lower:
            logline(deps, f"{who} {level} failed {time.monotonic() - began:.1f}s ({type(e).__name__})")
            raise
        logline(deps, f"{who} {level} gave up {time.monotonic() - began:.1f}s "
                   f"({'504' if isinstance(e, ModelHTTPError) else 'past its patience'}), asked again at {lower[0]}")
        return await _ask(deps, who, agent, model, prompt, usage, lower[0], capabilities, history, label, guide)
    found = sum(isinstance(p, NativeToolCallPart) for m in result.new_messages() for p in m.parts)
    retried = sum(isinstance(p, RetryPromptPart) for m in result.new_messages() for p in m.parts)
    deps.room_searches += found
    got_in, got_out = _tokens(result)
    logline(deps, f"{who} {level} {time.monotonic() - began:.1f}s, {got_in} tokens in, {got_out} out"
               + (f", {found} web searches" if found else "")
               + (f", asked again {retried} time{'s' if retried != 1 else ''} for its answer's shape" if retried else ""))
    return result


def place_lines(spots: list[tuple[str, int]]) -> str:
    """The skeleton's places as the researcher reads them: each, in order, with where it's told and its words."""
    return "\n".join(f"{i}. {'during steady work, while they move' if kind == 'steady' else 'in a rest'}, about "
                     f"{words} words once told" for i, (kind, words) in enumerate(spots, 1))


# the spares the lean researcher writes past the skeleton's places: a story found told before is dropped and a spare
# takes its place, where a second pass searched again (about 4 cents) for what a spare costs in words
SPARES = 1


async def stories(deps, model, usage, draft: str, minutes: int, search=(),
                  spots: list[tuple[str, int]] | None = None, brief_for: "Brief | None" = None) -> list[Told]:
    """The session's stories, in the order told. Started as the brief is saved, it needs nothing from the skeleton,
    so it runs while the agent plans; an item told before is written again, once. `spots` (lean: the skeleton's places,
    each as (steady or rest, its story's words)): one piece for each, in their order, and one spare. `brief_for`: a
    block draft's own request in place of that one (blockwriter)."""
    full, _ = tools._mine(deps, draft)
    brief = _read(full[:-len(".draft.txt")] + ".brief.md") if full else ""
    plain = replace(deps, say=None)
    plan, feeds, checked = await asyncio.gather(
        asyncio.to_thread(tools.run, plain, ["content", "plan", "--minutes", str(minutes)]),
        asyncio.to_thread(tools.run, plain, ["feeds"]),
        asyncio.to_thread(checked_told, plain, minutes))
    research = _home_text(deps, f"workouts/research/daily/{deps.today}.md")
    titles = ToldIndex([*told_titles(plan.output), *checked], deps.today)   # the plan's list, and the last year's
    never = "\n".join(f"- {t}" for t in still_told(titles))
    count = brief_for.count if brief_for else pieces_for(minutes) if spots is None else len(spots) + SPARES
    agent, guide = (brief_for.agent, brief_for.guide) if brief_for else (RESEARCHER, None)
    plan_text = re.sub(r"\n## Restock.*", "", plan.output, flags=re.DOTALL).strip()
    # the plan's told list is the never-again list below, title for title: given twice, it was two thirds of the
    # plan (24,000 of 36,000 characters on a year of stories), sent again with each search (2026-12-17)
    plan_text = re.sub(r"\n## Told before:.*?(?=\n## |\Z)", "", plan_text, flags=re.DOTALL)
    if brief_for:   # the plan's formats and its mix are the other request's
        plan_text = re.sub(r"\A.*?(?=\n## Topics due)|\n## Formats.*?(?=\n## |\Z)", "", plan_text, flags=re.DOTALL).strip()
    prompt = (f"Now: {deps.now}.\n\n{brief.split(chr(10) + '## ', 1)[0].strip()}\n\n{_section(brief, 'The listener')}\n\n"
              f"# Their profile\n\n{_home_text(deps, 'profile.md').strip()}\n\n# What they like\n\n"
              f"{_home_text(deps, 'content.md').strip()}\n\n# The content plan\n\n{plan_text}\n\n"
              + (f"# The stock\n\n{_stock(deps, plan.output)}\n\n" if STOCK.search(plan.output) else "")
              + (f"# Today's research sheet\n\n{research.strip()}\n\n" if research else "")
              + f"# Today's feeds sheet\n\n{(feeds.output if feeds.code == 0 else '').strip() or 'none today'}\n\n"
              + (f"# Told before: never again\n\nEvery piece they've heard in the last year, and the news of the last few days. None of these comes back, "
                 f"from any angle (the same person, event or record told another way is the same story):\n\n{never}\n\n"
                 if never else "")
              + (brief_for.ask if brief_for else f"# What to write\n\nThe session runs {minutes} minutes, with about {count} places for a piece: some during "
              f"steady timed work, while they move, and some in the rests. {count} pieces, each with notes enough for "
              f"about {STORY_WORDS} words once told (anywhere from {STORY_WORDS // 2} to {STORY_WORDS * 4 // 3}), each "
              "marked steady or rest by where it suits (the plan's formats say where each kind lands). The last two are spares, told only if "
              f"there's room: nothing else depends on them. Search the web at most {SEARCHES} times in all."
                 if spots is None else
                 f"# What to write\n\nThe session runs {minutes} minutes. Its places for a piece, in the order told:\n\n"
                 f"{place_lines(spots)}\n\nWrite one piece for each place, numbered as the places are and marked "
                 f"steady or rest as its place is, then {('one spare' if SPARES == 1 else str(SPARES) + ' spares')}, told only if a piece is dropped. They're told in "
                 "that order, so a question comes before its answer and a serial's beats run in order; where the plan "
                 "has two topics or more due and there are three places or more, draw on at least two, taking turns; "
                 "never tell one item twice. "
                 f"Search the web at most {SEARCHES} times in all."))
    told, checked = await asyncio.gather(   # those told before 0.120.0 are described meanwhile, once
        _ask(deps, "research", agent, model, prompt, usage, LEVEL["research"], capabilities=search,
             **({"guide": guide} if guide else {})),
        described(deps, model, usage, checked))
    titles = ToldIndex([*told_titles(plan.output), *checked], deps.today)
    deps.research_history = told.all_messages()   # what a top-up goes on from, once the skeleton's places are known
    found = {s.number: s for s in told.output.stories}
    repeats = await retellings(deps, model, usage, list(found.values()), titles)
    small = {n for n in repeats if getattr(found[n], "kind", "story") != "story"}   # a block draft's short items
    for n, t in repeats.items():   # each repeat by name, so the log shows what the told check caught
        logline(deps, f"research: story {n} \"{found[n].title}\" ({found[n].source[:90]}) retells \"{t}\"")
    # the skeleton's places, when the writers know them by now (the skeleton is usually done before the research):
    # enough new stories for those need no second request (2026-11-30: 14 new for 10 places waited 16 s on one)
    places = getattr(deps, "places", None) if isinstance(getattr(deps, "places", None), int) else None
    if brief_for:   # a short item told before is dropped, never worth a request; a story is written again, one a place
        found, repeats = ({n: x for n, x in had.items() if n not in small} for had in (found, repeats))
    kept = None if brief_for else without_retold(found, repeats, count if places is None else places + 2)
    if kept is not None:
        logline(deps, f"research: {len(repeats)} told before, dropped for spares")
        return kept
    if repeats:
        short = len(repeats) if places is None else max(1, places - (len(found) - len(repeats)))
        ask = dict(list(repeats.items())[:short])
        logline(deps, f"research: {len(repeats)} told before, {len(ask)} asked again")
        again = await _ask(deps, "research", agent, model, (
            "Write these again, whole, each about another item, none of them on the told-before list, and return "
            "only these: " + "; ".join(f"story {n} retells \"{t}\", told before" for n, t in ask.items()) + "."),
            usage, LEVEL["research"], capabilities=search, history=told.all_messages(), label="research again",
            **({"guide": guide} if guide else {}))
        # the second pass is checked as the first was: a retelling there is dropped, never told
        wrote = [s for s in again.output.stories if s.number in ask]
        still = await retellings(deps, model, usage, wrote, titles)
        for s in wrote:
            if s.number in still:
                logline(deps, f"research: story {s.number} again \"{s.title}\" ({s.source[:90]}) retells \"{still[s.number]}\"")
        fresh = {s.number: s for s in wrote if s.number not in still}
        for n in repeats:
            found.pop(n)
        found.update(fresh)
        if len(fresh) < len(ask):
            logline(deps, f"research: {len(ask) - len(fresh)} retold again, dropped")
        deps.research_history = again.all_messages()
    return [found[n] for n in sorted(found)]


async def top_up(deps, model, usage, got: list, places: int, titles, search=()) -> list:
    """More pieces when the skeleton has more places than the researcher wrote for (it wrote before the skeleton
    existed): the researcher goes on from its own run, while the trainer works. A place left without one gets
    coaching only, and the host is told so: a rest whose label named a topic got a story made up from the label
    alone (2026-11-02)."""
    short = places - len(got)
    history = getattr(deps, "research_history", None)
    if short <= 0 or not history:
        return got
    first = max((s.number for s in got), default=0) + 1
    try:
        more = await _ask(deps, "top-up", RESEARCHER, model, (
            f"The session has {places} places for a piece, {short} more than these. Write {short} more the same "
            f"way, numbered from {first}, each a different item from those above and nothing the plan lists as "
            f"told; return only the new ones. Write them from what you already found where it holds more than "
            f"you used, and search at most {TOP_UP_SEARCHES} more time{'s' if TOP_UP_SEARCHES != 1 else ''}."), usage, LEVEL["research"], capabilities=search, history=history)
    except Exception:  # noqa: BLE001 - the places it would have filled get coaching only
        logline(deps, "top-up failed: those places get coaching only")
        return got
    repeats = await retellings(deps, model, usage, more.output.stories, titles)
    new = [s for s in more.output.stories if s.number not in repeats][:short]
    return got + [s.model_copy(update={"number": first + i}) for i, s in enumerate(new)]


def without_retold(found: dict, repeats: dict, count: int) -> list | None:
    """The stories without those told before, when what's left still fills all but the two spares asked for (so
    nothing waits on the researcher writing them again); None when there are repeats and too few would be left."""
    if not repeats:
        return None
    left = [found[n] for n in sorted(found) if n not in repeats]
    return left if len(left) >= max(1, count - 2) else None


# an old must-say label at the head of a script's line ("SAY EXACTLY:"): the trainer no longer writes them, and one
# the coach read aloud (2026-11-05) is taken off any line that still carries one, never refused
SAY_LABEL = re.compile(r"^[ \t]*(?:[-*][ \t]*)?SAY(?: EXACTLY|,? EVERY PART KEPT)[ \t]*[:\-–—][ \t]*",
                       re.IGNORECASE | re.MULTILINE)


def numbered(text: str) -> str:
    """A draft with each @@ line numbered, as the lint numbers segments, for the trainer's review."""
    n = 0
    out = []
    for line in text.split("\n"):
        if SEGMENT.match(line):
            n += 1
            line = f"#{n} {line}"
        out.append(line)
    return "\n".join(out)


async def placed_stories(deps, model, usage, path: str, search, segs: list, rests: dict, wanted: list | None) -> list[Told]:
    """The stories for a skeleton's places (`rests`): started as the brief was saved, or written now, and topped up to
    the places. `wanted` (lean): the places as the researcher reads them, each as (steady or rest, its story's words)."""
    plain, lean = replace(deps, say=None), wanted is not None
    minutes = max(1, round(sum(s for _, _, s, _ in segs) / 60))
    job = deps.content_job if deps.content_job is not None and deps.content_for == path and not lean else None
    waited = time.monotonic()
    got = None
    if job is not None:
        ready = job.done()
        try:
            got = await asyncio.wrap_future(job)
            logline(deps, "research " + ("was ready" if ready else
                                      f"waited for {time.monotonic() - waited:.1f}s"))
        except Exception:  # noqa: BLE001 - the early run failed: write them now instead
            logline(deps, "research: the early run failed, written now")
    if got is None:
        try:   # lean: written now, for the skeleton's own places
            got = await stories(deps, model, usage, path, minutes, search, spots=wanted)
        except Exception as e:  # noqa: BLE001 - narrowed below: only a transient failure is carried past
            if not transient(e):   # a refused key, a quota, a usage limit, a bug: as before, the turn's
                raise
            if lean:   # lean has no early run to fall back on: once more, as an early run's failure got
                logline(deps, "research failed: written again")
                try:
                    got = await stories(deps, model, usage, path, minutes, search, spots=wanted)
                except Exception as again:  # noqa: BLE001 - as the first
                    if not transient(again):
                        raise
                    got = None
        if got is None:
            # a 504 both times, 2026-11-09: coaching only
            logline(deps, "research failed twice: every place gets coaching only" if job is not None else
                    "research failed: every place gets coaching only")
            return []
    if len(got) < len(rests):
        known = await asyncio.to_thread(checked_told, plain, minutes)
        got = await top_up(deps, model, usage, got, len(rests), ToldIndex(known, deps.today), search)
    return got


async def write(deps, model, usage, path: str, search=(), name: str | None = None,
                coach: str | None = None) -> tuple[str, str]:
    """The script's words for the skeleton at `path`: the researcher's notes (started with the brief, or now) and the
    trainer's beside them, the host's script from both, then the trainer's review, checked by the build `name` and
    `coach` write_script was given (else the stem's name and the brief's coach). (the draft, a note for the agent)."""
    full, rel = tools._mine(deps, path)
    if full is None:
        raise NotReady(rel)
    try:
        skeleton = _read(full)
    except OSError:
        raise NotReady("no such draft yet: write the skeleton with write_file first") from None
    if not tools.is_skeleton(skeleton):
        raise NotReady("write_script fills a skeleton (the @@ lines with their counts and holds, no words yet); this "
                       "draft has words: fix it with edit_segments")
    if tools.is_block_draft(skeleton):
        from . import blockwriter   # noqa: PLC0415 - it imports this module
        return await blockwriter.write(deps, model, usage, path, search, name, coach)
    plain = replace(deps, say=None)
    name, coach = name or tools.build_name(path), coach or deps.brief_coach
    report = deps.reports.get(path)
    if report is None:
        if not (name and coach):
            raise NotReady("build the skeleton first (write_file with build_name and coach): its word budgets come next")
        began = time.monotonic()
        linted = await asyncio.to_thread(tools.run, plain, ["build", path, name, "--coach", coach, "--lint-only"])
        report = linted.output + "\n" + linted.error
        logline(deps, f"skeleton lint {time.monotonic() - began:.1f}s")
    budget = budgets(report)
    head, segs = split(skeleton)
    if len(budget) < len(segs):
        raise NotReady("the skeleton's word budgets couldn't be read; its lint said: " + report.strip()[:1500])
    try:
        brief = _read(full[:-len(".draft.txt")] + ".brief.md")
    except OSError:
        raise NotReady("no brief beside this draft: run brief with --save for it first") from None
    ids = [i.strip() for ln in head if ln.startswith("movements:") for i in ln.split(":", 1)[1].split(",") if i.strip()]
    rate = words_a_second(segs, budget)
    host = writer_model(deps, "host", model)   # whose word aim the plan's asks are sized by
    skeleton, freed = open_holds(skeleton)
    head, segs = split(skeleton)
    for n, secs in freed.items():   # a long hold's seconds become words: the coach talks them through
        budget[n] = budget.get(n, 0) + round(secs * rate)

    rests, marked = slots(segs, budget), steady(segs)
    deps.places = len(rests)   # the research, still running, needs no more new stories than these (stories)
    began = time.monotonic()
    about, feeds = await asyncio.gather(asyncio.to_thread(tools.run, plain, ["movements", "--about", ",".join(ids)]),
                                        asyncio.to_thread(tools.run, plain, ["feeds"]))
    logline(deps, f"notes and feeds {time.monotonic() - began:.1f}s")
    weather = _section(feeds.output if feeds.code == 0 else "", "Weather") or "not known"
    trainer_prompt = (
        f"Now: {deps.now}.\n\n# The brief\n\n{coach_brief(brief, ids)}\n\n# The coaching notes\n\n"
        f"{about.output.strip()}\n\n# The plan\n\n{head[0] if head else ''}\n"
        f"{_plan_table(segs, budget, rests, frozenset(marked), host)}")

    lean = bool(getattr(deps, "lean", False))
    wanted = [("steady" if n in marked else "rest", rests[n][1]) for n in sorted(rests)] if lean else None

    # the researcher's notes and the trainer's side by side, each from its own material
    if ONE_WRITER:   # design A: code's sheets in place of the trainer's notes
        told = await placed_stories(deps, model, usage, path, search, segs, rests, wanted)
        notes = sheets(segs, about.output, _menu_entries(sections(brief).get("Safe menu", ""), ids))
    else:
        told, noted = await asyncio.gather(placed_stories(deps, model, usage, path, search, segs, rests, wanted),
                                           _ask(deps, "trainer", TRAINER, model, trainer_prompt, usage, LEVEL["trainer"]))
        notes = {x.number: x.notes for x in noted.output.segments}
    placed = place(told, rests, marked, in_order=wanted is not None)   # in order, each to a slot it suits: the spares, last, go when there are fewer

    # the host: every word, from both, as one person talking
    limits = _section(brief, "Today's limits")
    never = never_said(deps)
    host_prompt = (
        f"Now: {deps.now}.\n\n{_section(brief, 'The listener')}\n\n{never}{limits}\n\n# The weather\n\n{weather}\n\n"
        + (f"# Their kit (nothing else is there: no bench, mat or second weight unless it's named here)\n\n"
           f"{_section(coach_brief(brief, ids), 'Equipment notes')}\n\n" if ONE_WRITER else "")
        + f"# The plan\n\nThis coach says about {rate:.1f} words a second, so each segment's words fill its seconds: a "
        f"hold or pause you add takes {rate:.1f} words a second from them.\n\n"
        + (host_plan(segs, budget, notes, placed, frozenset(marked), rests, host) if not ONE_WRITER else
           host_plan(segs, budget, notes, placed, frozenset(marked), rests, host)
           .replace("Trainer's notes:", "Sheet:").replace("the trainer's notes", "the sheet"))
        + (f"\n\n{LEAN_QUIET}" if getattr(deps, "lean", False) else ""))
    hosted = await _ask(deps, "host", HOST, model, host_prompt, usage, LEVEL["host"])
    edits, unasked = without_unasked(hosted.output.segments, placed)
    if unasked:
        logline(deps, f"host told {len(unasked)} stories nobody researched: taken out")
    draft = apply_edits(skeleton, edits)
    spoken = {e.number for e in edits}

    # the trainer's review: the script as the listener hears it, with the build's check and the trainer's notes;
    # each of its edits checked again, and given back while the check still finds something, up to REVIEWS rounds:
    # the room never hands back an edit nobody checked (a last fix went unchecked, the build after the room failed
    # and the agent spent a request on it, 2026-11-03)
    said = "\n\n".join(f"#{n}\n{t.strip()}" for n, t in sorted(notes.items()) if t.strip())
    changed: set[int] = set()
    history = None
    check = await _lint(deps, plain, path, full, name, coach, draft)
    short, long_words = fill_asks(check) if lean and name and coach else ({}, 0)
    if wants_top_up(check, short, long_words):   # lean: the host once, for the words its quiet couldn't hold, or to cut
        now = _read(full)
        topped = await _ask(deps, "host", HOST, model, topup_prompt(short, long_words, now), usage, TOP_UP_LEVEL,
                            history=hosted.all_messages())
        draft = apply_edits(now, topped.output.segments)
        logline(deps, f"host top-up: {len(short)} short, {long_words} words long, {len(topped.output.segments)} "
                      "segments back")
        check = await _lint(deps, plain, path, full, name, coach, draft)
    for attempt in range(LEAN_REVIEWS if lean else REVIEWS):
        # a script the build's check passes needs no review: the check holds the opening's rules, the
        # sides and the menu in code, and a review of a clean script cost a request to restyle it. A story taken
        # out leaves a hole only the review fills, so that script is still read; so is one nobody could check.
        if check.startswith("clean") and (attempt or not unasked):
            break
        if attempt and check == "not checked":
            break
        draft = _read(full) if name and coach else draft
        # lean: the review reads only the segments the check names (and any a story was taken out of)
        named = sorted(set(named_segments(check, draft)) | set(unasked)) if lean else None
        if lean and not attempt and not named:   # nothing a segment's review can fix: the agent gets what's left
            break
        prompt = (f"Now: {deps.now}.\n\n{_section(brief, 'The listener')}\n\n{never}{limits}\n\n"
                  + ("# Taken out\n\n" + "\n".join(
                      f"- #{n} told a story the researcher didn't bring, and it was taken out: fill its time with "
                      "coaching from your notes, nothing from outside them." for n in unasked) + "\n\n"
                     if unasked else "")
                  + (f"# Your notes\n\n{said}\n\n# The script\n\n{numbered(draft)}" if not lean else
                     "# Your notes\n\n" + "\n\n".join(f"#{n}\n{notes[n].strip()}" for n in named
                                                         if notes.get(n, "").strip())
                     + "\n\n# The segments the check names, as they stand (the rest of the script passed)\n\n"
                     + only_segments(draft, named) + f"\n\n{LEAN_QUIET}")
                  + f"\n\n# The build's check\n\n{check}") if not attempt else (
                  f"The build's check after your edit:\n\n{check}\n\nFix what it names; return only those segments.")
        edited = await _ask(deps, "review", REVIEW, model, prompt, usage, LEVEL["review"], history=history)
        history = edited.all_messages()
        draft = apply_edits(draft, edited.output.segments)
        changed |= {e.number for e in edited.output.segments}
        check = await _lint(deps, plain, path, full, name, coach, draft)
    draft = _read(full) if name and coach else draft   # as the last check read it

    keep_told(deps, path, placed)
    note = (f"The writers' room wrote the words: the host told {len(placed)} stories in {len(rests)} places and wrote "
            f"{len(spoken)} of {len(segs)} segments from the trainer's notes, and "
            + (f"the trainer's review changed {len(changed)}. " if history is not None else
               "the build's check passed it as written, so it went without a review. ")
            + ("The site logs the stories told itself once the recording is made: no "
                                   "`content log` for them." if placed else ""))
    return draft, note


def keep_told(deps, path: str, placed: dict) -> None:
    """What was told, for content log: the site logs it itself once the recording is made (agent.log_after), with its
    fingerprint, which a retelling is caught by later (an empty stock slug and key words before it)."""
    def cut(x) -> str:
        return " ".join(str(x).split())[:300]
    deps.told = {"draft": path, "items": [
        " | ".join(f.replace("|", "/") for f in (
            s.topic, s.format, s.title, s.source, "", "",
            "; ".join([cut(w).replace(";", ",") for w in s.who if w.strip()][:6]) or cut("; ".join(m.title() for m in names_of(s)[:4])),
            cut(s.what), cut(s.when))) for _, s in sorted(placed.items())]}


async def _lint(deps, plain, path: str, full: str, name: str | None, coach: str | None, draft: str,
                blocks: bool = False) -> str:
    """The build's check of `draft` (written to `path` first): "clean" and its summary, or its issues. With RETIME
    the build places the draft's time checks first and rewrites the file, which the room reads back after it. In a
    block draft (`blocks`) code places every time and quiet, so there is nothing to retime or fill."""
    if not (name and coach):
        return "not checked"
    began = time.monotonic()
    if getattr(deps, "lean", False) and not blocks:   # what code can fix costs no writer a request
        draft = lone_words(draft)
    await asyncio.to_thread(tools.write_file, deps, path, draft)
    argv = ["build", path, name, "--coach", coach, "--lint-only"]
    r = await asyncio.to_thread(tools.run, plain, argv + (["--names"] if NAMES else []) + (["--retime"] if RETIME and not blocks else [])
                                + (["--fill"] if getattr(deps, "lean", False) and not blocks else []) + (["--join"] if JOIN else []))
    if (RETIME or NAMES or JOIN) and r.code == 70:   # a bug in the step (it writes the draft last, or not at all): the check as it was
        logline(deps, "retime failed (exit 70): the draft checked as written")
        r = await asyncio.to_thread(tools.run, plain, argv)
    out = (r.output + "\n" + r.error).strip()
    logline(deps, f"lint exit {r.code} {time.monotonic() - began:.1f}s" + (f": {issue_kinds(out)}" if r.code else ""))
    deps.linted = plain.linted   # a clean lint here: the build after the room prices this text without another
    return ("clean: " if r.code == 0 else "") + out


ISSUE = re.compile(r"^\s*line \d+: ([^:(]{1,40})", re.MULTILINE)
LINE_ISSUE = re.compile(r"^\s*line (\d+): |\(line (\d+)\)", re.MULTILINE)   # the menu check: segment "Lunge" (line 6): ...
SEGMENT_ISSUE = re.compile(r"^\s+#(\d+) ", re.MULTILINE)   # "  #4 Rest: 12s of silence ...", never a Fill: line
FILL_SHORT = re.compile(r"^Fill: #(\d+)[^\n]*?: about (\d+) more words", re.MULTILINE)
FILL_LONG = re.compile(r"^Fill: the script runs long: cut about (\d+) words", re.MULTILINE)
# a row of the build's table ("  3    60   120   130   58.2   95%  Squats"), a block draft's
# ("  3    45    92    72    81    12  30.2  39.2  Squats"), and either's header
REPORT_ROW = re.compile(r"^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:[\d.]+\s+\d+%|\d+\s+\d+\s+[\d.]+\s+[\d.]+)\s|^\s*#\s+secs\s")


def named_segments(check: str, text: str) -> list[int]:
    """The segments, by number, that a check's issues name: by the draft's line ("line 7: ...") or by the segment
    ("#3 Close: ..."). The Fill: lines are the clock's, answered by the top-up, not the review."""
    starts = [i for i, line in enumerate(text.split("\n"), 1) if SEGMENT.match(line)]
    found = {int(m.group(1)) for m in SEGMENT_ISSUE.finditer(check)}
    for m in LINE_ISSUE.finditer(check):
        n = sum(1 for at in starts if at <= int(m.group(1) or m.group(2)))
        if n:
            found.add(n)
    return sorted(n for n in found if 1 <= n <= len(starts))


def fill_asks(check: str) -> tuple[dict[int, int], int]:
    """What build --fill left for words: ({segment: the words it still needs}, the words to cut when it runs long)."""
    long = FILL_LONG.search(check)
    return {int(m.group(1)): int(m.group(2)) for m in FILL_SHORT.finditer(check)}, int(long.group(1)) if long else 0


def only_segments(text: str, numbers) -> str:
    """The draft's segments `numbers` alone, numbered as the lint numbers them."""
    _, segs = split(text)
    return "\n\n".join(f"#{n} " + segs[n - 1][0] + ("\n" + "\n".join(segs[n - 1][3]).strip("\n") if any(
        x.strip() for x in segs[n - 1][3]) else "") for n in numbers if 1 <= n <= len(segs))


def without_table(report: str) -> str:
    """A build's report without its table's quiet rows: the issues, the flagged rows and the summary only."""
    return "\n".join(line for line in report.split("\n")
                     if not REPORT_ROW.match(line) or "<--" in line).strip()


# the host's top-up is a narrow edit (words added to or cut from the segments named), not a script: at the host's
# MEDIUM, Gemini 3.8 Flash thought 16k tokens over 112 s to cut 160 words of a 15-minute stretch (2026-12-16)
TOP_UP_LEVEL = "LOW"


# what words can fix in a check that fails: the total off its plan, or a silence code's quiet couldn't hold
LENGTH_ISSUE = re.compile(r"<-- too (?:long|short):|\ds of silence ")


def wants_top_up(check: str, short: dict[int, int], long_words: int) -> bool:
    """Whether the host is asked again for length: only when the build's check fails on length, the script run long
    or the total or a silence a segment's words would fix. A clean script a few words short in a segment or two is
    close enough (the maintainer: small timing errors are fine), and a top-up asked of one cost a request
    (2026-12-16); a check failing on something else is the review's (a host asked for words when the check had
    refused a set's sides added 74 words and fixed nothing, 2026-12-17)."""
    if check.startswith("clean"):
        return False
    return bool(long_words) or bool(short and LENGTH_ISSUE.search(check))


def topup_prompt(short: dict[int, int], long_words: int, text: str) -> str:
    """The host's one top-up: the words the clock still needs, segment by segment, and the words to cut, both in
    one ask when the script runs long overall but some segments are still too short for their quiet (2026-12-16,
    a Sonnet top-up asked only for the short ones added to a script already 334 words long)."""
    cut = (f"The script as a whole runs about {long_words} words long. Cut about that many from the coaching of the "
           "longest segments (never a cue, a count, a side or a safety point, and never a story's facts)")
    if short:
        asks = "\n".join(f"- #{n}: about {w} more words" for n, w in sorted(short.items()))
        return ("The build's clock, after your script: these segments are too short for their seconds, and quiet "
                f"can't hold them without a silence the listener would take for a dropped earbud:\n\n{asks}\n\n"
                f"As they stand now:\n\n{only_segments(text, sorted(short))}\n\nWrite each of them again, whole, "
                "with those words added: coaching from the trainer's notes (the movement, the breath, what's next), "
                "never a new story and never a story's facts changed. Keep every marker where it is, and add no hold."
                + (f" {cut}, beyond the segments above." if long_words else "")
                + " Return only the segments you change, each whole.")
    return (f"The build's clock, after your script: {cut[0].lower()}{cut[1:]}, and return only the segments you "
            "change, each whole, every marker kept.")


LONE_TIME = re.compile(r"(?m)(?:^|(?<=\]))(\s*Halfway)\.(?=[ \t]*(?:\[|$))")


def lone_words(text: str) -> str:
    """A time check said alone between markers is a one-word clip a voice can't say: "Halfway." becomes "Halfway
    there." (lean only, 2026-12-16: a host put "Halfway. [hold 2s]" between a story's halves twelve times)."""
    return LONE_TIME.sub(r"\1 there.", text)


# the segment-level issues a lint names, by a phrase each one's wording holds (tts_build, menu), for the log:
# a failed host draft logged as "no line issue" hid which check the review was paying 12 s to fix (2026-11-30)
LINT_KINDS = [(re.compile(p, re.IGNORECASE), kind) for p, kind in (
    (r"s of silence (?:after|at the segment)", "silence"),
    (r"as the render lays it out; a listener with no screen takes", "time check"),
    (r"\bthe sides run\b", "uneven sides"),
    (r"paragraph \".*?\" speaks for", "long paragraph"),
    (r"is one word between markers", "one-word clip"),
    (r"counts down in words", "countdown in words"),
    (r"reps of .{1,60}? take about \d+ s", "reps timing"),
    (r"the segments add up to", "seconds off the request"),
    (r"ties today's care to the|the opening never names the (?:left|right)", "side named"),
    (r"the opening never says the session was made by AI", "AI line"),
)]


def issue_kinds(lint: str) -> str:
    """What a failed lint found, by kind only ("digits x2, an ellipsis"), for the worker's log: never the script's
    words, which may be the listener's. Which kinds the host's draft misses most is what its guide should say."""
    kinds: dict[str, int] = {}
    for m in ISSUE.finditer(lint):
        kind = m.group(1).strip()
        kinds[kind] = kinds.get(kind, 0) + 1
    for words, kind in (("<-- too long", "total too long"), ("<-- too short", "total too short"),
                        ("menu issue", "off the menu")):
        if words in lint:
            kinds[kind] = 1
    stops = "\n".join(line for line in lint.split("\n") if not line.lstrip().startswith("warning:"))
    for rx, kind in LINT_KINDS:   # the segment-level issues ("#4 Rest: 12s of silence ..."), by kind; a warning is none
        n = len(rx.findall(stops))
        if n:
            kinds[kind] = kinds.get(kind, 0) + n
    return ", ".join(f"{k} x{n}" if n > 1 else k for k, n in kinds.items()) or "no line issue (see the check)"


STORY = re.compile(r"[ \t]*\[story\](.*?)\[/story\][ \t]*\n?", re.IGNORECASE | re.DOTALL)


def without_unasked(edits: list[Edited], placed: dict) -> tuple[list[Edited], list[int]]:
    """The host's segments with any story told where none was placed taken out (a story from nowhere: no notes, so
    nothing it says was checked), and those segments' numbers, for the review to fill."""
    out, unasked = [], []
    for e in edits:
        if e.number not in placed and any(m.strip() for m in STORY.findall(e.text)):
            unasked.append(e.number)
            e = e.model_copy(update={"text": re.sub(r"\n{3,}", "\n\n", STORY.sub("", e.text)).strip()})
        out.append(e)
    return out, unasked


def apply_edits(draft: str, edits: list[Edited]) -> str:
    """The draft with the host's or the review's segments in place of its own, each under its own @@ line (the clock is the
    skeleton's: an edit can't change it)."""
    head, segs = split(draft)
    bodies = {e.number: SAY_LABEL.sub("", e.text).strip("\n") for e in edits if 1 <= e.number <= len(segs)}
    out = list(head)
    for n, (at, _, _, body) in enumerate(segs, 1):
        text = bodies.get(n)
        if text is not None:   # an edit that wrote its own @@ line keeps the draft's
            text = "\n".join(ln for ln in text.split("\n") if not SEGMENT.match(ln.lstrip("#0123456789 ")))
        out += [at] + (text.split("\n") + [""] if text is not None else body)
    return "\n".join(out).rstrip("\n") + "\n"
