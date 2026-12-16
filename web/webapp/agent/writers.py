"""The writers' room for one script, the site's way since 0.51.0 (HARMONICFITNESS_WRITERS=one has the agent write it),
divided as a show's team divides it since 0.55.0. The agent plans the session (the skeleton: every segment's seconds,
counts, holds and reps, and an empty [story] [/story] in each steady timed set that carries a piece). Then, side by
side, a researcher finds what the steady work and the rests carry, from the listener's topics, the day's sheets and
its own searches (started as the brief is saved), and returns notes, not the telling; and a trainer turns the brief
and the movements' notes into each segment's notes for the host, the safety points among them. The host, the coach's
voice, writes every word from both, so the script is one person talking; the trainer's review then checks it with
the build's check, safety first and the host's voice left alone. Each reads only its own material; code holds what
must hold (the clock, the silences, what was told, where each story goes)."""
import asyncio
import datetime
import functools
import json
import math
import os
import re
import time
from dataclasses import replace
from types import SimpleNamespace

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError
from pydantic_ai.messages import NativeToolCallPart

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
ROW = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(.+?)\s*$", re.MULTILINE)
SEGMENT = re.compile(r"^@@\s*(\d+)\s*\|\s*(.*?)\s*$")
TIMED = re.compile(r"\[(?:hold|pause) (\d+(?:\.\d+)?)s\]")
TOLD = re.compile(r"^- (?:\d{4}-\d{2}-\d{2} )?[^/\n]+/ [a-z_]+: (.+)$", re.MULTILINE)
# a stock piece in the content plan, as tools.run hands it on: its path is me/... by then (0.76.0; the absolute path
# the engine prints is rewritten before the room sees it)
STOCK = re.compile(r"\((me/[^,()]+\.md), slug ([\w-]+)[,)]")   # its path and its slug
# The site's own stock: the lasting pieces a session's researcher wrote and the session had no place for (about
# four in ten of what it writes, 2026-12-16) are kept as the engine's stock sheets (workouts/research/reserve/,
# tools/content.py), and the next session's room tells them first, itself: they take places before anything written
# that day, the researcher is asked only for the places left and never sees the sheets, and once the stock fills a
# third of the session it searches less. Until then the site stocked nothing (the plan's Restock is for a
# computer's research agents). News is never kept, nor a piece tied to that day's movements or one part of an item
# told in parts, and a kept piece is checked against what's been told when it's used, as a new one is.
# Off until the bench's gate passes it (web/bench/README.md), and off means nothing here reaches a script: the
# researcher's request, what it returns (Told), the commands the room runs and the told log are as they were.
# The first version (2026-12-16) handed the researcher the sheets and asked it to tell from them first and to write
# four pieces more for later: it told one stock piece of six, then none, and saved only what its lower search budget
# did. KEEP_STOCK keeps the leftovers, places the stock first, asks for fewer new pieces, lowers the search budget,
# logs a stock piece told by its slug (which is what takes it out of the stock) and takes out one told since.
# This version was run the same day over six second sessions (web/bench/README.md): it placed 2 to 5 kept pieces
# a session and told them, and research cost what it did without it. A session keeps 0 to 6 lasting pieces of
# the 12 to 46 it researches, the next tells them, so the stock never reaches the third that drops a search; a
# piece costs a twentieth of a cent to write, and the searches and what they return are the cost.
KEEP_STOCK = False
RESERVE = "workouts/research/reserve"
STOCK_MOST = 24       # unused pieces kept at most
STOCK_SEARCHES = 2    # the searches a request may make once the stock fills a third of its pieces
STOCK_TIED = frozenset({"inside_the_move", "how_they_trained"})   # about that day's movements: never kept
STOCK_DAYS = 7        # a piece good for fewer days than this isn't kept: it would be stale before it's told
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")   # a stock sheet's name, as tools/content.py's SLUG_RE reads it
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
# prompts (2026-11-22, web/bench/host.py) it thought nothing and a blind read found it level, but its drafts landed
# 9% off plan on average against MEDIUM's 6%. MEDIUM's 4,000-token budget isn't held: 2 of 15 paid runs thought
# 18,500 and 27,000 tokens (9 and 12.5 cents for the host, against its usual 2 to 4).
LEVEL = {"research": "LOW", "trainer": "MEDIUM", "host": "MEDIUM", "review": "LOW"}
# A writer's own model, by its OpenRouter id, where it isn't the turn's: {"research": "anthropic/claude-haiku-5.5"}.
# Empty until the bench's blind judging finds a cheaper model level for a writer (web/bench/README.md): Gemini 3.8
# Flash cost about eight times Claude Haiku 5.5's and GPT-6 Luna's token rates on 2026-12-16, and a search 0.7 cents
# against their 1. A top-up goes on from the researcher's conversation, so it is always the researcher's model.
MODELS: dict[str, str] = {}
REVIEWS = 3   # the review's rounds at most: the first reads the whole script, each after it fixes what the check names
# The host can't hear the clock, so nearly every draft it writes says "halfway" or "ten seconds left" where the
# build's check finds it untrue, and the review was paid to take them out (293 in 28 scripts, 283 of them deleted,
# 2026-12-16). With RETIME the room's check places them by code first (build --retime, tools/retime.py): made true
# with a fixed hold where the segment has the room, taken out where not, no other word changed. The check then reads
# the draft as rewritten, and so does the review, when one is still needed: a quarter less review a script, about
# one script in five with none, and judged level with the reviewed scripts (web/bench/README.md, 2026-12-16).
RETIME = True


def web_copy(text: str) -> str:
    """A skill or knowledge file as the web gives it: without its computer-only passages."""
    return NOT_WEB.sub("", text)


class Note(BaseModel):
    number: int = Field(description="the segment's number in the plan")
    notes: str = Field(description="the trainer's notes for the host, short plain lines, never the lines themselves "
                                   "and never a label in front of one: the host says the safety points in its own words")


class Notes(BaseModel):
    segments: list[Note]


class Told(BaseModel):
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


class Stories(BaseModel):
    stories: list[Told]


class Kept(Told):
    """A piece as the researcher returns it while the site keeps a stock (KEEP_STOCK)."""
    stock: str = Field(default="", description="the slug of the stock piece this is told from, as the plan's Stock "
                                               "lists it; empty for a piece found today")
    good_until: str = Field(default="", description="how long it stays worth telling: evergreen (a profile, an "
                                                    "explainer, history, a quiz: as true in a year), or the date "
                                                    "(YYYY-MM-DD) it goes stale after; empty for news, a result or "
                                                    "anything told as new")


class KeptStories(BaseModel):
    stories: list[Kept]


class Edited(BaseModel):
    number: int = Field(description="the segment's number")
    text: str = Field(description="the whole segment as it should read, its markers and [story] tags in place, "
                                  "without its @@ line")


class Edits(BaseModel):
    segments: list[Edited]


RESEARCHER = Agent(output_type=Stories, retries=2)
STOCKING = Agent(output_type=KeptStories, retries=2)   # the researcher while the site keeps a stock (KEEP_STOCK)
TRAINER = Agent(output_type=Notes, retries=2)
HOST = Agent(output_type=Edits, retries=2)
REVIEW = Agent(output_type=Edits, retries=2)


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
    out["top-up"] = out["research"]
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
        if n not in marked and (n in (1, len(segs)) or not STORY_REST.search(label) or NOT_STORY.search(label)):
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


MENU_ENTRY = re.compile(r"^- \*\*(.+?)\*\* \(`([^`]+)`\)")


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


def _section(sheet: str, start: str) -> str:
    m = re.search(rf"^## {re.escape(start)}.*?(?=^## |\Z)", sheet, re.MULTILINE | re.DOTALL)
    return m.group(0).strip() if m else ""


def told_titles(plan: str) -> list[str]:
    """The titles the content plan lists as told (news in the last thirty days, the rest in the last six months).
    Its stock is written in the same shape and is no told title: read as one, a kept piece would stand on the
    never-again list it is meant to be told from."""
    plan = re.sub(r"\n## Stock\b.*?(?=\n## |\Z)", "", "\n" + plan, flags=re.DOTALL)
    return list(dict.fromkeys(m.group(1).strip() for m in TOLD.finditer(plan)))


def checked_told(plain, minutes: int) -> list[dict]:
    """What a story is checked against in code (retold): every item told in the last year, each {title, keys}
    (content plan's told_checked), far more than the plan lists for the researcher to read; none when that can't
    be read."""
    r = tools.run(plain, ["content", "plan", "--minutes", str(minutes), "--json"])
    try:
        got = json.loads(r.output)["told_checked"] if r.code == 0 else None
    except (ValueError, KeyError, TypeError):
        got = None
    if not isinstance(got, list):   # the stories are then checked against the plan's told list alone
        logline(plain, f"told check: content plan --json gave no told list (exit {r.code}); checking against the "
                       "plan's list only")
        return []
    return [{"title": t["title"], "keys": [k for k in t.get("keys") or [] if isinstance(k, str)]}
            for t in got if isinstance(t, dict) and isinstance(t.get("title"), str)]


STOP = set("the a an and of to in on for with at from by is was are be its it this that their his her new how what "
           "after into over just more than about".split())
# and, for a story's key words, the talk around the facts, which every story shares
FILLER = STOP | set("here quick back speaking while there they them then when which where would could should still also "
                    "like your you've you're only even very much some other first last next these those week today "
                    "yesterday tonight tomorrow night morning year years under each every around ever been being have "
                    "having were will really right story stories".split())
MAX_KEYS = 80   # content log's cap on an item's key words
SAME = 0.25     # how alike two stories' weighted key words must be (the weight of the words they share over the
                # geometric mean of each one's total weight) to count as the same story: on
                # the 2026-11-22 sessions it caught 13 of 16 retellings, and of the 20 new stories only a rye debate
                # after a rye review
SHARED = 3      # and the fewest key words they must share


# A story's notes open on why it's theirs, which names the listener's interests ("follows the Devils and USA
# Hockey"): every story on a topic says them, so they're no part of what the story is.
WHY_THEIRS = re.compile(r"^[ \t]*(?:[-*\u2022][ \t]*)?why it[\u2019']?s (?:theirs|for them)\b.*$", re.IGNORECASE | re.MULTILINE)


def _facts(text: str) -> str:
    """A story's notes without their why-it's-theirs lines: what the repeat check and its key words read. Notes
    written as one paragraph that opens on why it's theirs are read whole, so their facts are never left out."""
    rest = WHY_THEIRS.sub("", text)
    return rest if _words(rest) else text


def _words(text: str) -> set[str]:
    """A text's content words as story_keys reads them (a plural taken back to its singular, "Plante's" to
    "plante"), uncapped: what a told title is looked for in."""
    out = set()
    for w in re.findall(r"[a-z0-9][a-z0-9']*", text.lower()):
        w = w[:-2] if w.endswith("'s") else w.strip("'")
        if len(w) <= 3 or w in STOP:
            continue
        out.add(w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def story_keys(title: str, text: str) -> list[str]:
    """A story's key words, in the order said: the names, numbers and content words that stay when it's
    reworded (a plural taken back to its singular), for content log and the repeat check; the notes' why-it's-theirs
    lines left out (_facts)."""
    out = []
    for w in re.findall(r"[a-z0-9][a-z0-9']*", f"{title} {_facts(text)}".lower()):
        w = w[:-2] if w.endswith("'s") else w.strip("'")
        if w in FILLER or (len(w) <= 3 and not (w.isdigit() and len(w) >= 2)):
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return list(dict.fromkeys(out))[:MAX_KEYS]


class ToldIndex:
    """What's been told, for retold: each item's title, and its key words weighted by how rare they are among
    the items told (a word every Sixers story says counts for little)."""

    def __init__(self, told: list):
        self.items = [(t["title"], set(t.get("keys") or ())) if isinstance(t, dict) else (t, set()) for t in told]
        keyed = [k for _, k in self.items if k]
        df: dict[str, int] = {}
        for k in keyed:
            for w in k:
                df[w] = df.get(w, 0) + 1
        self.df, self.n = df, len(keyed)

    def weight(self, w: str) -> float:
        return math.log((self.n + 1) / (self.df.get(w, 0) + 1)) + 0.1

    def same(self, mine: set, theirs: set) -> bool:
        shared = mine & theirs
        if len(shared) < SHARED:
            return False
        both = math.sqrt(sum(map(self.weight, mine)) * sum(map(self.weight, theirs)))
        return bool(both) and sum(map(self.weight, shared)) / both >= SAME


def retold(story, told) -> str | None:
    """The told title a story repeats, or None: most of a told title's words anywhere in the story's title and notes
    past their why-it's-theirs lines (only its opening was read until 0.98.0, and the Plante mask story, told twice
    before under "Jacques Plante introduces the goalie face mask", came back a third time as Plante refusing to go
    back on the ice), or, for an item logged with its key words, enough of them that it's the same story reworded.
    The why-it's-theirs lines name the listener's interests, so a told title made of them would match every new
    story on that topic."""
    index = told if isinstance(told, ToldIndex) else ToldIndex(told)
    said = _words(story.title + " " + _facts(story.text))   # the listener's interests named are no match
    mine = set(story_keys(story.title, story.text))
    for title, keys in index.items:
        key = _words(title)
        if key and len(key & said) >= max(2, 0.6 * len(key)):
            return title
        if keys and index.same(mine, keys):
            return title
    return None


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


def place(told: list, rests: dict, marked: set) -> dict:
    """The stories by slot, in the order told: each slot takes the first story left that suits it (steady work or a
    rest), else the next one, so a quiz isn't told mid-set while a story waits for a rest."""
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
                                or (1 < n < len(segs) and STORY_REST.search(label))):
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
    for path, _slug in STOCK.findall(plan):
        real, _ = tools._mine(deps, path)
        if real is None:
            continue
        try:
            out.append(f"### {os.path.basename(path)}\n{_read(real).strip()}")
        except OSError:
            pass
    return "\n\n".join(out)


def researcher() -> Agent:
    """Who researches: the one that also says where each piece came from and how long it lasts, while a stock is kept."""
    return STOCKING if KEEP_STOCK else RESEARCHER


def retire_retold(deps, plan: str, titles) -> tuple[str, int]:
    """The content plan without the stock pieces that retell something heard since they were kept, and how many:
    each is taken out of the stock, its sheet removed. A piece the room would never tell is never logged, so it
    would be listed, counted against the stock's room and handed to the researcher every session."""
    lines, gone = [], 0
    for line in plan.split("\n"):
        m = STOCK.search(line)
        real = tools._mine(deps, m.group(1))[0] if m else None
        if real:
            try:
                text = _read(real)
            except OSError:
                text = ""
            title = next((ln[2:].strip() for ln in text.split("\n") if ln.startswith("# ")), "")
            notes = text.split("\n\n", 1)[1] if "\n\n" in text else ""
            if title and retold(SimpleNamespace(title=title, text=notes), titles):
                try:
                    os.remove(real)
                    gone += 1
                    continue
                except OSError:
                    pass
        lines.append(line)
    return "\n".join(lines), gone


def plan_facts(plain, minutes: int) -> dict | None:
    """The content plan as data (content plan --json): its formats and the stock among them; None when it can't be
    read, and then nothing is kept and no stock piece is counted as told."""
    r = tools.run(plain, ["content", "plan", "--minutes", str(minutes), "--json"])
    try:
        got = json.loads(r.output) if r.code == 0 else None
    except ValueError:
        got = None
    return got if isinstance(got, dict) else None


def _reserve(facts: dict | None) -> list[dict]:
    """The stock's unused pieces, of the plan's facts: each with a slug and a title."""
    rows = (facts or {}).get("reserve")
    return [p for p in rows if isinstance(p, dict) and isinstance(p.get("slug"), str)
            and isinstance(p.get("title"), str)] if isinstance(rows, list) else []


def stock_slug(story, facts: dict | None) -> str:
    """The stock piece a story was told from, for the log: the slug it carries when the stock holds it, else the
    stock piece of the same title, else none. The log's slug is what takes a piece out of the stock
    (content.reserve), so one told without it would be offered again every session and never told."""
    have = _reserve(facts)
    named = getattr(story, "stock", "").strip()
    if named and any(p["slug"] == named for p in have):
        return named
    title = _plain(story.title)
    return next((p["slug"] for p in have if title and _plain(p["title"]) == title), "")


def stock_stories(deps, plan: str, most: int) -> list:
    """The stock's pieces the plan lists, as stories, oldest first and at most `most`: each from its sheet, read by
    code, so a piece already paid for is told whether or not a model picks it (a path that leaves the folder, or a
    sheet with no title or notes, is skipped)."""
    out, seen = [], set()
    for path, slug in STOCK.findall(plan):
        if len(out) >= most:
            break
        real = tools._mine(deps, path)[0] if slug not in seen else None
        seen.add(slug)
        try:
            text = _read(real) if real else ""
        except OSError:
            text = ""
        head, _, notes = text.partition("\n\n")
        title = next((ln[2:].strip() for ln in head.split("\n") if ln.startswith("# ")), "")
        field = {m.group(1).lower(): m.group(2).strip()
                 for m in re.finditer(r"^- (Topic|Format|Source|Lands|Good until):[ \t]*(.*)$", head, re.MULTILINE)}
        if title and notes.strip() and field.get("format"):
            out.append(Kept(number=len(out) + 1, topic=field.get("topic") or "-", format=field["format"], title=title,
                            source=field.get("source", ""), text=notes.strip(),
                            lands="steady" if field.get("lands", "").lower() == "steady" else "rest",
                            stock=slug, good_until=field.get("good until", "")))
    return out


def with_stock(stock: list, new: list) -> list:
    """The session's stories with the stock's first, numbered in that order: a story takes a place in the order
    told (place)."""
    return [s.model_copy(update={"number": i}) for i, s in enumerate([*stock, *new], 1)] if stock else new


def lasting(good_until: str, today: str) -> str | None:
    """A piece's Good until as a stock sheet writes it ("evergreen", or a date at least STOCK_DAYS off), or None
    for one that isn't kept: news (nothing given), a date that can't be read, or one too near."""
    said = (good_until or "").strip().casefold().rstrip(".")
    if said == "evergreen":
        return "evergreen"
    try:
        until = datetime.date.fromisoformat(said)
        near = datetime.date.fromisoformat(today) + datetime.timedelta(days=STOCK_DAYS)
    except ValueError:
        return None
    return until.isoformat() if until >= near else None


def sheet(story, until: str, today: str) -> str:
    """A story as a stock sheet (the engine's format, .claude/skills/workout/research.md): its header lines, then
    its notes as the researcher wrote them."""
    def one(text: str) -> str:
        return " ".join(str(text).split())
    return (f"# {one(story.title)}\n- Topic: {one(story.topic)}\n- Format: {one(story.format)}\n"
            f"- Source: {one(story.source)}\n- Lands: {'steady' if story.lands.strip().lower() == 'steady' else 'rest'}\n"
            f"- Added: {today}\n- Good until: {until}\n\n{story.text.strip()}\n")


def bank(deps, told: list, placed: dict, facts: dict | None) -> int:
    """Keeps the lasting pieces today's session had no place for as stock sheets, for the next sessions; how many.
    Never a piece told today or one that retells one (a quiz's answer, written as a piece of its own, was kept on the
    day its question was asked, 2026-12-16), one that came from the stock, one in a news format or with no lasting
    Good until, one about that day's movements, one part of an item told in parts (a format told across the session
    is kept only when no other piece that day shares its format and source), one the stock already holds under that
    title or by its words, or more than the stock has room for."""
    formats = {f.get("id"): f for f in (facts or {}).get("formats") or [] if isinstance(f, dict)}
    sets: dict = {}
    for s in told:
        sets[(s.format, s.source.strip())] = sets.get((s.format, s.source.strip()), 0) + 1
    have = _reserve(facts)
    room = STOCK_MOST - len(have)
    if not formats or room <= 0:
        return 0
    held = ToldIndex([{"title": p["title"]} for p in have] + [{"title": s.title} for s in placed.values()])
    told_today = {s.number for s in placed.values()}
    kept = 0
    for s in told:
        until = lasting(getattr(s, "good_until", ""), deps.today)
        slug = re.sub(r"[^a-z0-9]+", "-", s.title.lower()).strip("-")[:60].strip("-")
        kind = formats.get(s.format) or {}
        if (room <= 0 or s.number in told_today or getattr(s, "stock", "").strip() or until is None or not SLUG.match(slug)
                or kind.get("research") not in ("evergreen", "either") or s.format in STOCK_TIED
                or (kind.get("across") and sets[(s.format, s.source.strip())] > 1) or retold(s, held)):
            continue
        path = f"me/{RESERVE}/{slug}.md"
        full, _ = tools._mine(deps, path)
        if full is None or os.path.exists(full):
            continue
        if tools.write_file(deps, path, sheet(s, until, deps.today)).code == 0:
            held = ToldIndex([*({"title": t} for t, _ in held.items), {"title": s.title}])
            kept, room = kept + 1, room - 1
    return kept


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
# the effort (Claude Haiku 5.5 thought 11,500 tokens on a budget of 4,000, 2026-12-16). Empty on the site.
EFFORT: dict[str, str] = {}
# The host that serves a model through OpenRouter, by a part of its id: {"qwen": "Alibaba"}, or several by commas.
# An open-weight model is served by many hosts at different prices and precisions, and the cheapest one answering
# changes from request to request (Qwen 3.8 Flash's first probe went to a host that refused it as rate-limited,
# 2026-12-16), so a writer moved to one names its host and takes no other. Empty on the site.
ROUTE: dict[str, str] = {}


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


def _thinking(model, level: str) -> dict | None:
    settings = thinking_settings(model, level)
    base = base_model(model)
    name = str(getattr(base, "model_name", ""))
    hosts = next((h for part, h in ROUTE.items() if part in name), None) if type(base).__name__ == "OpenRouterModel" else None
    if not hosts:
        return settings
    only = [h.strip() for h in hosts.split(",") if h.strip()]
    return {**(settings or {}), "openrouter_provider": {"only": only, "allow_fallbacks": False}}


async def _ask(deps, who: str, agent: Agent, model, prompt: str, usage, level: str, capabilities=(), history=None):
    """One writer's call, on its own model where it has one (writer_model); cut off by Gemini's own deadline (504,
    thinking too long), it's asked again a level lower, as it is when it runs past its PATIENCE. Only a Gemini model
    is asked again (0.76.0): the patience is Gemini's, measured, and any other model's second ask would be a request
    paid for twice on a guess, so it gets one ask with no patience, within the client's own timeout and the turn's
    clock."""
    model = writer_model(deps, who, model)
    lower = LEVELS[LEVELS.index(level) + 1:] if level in LEVELS and is_gemini(model) else ()
    began = time.monotonic()
    try:
        result = await asyncio.wait_for(
            agent.run(prompt, model=model, instructions=guides(deps.engine_root)[who],
                      model_settings=_thinking(model, level), usage=usage, capabilities=list(capabilities),
                      message_history=history),
            timeout=PATIENCE.get(who) if lower else None)
    except (ModelHTTPError, asyncio.TimeoutError) as e:
        if isinstance(e, ModelHTTPError) and e.status_code != 504 or not lower:
            logline(deps, f"{who} {level} failed {time.monotonic() - began:.1f}s ({type(e).__name__})")
            raise
        logline(deps, f"{who} {level} gave up {time.monotonic() - began:.1f}s "
                   f"({'504' if isinstance(e, ModelHTTPError) else 'past its patience'}), asked again at {lower[0]}")
        return await _ask(deps, who, agent, model, prompt, usage, lower[0], capabilities, history)
    found = sum(isinstance(p, NativeToolCallPart) for m in result.new_messages() for p in m.parts)
    deps.room_searches += found
    got_in, got_out = _tokens(result)
    logline(deps, f"{who} {level} {time.monotonic() - began:.1f}s, {got_in} tokens in, {got_out} out"
               + (f", {found} web searches" if found else ""))
    return result


async def stories(deps, model, usage, draft: str, minutes: int, search=()) -> list[Told]:
    """The session's stories, in the order told. Started as the brief is saved, it needs nothing from the skeleton,
    so it runs while the agent plans; an item told before is written again, once."""
    full, _ = tools._mine(deps, draft)
    brief = _read(full[:-len(".draft.txt")] + ".brief.md") if full else ""
    plain = replace(deps, say=None)
    plan, feeds, checked = await asyncio.gather(
        asyncio.to_thread(tools.run, plain, ["content", "plan", "--minutes", str(minutes)]),
        asyncio.to_thread(tools.run, plain, ["feeds"]),
        asyncio.to_thread(checked_told, plain, minutes))
    research = _home_text(deps, f"workouts/research/daily/{deps.today}.md")
    titles = ToldIndex([*told_titles(plan.output), *checked])   # what the plan lists, and the last year's
    never = "\n".join(f"- {t}" for t in dict.fromkeys(t for t, _ in titles.items))
    count = pieces_for(minutes)
    listed = plan.output
    if KEEP_STOCK:
        listed, retired = retire_retold(plain, listed, titles)
        if retired:
            logline(deps, f"stock: {retired} told since, taken out")
    # the stock's pieces take places first, by code, and the researcher writes for the rest: at most half a session
    # comes from the stock, so every session still brings something found that day
    from_stock = [s for s in stock_stories(plain, listed, count // 2) if not retold(s, titles)] if KEEP_STOCK else []
    stocked = len(from_stock)
    want = count - stocked
    if from_stock:
        logline(deps, f"stock: {stocked} pieces placed from it, {want} asked for")
    searches = STOCK_SEARCHES if stocked and stocked * 3 >= count else SEARCHES
    deps.research_searches = searches   # a top-up searches again only where the first request had its full budget
    plan_text = re.sub(r"\n## Restock.*", "", listed, flags=re.DOTALL).strip()
    if KEEP_STOCK:   # the researcher never reads the stock: its sheets cost tokens in every request, and it told none
        plan_text = re.sub(r"\n## Stock\b.*?(?=\n## |\Z)", "", "\n" + plan_text, flags=re.DOTALL).strip()
    in_hand = "\n".join(f"- {s.title}" for s in from_stock)
    prompt = (f"Now: {deps.now}.\n\n{brief.split(chr(10) + '## ', 1)[0].strip()}\n\n{_section(brief, 'The listener')}\n\n"
              f"# Their profile\n\n{_home_text(deps, 'profile.md').strip()}\n\n# What they like\n\n"
              f"{_home_text(deps, 'content.md').strip()}\n\n# The content plan\n\n{plan_text}\n\n"
              + (f"# The stock\n\n{_stock(deps, listed)}\n\n" if STOCK.search(listed) and not KEEP_STOCK else "")
              + (f"# Already in hand\n\nPieces kept from earlier sessions that fill {stocked} of today's places. "
                 f"Write nothing about the same person, event or record as any of these:\n\n{in_hand}\n\n"
                 if from_stock else "")
              + (f"# Today's research sheet\n\n{research.strip()}\n\n" if research else "")
              + f"# Today's feeds sheet\n\n{(feeds.output if feeds.code == 0 else '').strip() or 'none today'}\n\n"
              + (f"# Told before: never again\n\nEvery item they've heard in the last year. None of these comes back, "
                 f"from any angle (the same person, event or record told another way is the same story):\n\n{never}\n\n"
                 if never else "")
              + f"# What to write\n\nThe session runs {minutes} minutes, with about {want} places for a piece: some during "
              f"steady timed work, while they move, and some in the rests. {want} pieces, each with notes enough for "
              f"about {STORY_WORDS} words once told (anywhere from {STORY_WORDS // 2} to {STORY_WORDS * 4 // 3}), each "
              "marked steady or rest by where it suits (the plan's formats say where each kind lands). The last two are spares, told only if "
              "there's room: nothing else depends on them."
              + (" Every piece says how long it stays worth telling: evergreen for one as true in a year, a date "
                 "for one that goes stale, and nothing for news, a result or anything told as new."
                 if KEEP_STOCK else "")
              + f" Search the web at most {searches} times in all.")
    told = await _ask(deps, "research", researcher(), model, prompt, usage, LEVEL["research"], capabilities=search)
    deps.research_history = told.all_messages()   # what a top-up goes on from, once the skeleton's places are known
    found = {s.number: s for s in told.output.stories}
    # a new story is checked against the stock's pieces placed today too: asked to write around them, the
    # researcher still wrote one of them again from another source (2026-12-16, one of six sessions)
    held = ToldIndex([s.title for s in from_stock])
    repeats = {n: t for n, s in found.items() if (t := retold(s, titles) or retold(s, held))}
    # the skeleton's places, when the writers know them by now (the skeleton is usually done before the research):
    # enough new stories for those need no second request (2026-11-30: 14 new for 10 places waited 16 s on one)
    places = getattr(deps, "places", None) if isinstance(getattr(deps, "places", None), int) else None
    places = None if places is None else max(0, places - stocked)   # the places the stock leaves
    kept = without_retold(found, repeats, want if places is None else places + 2)
    if kept is not None:
        logline(deps, f"research: {len(repeats)} told before, dropped for spares")
        return with_stock(from_stock, kept)
    if repeats:
        short = len(repeats) if places is None else max(1, places - (len(found) - len(repeats)))
        ask = dict(list(repeats.items())[:short])
        logline(deps, f"research: {len(repeats)} told before, {len(ask)} asked again")
        again = await _ask(deps, "research", researcher(), model, (
            "Write these again, whole, each about another item, none of them on the told-before list, and return "
            "only these: " + "; ".join(f"story {n} retells \"{t}\", told before" for n, t in ask.items()) + "."),
            usage, LEVEL["research"], capabilities=search, history=told.all_messages())
        # the second pass is checked as the first was: a retelling there is dropped, never told
        fresh = {s.number: s for s in again.output.stories
                 if s.number in ask and not retold(s, titles) and not retold(s, held)}
        for n in repeats:
            found.pop(n)
        found.update(fresh)
        if len(fresh) < len(ask):
            logline(deps, f"research: {len(ask) - len(fresh)} retold again, dropped")
        deps.research_history = again.all_messages()
    return with_stock(from_stock, [found[n] for n in sorted(found)])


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
        more = await _ask(deps, "top-up", researcher(), model, (
            f"The session has {places} places for a piece, {short} more than these. Write {short} more the same "
            f"way, numbered from {first}, each a different item from those above and nothing the plan lists as "
            f"told; return only the new ones. Write them from what you already found where it holds more than "
            "you used, and " + (f"search at most {TOP_UP_SEARCHES} more time{'s' if TOP_UP_SEARCHES != 1 else ''}."
                                if getattr(deps, "research_searches", SEARCHES) >= SEARCHES else
                                "don't search again: the stock and what you found are enough.")),
            usage, LEVEL["research"], history=history,
            # told "at most 1", a top-up searched 2 and 4 times (2026-11-22): where the answer is none, it has no search
            capabilities=search if getattr(deps, "research_searches", SEARCHES) >= SEARCHES else ())
    except Exception:  # noqa: BLE001 - the places it would have filled get coaching only
        logline(deps, "top-up failed: those places get coaching only")
        return got
    new = [s for s in more.output.stories if not retold(s, titles)][:short]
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
    async def no_facts():
        return None
    about, feeds, facts = await asyncio.gather(
        asyncio.to_thread(tools.run, plain, ["movements", "--about", ",".join(ids)]),
        asyncio.to_thread(tools.run, plain, ["feeds"]),
        asyncio.to_thread(plan_facts, plain, max(1, round(sum(s for _, _, s, _ in segs) / 60))) if KEEP_STOCK
        else no_facts())
    logline(deps, f"notes and feeds {time.monotonic() - began:.1f}s")
    weather = _section(feeds.output if feeds.code == 0 else "", "Weather") or "not known"
    trainer_prompt = (
        f"Now: {deps.now}.\n\n# The brief\n\n{coach_brief(brief, ids)}\n\n# The coaching notes\n\n"
        f"{about.output.strip()}\n\n# The plan\n\n{head[0] if head else ''}\n"
        f"{_plan_table(segs, budget, rests, frozenset(marked), host)}")

    async def the_stories() -> list[Told]:   # started as the brief was saved, or written now; topped up to the places
        job = deps.content_job if deps.content_job is not None and deps.content_for == path else None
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
            try:
                got = await stories(deps, model, usage, path, max(1, round(sum(s for _, _, s, _ in segs) / 60)), search)
            except Exception as e:  # noqa: BLE001 - narrowed below: only a transient failure is carried past
                if not transient(e):   # a refused key, a quota, a usage limit, a bug: as before, the turn's
                    raise
                # a 504 both times, 2026-11-09: coaching only
                logline(deps, "research failed twice: every place gets coaching only" if job is not None else
                        "research failed: every place gets coaching only")
                return []
        if len(got) < len(rests):
            known = await asyncio.to_thread(checked_told, plain, max(1, round(sum(s for _, _, s, _ in segs) / 60)))
            got = await top_up(deps, model, usage, got, len(rests), ToldIndex(known), search)
        return got

    # the researcher's notes and the trainer's side by side, each from its own material
    told, noted = await asyncio.gather(the_stories(),
                                       _ask(deps, "trainer", TRAINER, model, trainer_prompt, usage, LEVEL["trainer"]))
    placed = place(told, rests, marked)   # in order, each to a slot it suits: the spares, last, go when there are fewer
    kept = await asyncio.to_thread(bank, plain, told, placed, facts) if KEEP_STOCK else 0
    if kept:
        logline(deps, f"stock: {kept} kept for later sessions")
    notes = {x.number: x.notes for x in noted.output.segments}

    # the host: every word, from both, as one person talking
    limits = _section(brief, "Today's limits")
    never = never_said(deps)
    host_prompt = (
        f"Now: {deps.now}.\n\n{_section(brief, 'The listener')}\n\n{never}{limits}\n\n# The weather\n\n{weather}\n\n"
        f"# The plan\n\nThis coach says about {rate:.1f} words a second, so each segment's words fill its seconds: a "
        f"hold or pause you add takes {rate:.1f} words a second from them.\n\n"
        f"{host_plan(segs, budget, notes, placed, frozenset(marked), rests, host)}")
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
    for attempt in range(REVIEWS):
        # a script the build's check passes needs no review: the check holds the opening's rules, the
        # sides and the menu in code, and a review of a clean script cost a request to restyle it. A story taken
        # out leaves a hole only the review fills, so that script is still read; so is one nobody could check.
        if check.startswith("clean") and (attempt or not unasked):
            break
        if attempt and check == "not checked":
            break
        draft = _read(full) if name and coach else draft
        prompt = (f"Now: {deps.now}.\n\n{_section(brief, 'The listener')}\n\n{never}{limits}\n\n"
                  + ("# Taken out\n\n" + "\n".join(
                      f"- #{n} told a story the researcher didn't bring, and it was taken out: fill its time with "
                      "coaching from your notes, nothing from outside them." for n in unasked) + "\n\n"
                     if unasked else "")
                  + f"# Your notes\n\n{said}\n\n"
                  f"# The script\n\n{numbered(draft)}\n\n# The build's check\n\n{check}") if not attempt else (
                  f"The build's check after your edit:\n\n{check}\n\nFix what it names; return only those segments.")
        edited = await _ask(deps, "review", REVIEW, model, prompt, usage, LEVEL["review"], history=history)
        history = edited.all_messages()
        draft = apply_edits(draft, edited.output.segments)
        changed |= {e.number for e in edited.output.segments}
        check = await _lint(deps, plain, path, full, name, coach, draft)
    draft = _read(full) if name and coach else draft   # as the last check read it

    # what was told, for content log: the site logs it itself once the recording is made (agent.log_after)
    # with its key words, which a reworded retelling is caught by later (an empty stock slug before them)
    slugs: set = set()

    def slug(s) -> str:
        """A stock piece's slug, on the first of its places only: the log refuses a slug named twice, and a piece
        told in two parts would take every story of the session out of the log with it (2026-12-16, the bench)."""
        got = stock_slug(s, facts)
        if got in slugs:
            return ""
        slugs.add(got)
        return got
    deps.told = {"draft": path, "items": [
        " | ".join(f.replace("|", "/") for f in (s.topic, s.format, s.title, s.source))
        + f" | {slug(s)} | ".replace("  ", " ")   # no slug: " | | ", as it was before the stock
        + " ".join(story_keys(s.title, s.text)) for _, s in sorted(placed.items())]}
    note = (f"The writers' room wrote the words: the host told {len(placed)} stories in {len(rests)} places and wrote "
            f"{len(spoken)} of {len(segs)} segments from the trainer's notes, and "
            + (f"the trainer's review changed {len(changed)}. " if history is not None else
               "the build's check passed it as written, so it went without a review. ")
            + ("The site logs the stories told itself once the recording is made: no "
                                   "`content log` for them." if placed else ""))
    return draft, note


async def _lint(deps, plain, path: str, full: str, name: str | None, coach: str | None, draft: str) -> str:
    """The build's check of `draft` (written to `path` first): "clean" and its summary, or its issues. With RETIME
    the build places the draft's time checks first and rewrites the file, which the room reads back after it."""
    if not (name and coach):
        return "not checked"
    began = time.monotonic()
    await asyncio.to_thread(tools.write_file, deps, path, draft)
    argv = ["build", path, name, "--coach", coach, "--lint-only"]
    r = await asyncio.to_thread(tools.run, plain, argv + (["--retime"] if RETIME else []))
    if RETIME and r.code == 70:   # a bug in the step (it writes the draft last, or not at all): the check as it was
        logline(deps, "retime failed (exit 70): the draft checked as written")
        r = await asyncio.to_thread(tools.run, plain, argv)
    out = (r.output + "\n" + r.error).strip()
    logline(deps, f"lint exit {r.code} {time.monotonic() - began:.1f}s" + (f": {issue_kinds(out)}" if r.code else ""))
    deps.linted = plain.linted   # a clean lint here: the build after the room prices this text without another
    return ("clean: " if r.code == 0 else "") + out


ISSUE = re.compile(r"^\s*line \d+: ([^:(]{1,40})", re.MULTILINE)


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
    for rx, kind in LINT_KINDS:   # the segment-level issues ("#4 Rest: 12s of silence ..."), by kind
        n = len(rx.findall(lint))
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
