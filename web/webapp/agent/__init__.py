"""The agent: one loop for every provider, as in Claude Code. It reads the workout skill itself
(`.claude/skills/workout/`) under a short preamble on what this web client offers, and works through four
tools: run a `./harmonicfitness` command, read, write and list files. The model is passed per turn;
nothing here knows which provider it is."""
import asyncio
import functools
import json
import os
import re
import threading
import time
import tomllib
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor, TimeoutError as Waiting
from dataclasses import replace
from dataclasses import dataclass
from typing import Callable

from pydantic_ai import Agent, CancellationToken, ModelMessagesTypeAdapter, RunContext, UsageLimits, WebSearchTool
from pydantic_ai.exceptions import RunCancelled
from pydantic_ai.capabilities import NativeTool, ProcessHistory
from pydantic_ai.messages import (BinaryContent, ModelRequest, ModelResponse, NativeToolCallPart, TextPart, ToolCallPart, ToolReturnPart,
                                 UserPromptPart)
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.usage import RunUsage

from .. import config, later as scheduling, turns
from . import blockwriter, planner, tools, writers
from .tools import Deps, ToolResult
from .shared import hosting, planning
from .writers import thinking_settings, web_copy

__all__ = ["AGENT", "Deps", "LIMITS", "audition_open", "prefetch", "wants_coach", "start_feeds", "NOT_OPEN", "STOPPED", "TIMED_OUT", "TURN_SECONDS", "TurnError", "TurnOutcome",
           "run_turn"]

LIMITS = UsageLimits(request_limit=60, tool_calls_limit=120, total_tokens_limit=3_000_000)
# The writer's own web search (OpenRouter's; Gemini's Google Search, Claude's or ChatGPT's on the bench), billed
# on the site's key: research for the topics due and what's on near them. Low context keeps each search
# quick; Claude stops at max_uses a turn, and the instructions ask every writer for about six.
SEARCH = WebSearchTool(search_context_size="low", max_uses=8)
TURN_SECONDS = 900   # a turn's wall-clock cap, longer while a recording runs (tools.build_timeout): past it the run
                     # and any engine command in it are cancelled (TurnError TIMED_OUT), never retried
SKILL = (".claude/skills/workout/SKILL.md",)   # research.md is for a computer's research agents and sheets: none here
# what the skill says to read before writing, given with it: two round trips fewer before every script
# (a block draft, tools/skeleton.py, is the host's to write: the agent only mends one, by BLOCK_DRAFT)
BLOCKS = os.environ.get("HARMONICFITNESS_BLOCKS") == "1"
WRITING = ("knowledge/script.md",) if BLOCKS else ("knowledge/script.md", "knowledge/tts-rules.md")
BLOCK_DRAFT = (
    "<section name=\"A block draft\">\nA draft headed `clock: blocks` holds only the coach's talk. Code says go, rest, "
    "switch, the counts and the time left, so write none of them, and never change the `movements:` line or an `@@` line. "
    "Paragraphs have a blank line between them, fifty words at most each. Tags go round whole paragraphs and are closed: "
    "`[safety]` and `[setup]` are never cut, `[story]` holds a story, `[extra]` is heard only if there's time. "
    "`[pause 3s]` is the only other mark. Keep all that a `[safety]` paragraph says. Numbers and units in words: no digits, "
    "symbols, dashes or ellipses.\nTo change the workout itself (a movement, its length, its order, how hard it is), run `brief` again, with "
    "what changed in its flags: code plans it from the one they have, changing what they asked.\n</section>")
SETUP = (".claude/skills/setup/SKILL.md",)
COACH = (".claude/skills/coach/SKILL.md",)
SETUP_WORDS = re.compile(r"\b(set(ting)? me up|set ?up|get(ting)? started|my profile|onboard)\b", re.IGNORECASE)
# A topics job: what fills the rests, added at once with `topics add` (0.63.0), on a light turn of its own.
TOPIC_WORDS = re.compile(r"\b(my (interests|topics)|interests? (to|for) (talk|follow|hear)|"
                         r"(add|new|suggest|update|change|more|some|trending)\w*( a| an| some| this| that| my| more)?"
                         r"( new)? (topics?|interests?|podcasts?|newsletters?|blogs?|feeds?|things to talk about))\b",
                         re.IGNORECASE)
# The bare ask, with nothing named: the page's "I'd like to update my interests." and its like. The site answers
# it at once, with no model request; anything with a name in it goes to the model (a false match costs a turn).
BARE_TOPICS = re.compile(r"^\W*((hi|hey|ok|so)\W+)?((i'?d|i would) like to|i want to|can (you|we)|could (you|we)|"
                         r"let'?s|please)?\s*(update|change|add( to)?|edit)\s+((my|a|an|some|new)\s+)*"
                         r"(interests?|topics?)"
                         r"(\s+(please|now))?\W*$", re.IGNORECASE)
OPENER_MOST = 4000   # characters: a history holding only the opener is far shorter
TOPICS_OPENER = ("What's on your mind? A subject, a team, a podcast or a site you read: name it and I'll add it. "
                 "Or do you want me to offer some trending topics?")
# Asking to be set up (the quick start's interview), as against a task the setup skill also covers (interests).
ONBOARD_WORDS = re.compile(r"\b(set(ting)? me up|set ?up|get(ting)? started|my profile|onboard)\b", re.IGNORECASE)
# Asking for a workout: the one request a new listener's setup questions come with.
WORKOUT_WORDS = re.compile(r"\b(workouts?|sessions?|minutes?|mins?|train(ing)?|exercises?|routine|sweat|hiit|"
                           r"cardio|strength|stretch(ing)?|mobility|yoga|run)\b", re.IGNORECASE)
# Telling the coach what they enjoyed (the first screen's "Tell me what you enjoyed" fills in "Lately I enjoyed ").
ENJOYED = re.compile(r"^\W*(lately|recently|last (week|weekend|night)|this (week|weekend))?\W*(i|we)\s+(really\s+)?"
                     r"(enjoyed|loved|liked|saw|went to|tried)\b", re.IGNORECASE)
# The coach skill's own triggers: a new coach, a different voice, a coach that sounds or talks differently.
COACH_WORDS = re.compile(r"\b(new|another|different|own|switch|change|design|make|create)\b[^.?!]{0,30}"
                         r"\b(coach|voice|trainer)|\b(coach|voice)\b[^.?!]{0,20}\b(sounds?|talks?|a (wo)?man)\b",
                         re.IGNORECASE)

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "instructions.md"), encoding="utf-8") as _f:
    INSTRUCTIONS = _f.read()
# who writes the words: the instructions mark what differs (<!-- writers: one --> ... <!-- writers: end -->)
WRITERS_BLOCK = re.compile(r"<!-- writers: (one|three) -->(.*?)<!-- writers: end -->", re.DOTALL)
WRITERS = config.WRITERS
# a passage only some turns need (<!-- when: setup --> ... <!-- when: end -->): every request of a turn sends the
# instructions whole, so a workout turn for a listener who is set up doesn't carry the quick start, the topics job,
# "Lately I enjoyed" or a workout for later (0.104.0: about a fifth of them)
WHEN_BLOCK = re.compile(r"<!-- when: (\w+) -->(.*?)<!-- when: end -->\n?", re.DOTALL)
WANTS = ("setup", "topics", "enjoyed", "later", "photos")   # what a turn may need beyond a workout


# the lean harness's passages (<!-- lean: on --> ... <!-- lean: end -->), and the ones it replaces (lean: off)
LEAN_BLOCK = re.compile(r"<!-- lean: (on|off) -->(.*?)<!-- lean: end -->\n?", re.DOTALL)


def preamble(writers: str = "one", wants=WANTS, lean: bool = False) -> str:
    """The instructions for a turn whose words this agent writes ("one") or three writers write ("three"), with
    the passages for what the turn `wants` (WANTS: all of them unless named), and the lean harness's in place of
    the skeleton's when `lean` (three writers only)."""
    on = "on" if lean and writers == "three" else "off"
    text = LEAN_BLOCK.sub(lambda m: m.group(2) + "\n" if m.group(1) == on else "", INSTRUCTIONS)
    text = WRITERS_BLOCK.sub(lambda m: m.group(2) if m.group(1) == writers else "", text)
    return WHEN_BLOCK.sub(lambda m: m.group(2) + "\n" if m.group(1) in wants else "", text)


def wants(deps, line: str, history=None) -> frozenset:
    """What a turn needs beyond a workout (WANTS), from its facts and the listener's lines so far: the setup skill
    coming, a topics job or topics named, something they enjoyed, a time for later, and kit photos sent now or
    earlier in the conversation (whose readback is answered in a later turn)."""
    said = [line or ""]
    for m in history or ():
        for part in getattr(m, "parts", ()):
            if type(part).__name__ == "UserPromptPart" and isinstance(part.content, str):
                said.append(part.content)
    text = "\n".join(said)
    out = {"setup"} if deps.setup else set()
    if deps.topics or TOPIC_WORDS.search(text):
        out.add("topics")
    if any(ENJOYED.search(t) for t in said):
        out.add("enjoyed")
    if deps.later or deps.scheduled_run:
        out.add("later")
    if getattr(deps, "photos", False) or "photo" in text:
        out.add("photos")
    return frozenset(out)


PREAMBLE = preamble("one")
# the tools that make or change a draft: a conversation that used one has a draft its turns may edit (needs_writing)
DRAFTING = ("plan_workout", "write_file", "edit_segments", "write_script")


# With three writers this agent designs and fixes the script but writes none of it: script.md's craft is theirs
CRAFT = "\n## Getting the workout done"
# ... and of tts-rules.md only the draft's format and the markers: what a voice can read is the writers'
SKELETON_RULES = ("The draft", "Markers")


def skeleton_rules(text: str) -> str:
    """tts-rules.md's opening (before its first `## `) and the `## ` sections the skeleton is written by."""
    head, *rest = re.split(r"^(?=## )", text, flags=re.MULTILINE)
    return "".join([head] + [part for part in rest if part[3:].split("\n", 1)[0].strip() in SKELETON_RULES]).rstrip()


def room_skill(text: str) -> str:
    """The workout skill as a three-writers turn needs it: without its Write step, which the writers do, and of its
    Deliver step only a redo, since the site logs the session and the stories once the recording is made."""
    text = re.sub(r"^## 5\. Write\n.*?(?=^## )", "", text, flags=re.MULTILINE | re.DOTALL)
    m = re.search(r"^## 7\..*?\Z", text, flags=re.MULTILINE | re.DOTALL)
    if m:
        redo = re.search(r"^- A redo .*$", m.group(0), flags=re.MULTILINE)
        text = text[:m.start()] + "## 7. Afterwards\n\n" + (redo.group(0) + "\n" if redo else "")
    return text


@functools.lru_cache(maxsize=8)
def kits_from_photos(engine_root: str) -> str:
    """The setup skill's Kits from photos, as the web gives it: every turn may carry photos (0.83.0), and the setup
    skill comes only while a listener is set up, so its photo rules come on their own the rest of the time."""
    with open(os.path.join(engine_root, SETUP[0]), encoding="utf-8") as f:
        text = web_copy(f.read())
    m = re.search(r"^\*\*Kits from photos\.\*\*.*?(?=\n\n)", text, re.MULTILINE | re.DOTALL)
    if not m:   # a renamed section would drop the photo rules from the web unnoticed
        raise ValueError("no Kits from photos section in the setup skill")
    return m.group(0)


@functools.lru_cache(maxsize=16)
def skill_text(engine_root: str, setup: bool = False, coach: bool = False, writers: str = "one",
               topics: bool = False, photos: bool = True, writing: bool = True) -> str:
    """The workout skill as the engine ships it (and the setup skill, for a listener not set up yet, and the
    coach skill while a coach is being made), so the web follows the same steps as the CLI, less the passages
    marked for a computer only; with three writers, script.md only up to its craft and tts-rules.md only its draft and markers: the rest is the writers'.
    With three writers the skill's own Write step and its logging go too: the writers write, and the site logs the
    session and the stories itself. The setup skill's photo rules come only with `photos` (a turn with kit photos).
    Without `writing`, none of script.md and tts-rules.md: a lean turn's plan needs neither (needs_writing)."""
    parts = []
    if topics and not (setup or coach):   # a topics job: the preamble's own rule is all it needs, read in a moment
        return ""
    for rel in (SETUP if setup else ()) + (COACH if coach else ()) + SKILL + (WRITING if writing else ()):
        with open(os.path.join(engine_root, rel), encoding="utf-8") as f:
            text = web_copy(f.read())
        if writers == "three" and rel == "knowledge/script.md" and CRAFT in text:
            text = text[:text.index(CRAFT)]
        if writers == "three" and rel == "knowledge/tts-rules.md":
            text = skeleton_rules(text)
        if writers == "three" and rel in SKILL:
            text = room_skill(text)
        parts.append(f"<file path=\"{rel}\">\n{text}\n</file>")
    if writing and BLOCKS:   # and the older form's, for a script written in it before and changed now
        with open(os.path.join(engine_root, "knowledge/tts-rules.md"), encoding="utf-8") as f:
            parts.append("<section name=\"A draft with no `clock: blocks` line\">\n" + skeleton_rules(web_copy(f.read())) + "\n</section>")
        parts.append(BLOCK_DRAFT)
    if not setup and photos:   # the setup skill's photo rules, which its whole text carries when it comes
        # its own tag, not the skill's path: a listener who is set up never gets the setup skill itself
        parts.append(f"<section of=\"the setup skill\" name=\"Kits from photos\">\n{kits_from_photos(engine_root)}\n</section>")
    return "\n\n".join(parts)


def needs_setup(home: str) -> bool:
    """A listener whose profile has no experience level yet: setup's quick start sets it first."""
    try:
        with open(os.path.join(home, "profile.md"), encoding="utf-8") as f:
            text = f.read()
        block = text.split("+++")[1] if text.startswith("+++") else ""
        return not tomllib.loads(block).get("experience")
    except (OSError, IndexError, ValueError):
        return True


def wants_setup(line: str | None) -> bool:
    return bool(line and SETUP_WORDS.search(line))


# A new listener's first screen sends the quick start's first answers after the request ("About me: call me Sam.
# I'm new to this... At home I have ..."), and says before they send it that the first workout records at once.
ABOUT_ME = re.compile(r"(^|\s)About me: ")


def about_me(line: str | None) -> bool:
    """The first screen's answers to the quick start's first questions are in this line."""
    return bool(line and ABOUT_ME.search(line))


def wants_coach(line: str | None) -> bool:
    return bool(line and COACH_WORDS.search(line))


def wants_topics(line: str | None) -> bool:
    return bool(line and TOPIC_WORDS.search(line))


def topics_job(first: str | None, line: str | None) -> bool:
    """Whether this turn is a topics job (`topics add`, or trending ideas): a conversation that began with it (on
    its first turn `first` is this line), where this line asks for nothing else (a workout, what they enjoyed, a
    coach). A topic asked for in a workout's check-in stays in the workout's turn, with its skill."""
    if not line or intent(line) in ("workout", "setup", "coach") or ENJOYED.search(line) or WORKOUT_WORDS.search(line):
        return False   # "my interests, then a workout" needs the workout skill
    return wants_topics(first)


# A question as this coach asks one (instructions.md, "one question a reply"): in bold, ending on its question mark
_BOLD_QUESTION = re.compile(r"(\*\*|__)[^*_\n]*\?\s*\1")


def asks(reply: str | None) -> bool:
    """Whether a reply leaves the listener something to answer: it holds a question in bold (how this coach asks),
    or ends on a question mark. A reply that only reports ("You're fully set up...") asks nothing, so the page
    doesn't offer its conversation to pick up again."""
    text = (reply or "").strip()
    return bool(_BOLD_QUESTION.search(text)) or text.endswith("?")


def answered_before(asked: str, reply: str) -> str:
    """What was said before a conversation's first turn, where the site planned a workout for later itself
    (webapp.frompage): the first turn to read it takes it as its own check-in."""
    return ("The check-in so far, which the site answered for you from the listener's picks on the page. The listener "
            f"asked:\n\n{asked}\n\nYou said:\n\n{reply}")


def opener_turn(line: str) -> "TurnOutcome":
    """The bare "update my interests" answered at once, with no model request: the opener, kept in the history
    as the model's own reply, so the next turn reads it as a conversation already under way."""
    history = [ModelRequest(parts=[UserPromptPart(content=line)]), ModelResponse(parts=[TextPart(content=TOPICS_OPENER)])]
    return TurnOutcome(history_json=ModelMessagesTypeAdapter.dump_json(history).decode("utf-8"), reply=TOPICS_OPENER,
                       usage={"requests": 0, "tool_calls": 0, "input_tokens": 0, "output_tokens": 0, "searches": 0})


def only_opener(history_json: str | None) -> bool:
    """Whether a conversation's history is just the site's opener: its next turn is the first that reads step 1."""
    if not history_json or len(history_json) > OPENER_MOST:   # a longer one holds more than the opener
        return False
    try:
        history = ModelMessagesTypeAdapter.validate_json(history_json or "")
    except ValueError:
        return False
    return (len(history) == 2 and isinstance(history[1], ModelResponse)
            and [getattr(p, "content", None) for p in history[1].parts] == [TOPICS_OPENER])


def topics_context(home: str) -> str:
    """What a topics turn starts from, in place of step 1: the topics, venues and never-bring-up lines as
    content.md has them (`topics add` checks for a name already there itself)."""
    try:
        with open(os.path.join(home, "content.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return "No content.md yet."
    body = text.split("+++", 2)[2] if text.startswith("+++") and text.count("+++") >= 2 else text
    keep, out = False, []
    for line in body.splitlines():
        if line.startswith("## "):
            keep = line[3:].strip().casefold() in ("topics", "venues", "never bring up", "learned from you")
        if keep:
            out.append(line)
    return ("A topics job: the listener's content.md, its topics, venues and never-bring-up lines as they stand "
            "(nothing else from step 1 was read this turn):\n\n" + "\n".join(out).strip())


def intent(line: str | None) -> str:
    """What a first message asks for: "setup" (to be set up), "workout", "coach", or "task" (one job: change
    the equipment, update an injury or interests, a question). No message reads as a workout request."""
    if not line or not line.strip():
        return "workout"
    if ONBOARD_WORDS.search(line):
        return "setup"
    if COACH_WORDS.search(line):
        return "coach"
    if ENJOYED.search(line):   # "Lately I enjoyed a 5k run" is something they enjoyed, not a workout request
        return "task"
    if WORKOUT_WORDS.search(line) and not re.search(r"\b(equipment|kit|injur\w*|pain|hurts?|sore|interests?|topics?)\b", line, re.I):
        return "workout"
    return "task"


def audition_open(home: str) -> bool:
    """Whether an audition is waiting for the listener's pick (a candidates list in me/coaches/.auditions/)."""
    base = os.path.join(home, "coaches", ".auditions")
    try:
        return any(os.path.isfile(os.path.join(base, d, "candidates.json")) for d in os.listdir(base))
    except OSError:
        return False


AGENT = Agent(deps_type=Deps, output_type=str, retries=1)   # its instructions come with each run (instructions)


def needs_writing(deps) -> bool:
    """Whether a turn's instructions carry script.md and tts-rules.md. A lean turn plans and the writers write, so
    its requests go without them (about 2,700 tokens each, 2026-12-17); a draft the room hands back to fix brings
    them in its tool result (with_writing), so the instructions, and the prefix the provider cached, never change
    within a turn. A turn whose conversation already has a draft (a wording change before Record) carries them."""
    return not (deps.lean and deps.writers == "three") or deps.drafted


def with_writing(deps, result: ToolResult) -> ToolResult:
    """The room's result as the agent reads it: with the writing rules when the draft came back to fix and the
    turn's instructions left them out (needs_writing)."""
    if needs_writing(deps) or deps.offer is not None or result.refused:
        return result
    rules = skill_text(deps.engine_root, False, False, deps.writers, False, False, True)
    rules = rules[rules.index('<file path="' + WRITING[0]):]
    return result.model_copy(update={"output": result.output + "\n\nThe rules a fix is written by:\n\n" + rules})


# The site runs on minutes (webapp.hosted): said last, so it wins over what the instructions and the skills say about
# keys and prices, which are written for HarmonicFitness on a listener's own computer, on their own keys.
HOSTED_NOTE = (
    "## This site runs on minutes\n"
    "On this site the listener has no keys and pays no voice or model service: the site writes and speaks every "
    "workout itself, and a recording costs the listener minutes, a minute for each minute of the workout, which "
    "they buy in **Settings**, under **Minutes**. Wherever the instructions above or a skill speak of a key, a "
    "service's price, dollars, a free tier, a balance or Settings' Keys, none of it exists here: never mention a "
    "key, a price in money, or a voice or model service by name. Where they say the Record or Schedule it button "
    "shows the price, it shows the minutes; say nothing of the minutes yourself. Only the coaches step 1 lists "
    "speak here, all ready-made and chosen on the **Coaches** page: never offer another, never offer to make one, "
    "and never say more voices come with a key. The privacy line, when it's yours to say: the workout's script "
    "is sent to the services that write and speak it, and it can mention their injuries; nothing about keys or "
    "free tiers. If they ask what a workout costs or how to get more: minutes, in **Settings**."
)


def instructions(deps) -> str:
    """A turn's instructions, whole and fixed as it begins. Given to the run as one string, never as functions on
    AGENT: pydantic-ai leaves the cache mark off a Gemini request with any instruction a function made, so for as
    long as these were functions the agent's prefix was billed in full on every request (found 2026-12-22). The
    clock goes with the listener's line instead (clock), so the text is the same from one minute to the next."""
    parts = (preamble(deps.writers, deps.wants, deps.lean),
             skill_text(deps.engine_root, deps.setup, deps.coach, deps.writers, deps.topics, "photos" in deps.wants,
                        needs_writing(deps)),
             HOSTED_NOTE)
    return "\n\n".join(p for p in parts if p)


def clock(deps) -> str:
    """The listener's date and time, said at the top of each turn's message (instructions says why not there)."""
    return f"Now: {deps.now} (today is {deps.today})."


# What the listener sees while a tool runs: what it means for them, never a command or a file's name.
STEPS = {"brief": "Working out today's safe moves", "build": "Recording your workout",
         "check": "Checking your profile is complete", "content": "Choosing what fills the rests",
         "coaches": "Checking which coaches can speak", "coverage": "Looking at your recent sessions",
         "feeds": "Gathering today's news and weather", "get": "Checking your settings",
         "log-session": "Logging the session", "movements": "Looking through the moves",
         "youtube": "Finding a video", "keys": "Checking your voice keys", "help": "Looking up how a step works",
         "interests": "Noting what you enjoy", "workouts": "Looking at your past workouts",
         "topics": "Adding your topic"}
# a command's second word, where it says more than the first
SUB_STEPS = {("get", "cost"): "Pricing the recording", ("get", "web-builds"): "Checking your past recordings",
             ("content", "log"): "Noting the stories you heard", ("content", "reserve"): "Checking the story stock",
             ("content", "trending"): "Seeing what's trending today",
             ("youtube", "transcript"): "Reading a video's transcript", ("youtube", "puzzles"): "Finding a puzzle",
             ("youtube", "done"): "Noting the video series", ("movements", "--about"): "Reading the coaching notes"}
OTHER_STEP = "Running a check"
# After the recording, what the model reads (say, why a total ran off plan) is all one step to the listener.
WRAPPING_UP = "Wrapping up"
# What the model is doing between tools, by what the turn did last (Deps.phase): shown while it thinks.
THINK = {"": "Reading your message", "brief": "Planning your script", "skeleton": "Writing your script",
         "rests": "Writing your script",
         "draft": "Checking over the script", "lint_failed": "Fixing the script",
         "linted": "Getting the recording ready", "priced": "Writing up the plan",
         "recorded": WRAPPING_UP, "audition": "Introducing the voices", "coach": "Working on your coach"}
THINK_OTHER = "Deciding what to do next"
COACH_STEPS = {"make": "Making your coach's voice", "audition": "Auditioning voices for your coach",
               "keep": "Saving your new coach", "forget-audition": "Tidying up the audition",
               "archive": "Putting that coach away"}
READS = ((".claude/skills/coach/", "Reviewing how coaches are made"), (".claude/skills/setup/", "Reviewing the setup steps"),
         ("knowledge/voices", "Reviewing the voice options"), ("knowledge/movements", "Looking through the moves"),
         ("knowledge/programming", "Reviewing how to set effort and rest"),
         ("knowledge/sessions", "Choosing the session's shape"), ("knowledge/kits", "Checking what your kit can do"),
         ("knowledge/content", "Planning what fills the rests"),
         ("me/profile.md", "Getting to know you"), ("me/training.md", "Checking your training and kit"),
         ("me/health.md", "Checking today's safety limits"), ("me/log.md", "Looking at your recent sessions"),
         ("me/content.md", "Checking your interests"), ("me/workouts/research/", "Gathering today's stories"),
         ("me/workouts/", "Looking at your workout"), ("me/coaches/", "Getting to know your coach"),
         ("coaches/", "Getting to know your coach"), ("knowledge/injury-playbook", "Reviewing the safety rules"),
         ("knowledge/script", "Reviewing how to write the script"), ("knowledge/tts", "Reviewing how to write for the voice"),
         ("knowledge/", "Reviewing the coaching guides"), (".claude/skills/", "Reviewing the workout steps"))


def _read_step(path: object) -> str:
    if isinstance(path, str):
        for prefix, text in READS:
            if path.startswith(prefix):
                return text
    return "Looking through your files"


def _write_step(path: object, fixing: bool = False, skeleton: bool = False) -> str:
    if isinstance(path, str) and path.startswith("me/coaches/"):
        return "Describing your coach"
    if isinstance(path, str) and path.endswith(".draft.txt"):
        return "Planning the script's timing" if skeleton else \
            "Tightening the script's timing" if fixing else "Writing your script"
    if isinstance(path, str) and path.startswith("me/workouts/research/"):
        return "Saving today's research"
    return "Saving your notes"


def _say(deps: Deps, text: str, tool: str, code: int | None, step: int, think: bool = False) -> None:
    if deps.say is not None:
        try:
            if think:
                deps.say(text, tool, code, step, think=True)
            else:
                deps.say(text, tool, code, step)
        except Exception:  # noqa: BLE001 - a progress line never fails the turn
            pass


def _begin(deps: Deps, text: str, tool: str, think: bool = False) -> int:
    """A step shown as running, as its tool starts (or as the model starts thinking); its id."""
    deps.steps += 1
    _say(deps, text, tool, None, deps.steps, think)
    return deps.steps


# How hard Gemini thinks, by what the turn is doing. Its default thought for 3,000 to 9,500 tokens a request
# (a 96-second write in 0.49.4's loop, two thirds of it thinking): designing, writing and fixing the script get
# medium, and the steps between them (running the brief, the reply that ends the turn) get low. The rests, written
# first after the skeleton and where every story is told, get high: the judges heard headlines read out at medium.
THINK_HARD = ("brief", "skeleton", "draft", "lint_failed")
THINK_HARDEST = ("rests",)


def thinking_level(model, phase: str, writers: str = "one") -> str | None:
    """HIGH, MEDIUM or LOW for a model whose thinking the harness can set (writers.thinking_settings: a Gemini key's,
    or any model through OpenRouter), by the turn's phase; None for any other (its provider's default). With
    the writers' room the request after the skeleton only hands it to write_script (or fixes its clock): no stories
    to write, so no HIGH (one thought for 32 s, 2026-11-02)."""
    if thinking_settings(model, "LOW") is None:
        return None
    if phase in THINK_HARDEST and writers == "three":
        return "MEDIUM"
    return "HIGH" if phase in THINK_HARDEST else "MEDIUM" if phase in THINK_HARD else "LOW"


class Narrated(WrapperModel):
    """The turn's model, saying what it's thinking about while each request runs: the longest waits in a turn
    (reading the message, writing the script) are the model's, between tools, and were silent."""

    def __init__(self, wrapped, deps: Deps):
        super().__init__(wrapped)
        self._deps = deps

    async def request(self, messages, model_settings, model_request_parameters):
        deps = self._deps
        text = THINK.get(deps.phase, THINK_OTHER)
        deps.loop = asyncio.get_running_loop()   # where a tool's thread starts the personal content writer
        n = _begin(deps, text, "think", think=True)
        level = thinking_level(self.wrapped, deps.phase, deps.writers)
        if level:
            model_settings = dict(model_settings or {}, **thinking_settings(self.wrapped, level))
        if deps.lean:   # the turn's prefix, read from cache (writers.cache_settings)
            model_settings = dict(model_settings or {}, **writers.cache_settings(self.wrapped))
        try:
            response = await super().request(messages, model_settings, model_request_parameters)
        except BaseException:
            _say(deps, text, "think", 1, n, think=True)
            raise
        _say(deps, text, "think", 0, n, think=True)
        if any(isinstance(p, NativeToolCallPart) for p in response.parts):
            deps.untrusted = True   # its own web search: pages strangers wrote
        if deps.phase == "":
            deps.phase = "working"
        return response


def _step(deps: Deps, text: str, tool: str, work: Callable[[], ToolResult]) -> ToolResult:
    """Run a tool as one step: running while it works, then done or failed."""
    n = _begin(deps, text, tool)
    try:
        result = work()
    except BaseException:
        _say(deps, text, tool, 1, n)
        raise
    _say(deps, text, tool, 0 if result.refused else result.code, n)   # a refusal is the model's to fix
    return result


def _coach_folders(home: str) -> set[str]:
    try:
        return {d for d in os.listdir(os.path.join(home, "coaches")) if not d.startswith(".")}
    except OSError:
        return set()


RECORDING = "Recording your workout"
AUTO_RECORDED = ("Recorded straight away: the listener chose Record without asking in Settings, so there was no "
                 "Record button. Log the session unless the site says below that it did, then end your turn with "
                 "the plan (the table below, as it stands: the site worked it out from the script), the coach, and "
                 "a line saying it's ready (in place of the one-line reply).")
SCHEDULED_RECORDED = ("Recorded on time: the listener scheduled this workout and approved it, up to its ceiling, when "
                      "they pressed Schedule it, so there was no Record button. Log the session unless the site says "
                      "below that it did, then end your turn with the plan (the table below, as it stands: the site "
                      "worked it out from the script), the coach, and a line saying it's ready for their time (in "
                      "place of the one-line reply).")
# log-session's refusal for a draft not built as it stands: sent ahead of its recording, it's kept for then
NOT_BUILT = "no build of"
LOG_KEPT = ("Kept: this draft isn't recorded yet, so the site logs the session with these fields the moment the "
            "recording is made. Don't run log-session for it again.")
ALREADY_LOGGED = "Already logged: the site logged this session as the recording was made. Nothing more to log."
LOGGING = "Logging the session"
NOTING_LOG = "Noting the session for your log"   # a log-session sent before the recording: kept until it's made
NOTING = "Noting the stories you heard"
LOG_BATCH = 25   # stories a content log takes at once: 6 + 2 * 25 arguments, under tools.run's 60


def log_after(deps: Deps, ok: dict, draft: str, result: ToolResult) -> ToolResult:
    """Once a recording is made, the site logs it, so the model needn't spend a request on each: the stories the
    writers' room told (content log) and the log-session the agent sent ahead of the recording (kept on the offer
    for a Record button's turn). Either one refused goes to the model in the result, to fix and run itself."""
    notes = []
    room = deps.told if deps.told and deps.told.get("draft") == draft else {}
    told = ok.get("told") or room.get("items")
    if told:
        # in batches under tools.run's cap on a command's arguments: one log of a 40-minute session's 36 stories
        # went over it and was refused whole, so nothing it told was recorded and the next day's retold it
        # (2026-11-22)
        batches = [told[i:i + LOG_BATCH] for i in range(0, len(told), LOG_BATCH)]

        def log_all() -> ToolResult:
            done = 0
            for batch in batches:
                argv = ["content", "log", "--date", deps.today, "--draft", draft]
                for item in batch:
                    argv += ["--item", item]
                r = tools.run(deps, argv)
                if r.code != 0:
                    return r.model_copy(update={"output": f"{done} of {len(told)} logged before this. " + r.output})
                done += len(batch)
            return r
        r = _step(deps, NOTING, "run content log", log_all)
        deps.log_trouble = deps.log_trouble or r.code != 0
        notes.append(f"The site logged the {len(told)} stories the writers told (content log): don't log them again."
                     if r.code == 0 else
                     f"The site's content log of the writers' stories was refused (exit {r.code}): "
                     f"{(r.output + ' ' + r.error).strip()[:600]}. Run content log yourself for the ones not logged, "
                     "fixed.")
    pending = ok.get("log") or deps.pending_log
    if pending and tools._flag(pending, "--draft") == draft and deps.logged != draft:
        r = _step(deps, LOGGING, "run log-session", lambda: tools.run(deps, pending))
        if r.code == 0:
            deps.logged = draft
            notes.append("The site logged the session with the log-session you sent before the recording: don't run "
                         "it again.")
        else:
            deps.log_trouble = True
            notes.append(f"The log-session you sent before the recording was refused (exit {r.code}): "
                         f"{(r.output + ' ' + r.error).strip()[:600]}. Run it again, fixed.")
    deps.pending_log = None
    if not notes:
        return result
    return result.model_copy(update={"output": result.output + "\n\n" + "\n".join(notes)})


def _draft_text(deps: Deps, path: str) -> str:
    full, _ = tools._mine(deps, path)
    try:
        with open(full, encoding="utf-8") as f:
            return f.read()
    except (OSError, TypeError):
        return ""


def _fixable(deps: Deps, report: str) -> list[int]:
    """Adds the segments `report` names to the ones a fix may touch (deps.fixable); any of them once a report names
    none, or says the length is off, whose words may be anywhere. Returns the ones this report named."""
    named = writers.named_segments(report, _draft_text(deps, deps.stopped))
    if not named or "<-- too " in report:
        deps.fixable = None
    elif deps.fixable is not None:
        deps.fixable |= set(named)
    writers.logline(deps, "recording stopped: a fix may edit " + (
        "any segment" if deps.fixable is None else "segment(s) " + ", ".join(map(str, sorted(deps.fixable)))))
    return named


def _reword(deps: Deps, ok: dict, result: ToolResult) -> ToolResult:
    """A recording that stopped partway, as the agent reads it: what stopped it, the segments named as written,
    and that only they are its to fix (tools.ONLY_REWORD, which the other tools hold it to). The offer's log and
    stories stay for the recording that follows: a Record press's turn has them nowhere else."""
    draft = deps.stopped
    deps.phase, deps.lint_failed = "lint_failed", True   # the next request fixes a script; it isn't wrapping up
    deps.voice_warmed = False   # its machine may stop while the line is reworded (_warm_voice, from edit_segments)
    if deps.pending_log is None and ok.get("log"):
        deps.pending_log = list(ok["log"])
    if deps.told is None and ok.get("told"):
        deps.told = {"draft": draft, "items": list(ok["told"])}
    # from its error alone: its output holds the lint's warnings too, which name segments nothing is wrong with
    named = _fixable(deps, result.error)
    shown = writers.only_segments(_draft_text(deps, draft), named) if named else ""
    return result.model_copy(update={"output": writers.without_table(result.output) + "\n\nNot recorded: "
                                     + tools.ONLY_REWORD
                                     + ("\n\n### the segments it names, as written\n" + shown if shown else "")})


OFF_PLAN = 2   # the build's exit when the MP3's total ran more than five percent off plan: an MP3 was still made
OFF_PLAN_NOTE = f"{RECORDING} (a little off its planned length)"
PROGRESS = re.compile(r"^\s*\[(\d+)/(\d+)\]", re.MULTILINE)   # render_cloud's "  [18/40] 4.2s audio"
PROGRESS_EVERY = 2.0   # seconds between progress updates, at most


def _log_sizes(home: str) -> dict[str, int]:
    """Each build log's size now (me/workouts/.logs/*.log), so a recording reads only the lines it adds."""
    where = os.path.join(home, "workouts", ".logs")
    try:
        return {n: os.path.getsize(os.path.join(where, n)) for n in os.listdir(where) if n.endswith(".log")}
    except OSError:
        return {}


def _progress(home: str, before: dict[str, int]) -> tuple[int, int] | None:
    """(sent, of) from the newest "[n/m]" line the build has added to its log since `before`, or None."""
    where = os.path.join(home, "workouts", ".logs")
    found = None
    for name, size in _log_sizes(home).items():
        start = before.get(name, 0)
        if size < start:   # the log passed its limit and started over (build.log_to)
            start = 0
        elif size == start:
            continue
        try:
            with open(os.path.join(where, name), "rb") as f:
                f.seek(start)
                text = f.read().decode("utf-8", "replace")
        except OSError:
            continue
        hits = PROGRESS.findall(text)
        if hits:
            found = (int(hits[-1][0]), int(hits[-1][1]))
    return found


def _recording(deps: Deps, args: list[str], tool: str) -> ToolResult:
    """The approved recording: "Designing <coach>'s voice" first when the coach is made in this build (until its
    folder appears in me/coaches/), then "Recording your workout", which counts the pieces sent as the build's
    log shows them ("Recording your workout: 18 of 40"). A total off plan (exit 2) still made an MP3, so it ends
    as done, with a note. The watch thread says each change while this thread waits on the engine and is joined
    before this thread says anything again, so the worker's connection (`say` writes a job event on it) is never
    used by two threads at once; the heartbeat has its own."""
    ok = deps.approved or {}
    design = f"Designing {ok.get('coach') or 'your coach'}'s voice" if ok.get("design") else None
    folders = _coach_folders(deps.home)
    logs = _log_sizes(deps.home)
    first = _begin(deps, design or RECORDING, tool)
    recording: list[int] = [] if design else [first]
    shown = [RECORDING]
    stop = threading.Event()

    def watch() -> None:
        last = 0.0
        while not stop.wait(1.0):
            if not recording:
                if _coach_folders(deps.home) - folders:
                    _say(deps, design, tool, 0, first)
                    recording.append(_begin(deps, RECORDING, tool))
                continue
            now = time.monotonic()
            if now - last < PROGRESS_EVERY:
                continue
            seen = _progress(deps.home, logs)
            text = f"{RECORDING}: {seen[0]} of {seen[1]}" if seen and seen[1] > 1 else RECORDING
            if text != shown[0]:
                shown[0] = text
                last = now
                _say(deps, text, tool, None, recording[0])
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    code = 1
    try:
        result = tools.run(deps, args)
        code = result.code
        return result
    finally:
        stop.set()
        watcher.join()
        if not recording:
            _say(deps, design, tool, code, first)
        elif code == OFF_PLAN:
            _say(deps, OFF_PLAN_NOTE, tool, 0, recording[0])
        else:
            _say(deps, RECORDING, tool, code, recording[0])


@AGENT.tool(sequential=True)
def run(ctx: RunContext[Deps], args: list[str]) -> ToolResult:
    """Run one ./harmonicfitness command in the listener's folder: args is the argv after
    ./harmonicfitness, e.g. ["brief", "--goal", "strength", "--minutes", "25", "--preset", "hotel-room",
    "--save", "me/workouts/<stem>/<stem>.draft.txt"]. Returns the exit code, stdout and stderr."""
    deps = ctx.deps
    first = args[1] if args and args[0] == "./harmonicfitness" and len(args) > 1 else (args[0] if args else "")
    text = STEPS.get(first, OTHER_STEP) if isinstance(first, str) else OTHER_STEP
    rest = args[1:] if args and args[0] == "./harmonicfitness" else args
    if len(rest) > 1 and isinstance(rest[1], str) and (first, rest[1]) in SUB_STEPS:
        text = SUB_STEPS[(first, rest[1])]
    # the worker's log names the command and its subcommand ("run get web-builds"), never a value
    sub = rest[1] if len(rest) > 1 and isinstance(rest[1], str) and re.fullmatch(r"[a-z][a-z-]*", rest[1]) else ""
    tool = (f"run {first} {sub}".strip() + (" --lint-only" if first == "build" and "--lint-only" in args else ""))[:40]
    if first == "build" and "--lint-only" not in args:
        draft = rest[1] if len(rest) > 1 else None
        if deps.approved and deps.approved.get("draft") == draft:
            deps.phase = "recorded"
            ok = dict(deps.approved)
            result = _recording(deps, args, tool)
            deps.record_code, deps.record_coach = result.code, ok.get("coach")
            if deps.recorded:   # logged before the checkpoint, so a turn that stops after it keeps the log too
                result = log_after(deps, ok, deps.recorded, result)
            if deps.recorded and deps.checkpoint is not None:
                deps.checkpoint()   # the coach, the MP3 and the clips, kept now: a later stop can't lose them
            if result.stopped:
                result = _reword(deps, ok, result)
            return result
        text = "Checking and pricing the script"   # an unapproved build checks the script, then prices it
    if first == "build" and "--lint-only" in args:
        text = ("Planning the script's timing" if deps.skeleton == "skeleton" else
                "Checking the script so far" if deps.skeleton else
                "Checking the script again" if deps.lint_failed else "Checking the script's safety and timing")
    if first == "coaches" and len(rest) > 1 and rest[1] in COACH_STEPS:
        text = COACH_STEPS[rest[1]]
    logs = tools._flag(rest, "--draft") if first == "log-session" else None
    if logs and deps.logged == logs:   # the site logged it as the recording was made
        return ToolResult(code=0, output=ALREADY_LOGGED)
    if logs and deps.recorded != logs:   # sent ahead of the recording: noted now, logged once it's made
        text = NOTING_LOG

    def work() -> ToolResult:
        r = tools.run(deps, args)
        if logs and not r.refused and r.code != 0 and NOT_BUILT in r.output + r.error:
            # kept, and run by the site the moment the recording is made (log_after): a success, on the
            # listener's steps and in the worker's log alike
            deps.pending_log = list(rest)
            if deps.offer and deps.offer.get("draft") == logs:
                deps.offer["log"] = list(rest)
            return ToolResult(code=0, output=LOG_KEPT)
        return r
    result = _step(deps, text, tool, work)
    if result.refused:   # the site's own refusal: the script wasn't checked, so nothing about it changes
        return result
    if logs and result.code == 0 and result.output != LOG_KEPT:
        deps.logged = logs
    if first == "build" and deps.skeleton:   # the lint gave the budgets: the words come next
        # after the whole skeleton's budgets come the rests, the stories: the request that writes them thinks hardest
        deps.phase = "rests" if deps.skeleton == "skeleton" else "skeleton"
        deps.skeleton = ""
        deps.lint_failed = False
    elif first == "build":
        deps.lint_failed = result.code != 0
        if deps.stopped and result.code != 0:   # a fix the check refused: what it names may be fixed too
            _fixable(deps, result.output + "\n" + result.error)
        deps.phase = "lint_failed" if result.code != 0 else ("linted" if "--lint-only" in args else "priced")
        offer = deps.offer
        asked = (deps.phase == "priced" and deps.auto_record and offer and offer.get("draft") == rest[1]
                 and not deps.recorded and deps.reserve is not None)
        # refused, the Record button stays, and reserve has said which refused it (the allowance or the minutes)
        # for the closing line
        if asked and deps.reserve(int(offer.get("chars") or 0)):
            # Record without asking (Settings): approved as the Record button would, today's allowance reserved
            # first; past the allowance the offer stays, and the button says why
            deps.approved, deps.offer = offer, None
            recorded = run(ctx, args)
            if not deps.recorded:
                return recorded
            table = tools.plan_table(offer)
            deps.record_table = table
            return recorded.model_copy(update={"output": (SCHEDULED_RECORDED if deps.scheduled_run else AUTO_RECORDED)
                                               + ("\n\n" + table + "\n" if table else "") + "\n" + recorded.output})
    elif first == "brief":
        deps.phase = "brief"
        if deps.writers == "three" and result.code == 0:
            _start_stories(ctx, args)
            if BLOCKS:
                planned = _planned(ctx, args)
                if planned is not None:
                    return planned
                return result.model_copy(update={"output": planning.for_planner(result.output)})
    elif first == "coaches" and len(rest) > 1 and rest[1] == "audition":
        deps.phase = "audition"
    elif first == "coaches" and len(rest) > 1 and rest[1] in ("make", "keep"):
        deps.phase = "coach"
    return result


@AGENT.tool(sequential=True)
def read_file(ctx: RunContext[Deps], path: str) -> ToolResult:
    """Read a text file: me/... (the listener's folder) or the engine's knowledge/, .claude/skills/, coaches/."""
    text = WRAPPING_UP if ctx.deps.phase == "recorded" else _read_step(path)
    return _step(ctx.deps, text, "read_file", lambda: tools.read_file(ctx.deps, path))


def _start_stories(ctx: RunContext[Deps], args: list[str]) -> None:
    """The researcher starts as the brief is saved, on the turn's loop, and works while the agent designs the
    skeleton; write_script waits for it. Not in the lean harness: there the researcher writes once the skeleton is
    laid out, a piece for each of its places in their order (2026-12-16: written before, 17 pieces for 5 places, and
    the host's pick of them kept to one topic and told a quiz's answer before its question)."""
    deps = ctx.deps
    clocked = BLOCKS   # a block draft's: how many places barely varies, so it can start
    if deps.lean and not clocked:
        return
    draft, minutes = tools._flag(args, "--save"), tools._flag(args, "--minutes")
    if not (draft and minutes and minutes.isdigit() and deps.loop is not None) or deps.content_for == draft:
        return
    if clocked and not (draft.endswith(".draft.txt") and tools.build_name(draft)):
        return   # the agent plans it: code reads the brief and the build's name from the draft's own
    model = getattr(ctx.model, "wrapped", ctx.model)
    deps.content_for = draft
    if clocked:
        deps.asks_job = asyncio.run_coroutine_threadsafe(planner.asks(deps, model, ctx.usage, draft), deps.loop)
    search = room_search(model)
    deps.content_job = asyncio.run_coroutine_threadsafe(
        blockwriter._tales(deps, model, ctx.usage, draft, search, int(minutes), *hosting.expected(int(minutes)),
                           deps.asks_job) if clocked else
        writers.stories(deps, model, ctx.usage, draft, int(minutes), search), deps.loop)


def _wait(deps: Deps, job: Future):
    """What `job` on the turn's loop gives; None when Stop or the turn's end cancelled it. This tool's thread waits,
    looking each second."""
    while True:
        try:
            return job.result(timeout=1)
        except Waiting:
            if job.done():   # it ended as the wait did, or its own timeout was raised
                return job.result()
            if _stopping(deps):
                job.cancel()
                return None
        except CancelledError:
            return None


def _stopping(deps: Deps) -> bool:
    return deps.ended.is_set() or (deps.cancel is not None and deps.cancel.is_set())


PLANNED = "Code planned the session from this brief and what they asked for, so there's nothing to plan or write.\n\n"


def _planned(ctx: RunContext[Deps], args: list[str]) -> ToolResult | None:
    """A block draft's session planned as its brief is saved (planner.py), then laid out, written and built as
    plan_workout would, all in the brief's own call: the agent never reads the brief. None when no plan came of it,
    and the agent plans from the brief."""
    deps, path = ctx.deps, tools._flag(args, "--save")
    if not (deps.lean and deps.asks_job is not None and deps.loop is not None and path and deps.content_for == path):
        return None
    model = getattr(ctx.model, "wrapped", ctx.model)

    async def work():
        return await planner.plan(deps, model, ctx.usage, path, await asyncio.wrap_future(deps.asks_job))
    n, got = _begin(deps, "Planning your workout", "plan_workout"), None
    try:
        job = deps.room_job = asyncio.run_coroutine_threadsafe(work(), deps.loop)
        got = _wait(deps, job)
    finally:
        _say(deps, "Planning your workout", "plan_workout", 0 if got else 1, n)
    if got is None:
        return tools._refuse("stopped") if _stopping(deps) else None
    skeleton, made = got
    coach, name = tools._flag(args, "--coach") or deps.brief_coach, tools.build_name(path)
    deps.balance_held = True   # the plan was read against what they asked for: it isn't held for its mix of sets too
    # not deps.planned: that puts a stub in the place of this call's result (stub_brief), which here is the script's
    full, _ = tools._mine(deps, path)
    written = _keep_log(ctx, path, tools.write_file(deps, path, skeleton), coach,
                        planner.log_fields(writers._read(full[:-len(".draft.txt")] + ".brief.md"), made))
    deps.phase = "draft"
    done = _chain(ctx, path, _then_build(ctx, path, written, name, coach), name, coach)
    return done.model_copy(update={"output": PLANNED + done.output})


LOG_WITH_SKELETON = ("The session's log is kept: the site logs it once the recording is made. Send no log-session "
                     "for it.")


def _keep_log(ctx: RunContext[Deps], path: object, written: ToolResult, coach: str | None,
              log: tools.LogFields | None) -> ToolResult:
    """Three writers only: the log's fields come with the skeleton's write, and code keeps the session log (the
    site runs it once the recording is made), so the agent spends no request on `log-session`."""
    deps = ctx.deps
    coach = coach or deps.brief_coach
    if log is None or deps.writers != "three" or written.code != 0 or not (isinstance(path, str) and coach):
        return written
    deps.pending_log = tools.log_argv(path, coach, log)
    return written.model_copy(update={"output": written.output + "\n" + LOG_WITH_SKELETON})


def _then_build(ctx: RunContext[Deps], path: object, written: ToolResult, name: str | None,
                coach: str | None) -> ToolResult:
    """A draft written with its build's name and coach is built at once, as `run build` would (its lint, then its
    price when clean): one round trip a fix, not two. The write's own line first, then the build's. A draft with
    segments still empty (a skeleton, or one written in passes) is linted only: its report is each segment's word
    budget and what's left to write."""
    if written.code != 0 or not written.build or not (isinstance(path, str) and path.endswith(".draft.txt")):
        return written
    # a draft written without them builds anyway, under its stem's name and the brief's coach: a write left
    # unbuilt is a round trip spent on `run build`
    name, coach = name or tools.build_name(path), coach or ctx.deps.brief_coach
    if not (name and coach):
        return written
    unfinished = written.unfinished > 0
    ctx.deps.skeleton = ("skeleton" if written.unfinished == written.segments else "partial") if unfinished else ""
    lean = ((["--retime"] if writers.RETIME else []) + ["--fill"] + (["--join"] if writers.JOIN else [])
            if ctx.deps.lean and not unfinished else [])
    built = run(ctx, ["build", path, name, "--coach", coach] + (["--lint-only"] if unfinished else []) + lean)
    output = built.output
    if written.unfinished == written.segments:   # a skeleton's budgets: what the writers write to
        ctx.deps.reports[path] = output
    if not unfinished:   # a full draft's "add about N words", scaled to what this writer delivers
        full, _ = tools._mine(ctx.deps, path)
        try:
            with open(full, encoding="utf-8") as f:
                output = tools.scale_ask(ctx.deps, path, output, tools._words(f.read()))
        except (OSError, TypeError):
            pass
    return built.model_copy(update={"output": written.output + "\n\n### build (exit " + str(built.code) + ")\n"
                                    + output})


@AGENT.tool(sequential=True)
def write_file(ctx: RunContext[Deps], path: str, content: str, build_name: str | None = None,
               coach: str | None = None, log: tools.LogFields | None = None) -> ToolResult:
    """Write (create or replace) a text file in the listener's folder, me/... only. For a draft, pass its build's
    name and coach too, and the build runs right after the write (its lint, then its price when clean), its
    result in this reply: no separate `run build`. A draft with no words yet is the skeleton: its result gives each
    segment's word budget."""
    skeleton = isinstance(path, str) and path.endswith(".draft.txt") and isinstance(content, str) \
        and tools.is_skeleton(content)
    result = _step(ctx.deps, _write_step(path, ctx.deps.lint_failed, skeleton), "write_file",
                   lambda: tools.write_file(ctx.deps, path, content))
    result = _keep_log(ctx, path, result, coach, log)
    if isinstance(path, str) and path.endswith(".draft.txt"):
        ctx.deps.phase = "draft"
    return _chain(ctx, path, _then_build(ctx, path, result, build_name, coach), build_name, coach)


@AGENT.tool(sequential=True)
def edit_segments(ctx: RunContext[Deps], path: str, edits: list[tools.SegmentEdit], build_name: str | None = None,
                  coach: str | None = None, log: tools.LogFields | None = None) -> ToolResult:
    """Replace segments of a draft, all in one call: each edit is a segment's place from 1 (the lint's # column)
    and the whole new segment, its `@@ <seconds> | <label>` line first. Every fix one lint names goes in one call,
    instead of writing the draft again. Pass the build's name and coach, and the build runs right after (its lint,
    then its price when clean), its result in this reply. With three writers, `log` is as `write_file`'s."""
    result = _step(ctx.deps, _write_step(path, ctx.deps.lint_failed), "edit_segments",
                   lambda: tools.edit_segments(ctx.deps, path, list(edits)))
    result = _keep_log(ctx, path, result, coach, log)
    ctx.deps.phase = "draft"
    if ctx.deps.stopped and result.code == 0:   # ready again by the time the fix is checked
        _warm_voice(ctx.deps, coach or ctx.deps.record_coach)
    return _chain(ctx, path, _then_build(ctx, path, result, build_name, coach), build_name, coach)


async def _lean(ctx: RunContext[Deps], tool):
    """plan_workout is offered only to a lean turn (writers.LEAN), whose words three writers write."""
    return tool if ctx.deps.lean and ctx.deps.writers == "three" else None


@AGENT.tool(sequential=True, prepare=_lean)
def plan_workout(ctx: RunContext[Deps], path: str, parts: list[tools.PlanPart], build_name: str | None = None,
                 coach: str | None = None, log: tools.LogFields | None = None) -> ToolResult:
    """Lay out the session from its plan, in code: the skeleton (the opening, each set with its counts, sides and
    story places, each rest its own segment, the close), its seconds settled to the request. `path` is the draft the
    brief was saved for; `parts` the session in order, each with its rounds and items (a movement by its menu id, its
    seconds or reps, its load, the rest after it). A clean skeleton goes straight on to the writers and the build, in
    this reply: its result is a line, the price or what's left to fix. Refused: a movement off the menu, or a plan too
    far from the request's length, saying what to change."""
    deps = ctx.deps
    laid = _step(deps, "Planning the script's timing", "plan_workout",
                 lambda: tools.plan_skeleton(deps, path, [p.model_dump() for p in parts]))
    if laid.code != 0 or laid.refused:
        return laid
    deps.planned = path   # the brief has done its work: later requests carry a stub in its place (stub_brief)
    result = _step(deps, _write_step(path, deps.lint_failed, True), "write_file",
                   lambda: tools.write_file(deps, path, laid.output))
    result = _keep_log(ctx, path, result, coach, log)
    deps.phase = "draft"
    return _chain(ctx, path, _then_build(ctx, path, result, build_name, coach), build_name, coach)


# what the listener sees while the writers work: the longest step in a turn, so they know they can step away
WRITING_STEP = "Writing your script: a few minutes, so feel free to step away"


async def _three_writers(ctx: RunContext[Deps], tool):
    """write_script is offered only to a turn whose words three writers write."""
    return tool if ctx.deps.writers == "three" else None


@AGENT.tool(sequential=True, prepare=_three_writers)
async def write_script(ctx: RunContext[Deps], path: str, build_name: str | None = None,
                       coach: str | None = None) -> ToolResult:
    """Fill a skeleton with the script's words: code's coaching sheets and a researcher's notes, then a host who writes
    every segment to its budget in the coach's voice, then the review; the draft builds right after (its
    lint, then its price when clean), its result and the draft in this reply. Only when the instructions name it."""
    deps = ctx.deps
    if deps.writers != "three":
        return tools._refuse("write the script's words yourself, with edit_segments, as the instructions say")
    if deps.stopped:
        return tools._refuse(tools.ONLY_REWORD)
    return await _fill(ctx, path, build_name, coach)


# what a skeleton's lint says when it's clean: its budgets are ready, and nothing in it needs fixing first
CLEAN_SKELETON = "A skeleton, no words yet"
# what the build's Balance section warns of a skeleton (repeats.story_balance): too few timed sets marked for a piece
BALANCE_WARNING = "timed set(s) for a piece"


def _chain(ctx: RunContext[Deps], path: object, result: ToolResult, name: str | None, coach: str | None) -> ToolResult:
    """A skeleton whose lint is clean, filled by the writers' room in the same call (0.58.0): the model request
    that only handed it to write_script is gone. write_script stays for a skeleton written before."""
    deps = ctx.deps
    if not (deps.writers == "three" and isinstance(path, str) and deps.loop is not None
            and CLEAN_SKELETON in result.output + result.error and path in deps.reports):
        return result
    if BALANCE_WARNING in result.output and not deps.balance_held:   # once: too few timed sets marked for a piece
        deps.balance_held = True
        writers.logline(deps, "skeleton held: too few timed sets marked for a piece")
        if deps.lean:
            return result.model_copy(update={"output": result.output + "\n\nThe writers haven't started: the "
                                             "Balance warning above says this plan makes a script of mostly "
                                             "instruction. Make the steady sets timed (seconds, not reps) in "
                                             "plan_workout again; or, where the day's heavy lifts need their counted "
                                             "sets, send the same plan again."})
        return result.model_copy(update={"output": result.output + "\n\nThe writers haven't started: the Balance "
                                         "warning above says this skeleton makes a script of mostly instruction. "
                                         "Make the steady sets timed and mark each for a piece in one edit_segments "
                                         "(with build_name and coach), which goes on to the writers; or, where the "
                                         "day's heavy lifts need their counted sets, send it again as it is."})
    writers.logline(deps, "skeleton clean: straight to the writers")
    _warm_voice(deps, coach or deps.brief_coach)
    if deps.auto_record and deps.clips is not None:   # it records as soon as it's written: the kept clips by then
        deps.clips.begin()
    job = deps.room_job = asyncio.run_coroutine_threadsafe(_fill(ctx, path, name, coach), deps.loop)
    tools.show_plan(deps, path)   # the workout's shape, in the chat while the room writes its words
    filled = _wait(deps, job)
    if filled is None:
        return tools._refuse("stopped")
    if filled.refused:   # the room couldn't start (no brief beside the draft, say): its reason, as write_script gives it
        return filled
    return with_writing(deps, filled.model_copy(update={
        "output": "The skeleton's lint was clean, so the writers filled it at once.\n\n" + filled.output}))


def _warm_voice(deps: Deps, coach: str | None) -> None:
    """The voice service loads the coach while the writers write (`coaches warm`), so the recording's first batch
    doesn't wait about 38 s for it (2026-11-30). In the background, and only once a turn, with once more for the fix
    after a recording that stopped (Fly had stopped the machine by then, 2026-12-22): a failure costs nothing, since the
    recording loads it anyway."""
    if not coach or deps.voice_warmed or deps.voiced != "phonon":   # only the voice service has anything to load
        return
    deps.voice_warmed = True
    plain = replace(deps, say=None)
    threading.Thread(target=lambda: tools.run(plain, ["coaches", "warm", coach]), daemon=True).start()


async def _fill(ctx: RunContext[Deps], path: str, build_name: str | None, coach: str | None) -> ToolResult:
    deps = ctx.deps
    # the room's researcher reads the feeds and searches the web, and its notes come back in the draft: from here on
    # the turn has read text strangers wrote (the health.md gate, tools._health_write)
    deps.untrusted = True
    n = _begin(deps, WRITING_STEP, "write_script")
    model = getattr(ctx.model, "wrapped", ctx.model)   # the turn's model, without the narration
    began = time.monotonic()
    try:
        draft, note = await writers.write(deps, model, ctx.usage, path, room_search(model), build_name, coach)
    except writers.NotReady as e:
        _say(deps, WRITING_STEP, "write_script", 0, n)
        return tools._refuse(str(e))
    except BaseException:
        _say(deps, WRITING_STEP, "write_script", 1, n)
        raise
    _say(deps, WRITING_STEP, "write_script", 0, n)
    writers.logline(deps, f"wrote the script {time.monotonic() - began:.1f}s")
    began = time.monotonic()
    written = await asyncio.to_thread(tools.write_file, deps, path, draft)
    deps.phase = "draft"
    built = await asyncio.to_thread(_then_build, ctx, path, written, build_name, coach)
    writers.logline(deps, f"build after the room exit {built.code} {time.monotonic() - began:.1f}s")
    full, _ = tools._mine(deps, path)
    try:
        with open(full, encoding="utf-8") as f:
            text = f.read()
    except (OSError, TypeError):
        text = draft
    if built.stopped:   # recorded without asking, and it stopped: _reword has said what's left, and shown it
        return built.model_copy(update={"output": note + "\n\n" + built.output})
    if deps.lean:   # a line, not the draft: the agent sees only what's left to fix, and those segments
        return built.model_copy(update={"output": lean_result(note, built, text)})
    return built.model_copy(update={"output": note + "\n\n### the draft, as written\n" + text + "\n\n" + built.output})


def lean_result(note: str, built: ToolResult, text: str) -> str:
    """The room's result as the lean harness hands it to the agent: priced, in a line; else the build's issues
    without its table, and only the segments they name, as written, for one edit_segments."""
    if built.code == 0:
        return note + "\n\nThe build passed it and priced it: the Record card shows the listener the plan and the price."
    named, report = writers.named_segments(built.output, text), writers.without_table(built.output)
    if tools.is_block_draft(text):   # its warnings are notes nobody is asked to act on
        report = "\n".join(line for line in report.split("\n") if not line.lstrip().startswith("warning:"))
    return (note + f"\n\n### the build (exit {built.code}): what's left\n" + report
            + ("\n\n### the segments it names, as written (the rest passed)\n" + writers.only_segments(text, named)
               if named else ""))


async def _for_later(ctx: RunContext[Deps], tool):
    """schedule_workout is offered only while the conversation holds a workout for later, before its own turn."""
    return tool if ctx.deps.later and not ctx.deps.scheduled_run else None


def _cost(deps: Deps, coach: str, chars: int) -> float | None:
    got = tools._plain_run(deps, ["get", "cost", "--coach", coach, "--chars", str(chars), "--json"])
    try:
        cost = json.loads(got.output)
    except ValueError:
        return None
    return float(cost.get("usd") or 0) + (float(cost.get("design_usd") or 0) if cost.get("pending_design") else 0)


def _sent_before(deps: Deps) -> bool:
    """Whether a script of this listener's has gone to the voice service already (`get web-builds`)."""
    got = tools._plain_run(deps, ["get", "web-builds", "--json"])
    try:
        return got.code == 0 and int(json.loads(got.output)["web_builds"]) > 0
    except (ValueError, KeyError, TypeError):
        return False


@AGENT.tool(sequential=True, prepare=_for_later)
def schedule_workout(ctx: RunContext[Deps], minutes: int, coach: str, plan: str = "") -> ToolResult:
    """For a workout the listener asked for at a later time, once the check-in has nothing left to ask: works out
    what it will cost with this coach, and the most it may, for the page's Schedule it button. `plan` is your reply
    to the listener, a sentence or two: the workout, where, the kit, each limit you'll work around (with its side), and
    anything you settled for them. The site adds the time and the button's line and ends your turn."""
    deps = ctx.deps

    def work() -> ToolResult:
        if not (isinstance(minutes, int) and 5 <= minutes <= 120 and isinstance(coach, str) and coach.strip()):
            return tools._refuse("give the workout's minutes (5 to 120) and the coach's name")
        planned = scheduling.estimate(minutes, coach)
        chars, cap = planned["chars"], planned["ceiling_chars"]
        if tools.hosted_coach(deps, coach)[1]:
            return tools._refuse(tools.hosted_coach(deps, coach)[1])
        usd, cap_usd = _cost(deps, coach, chars), _cost(deps, coach, cap)
        if usd is None or cap_usd is None:
            return tools._refuse(f"{coach} can't be priced here: pick a coach step 1 lists as able to speak here")
        deps.schedule = {**planned, "usd": round(usd, 2), "ceiling_usd": round(cap_usd, 2)}
        # before the first script goes to the voice, the closing is the model's: it says where the script goes
        deps.schedule_plan = plan.strip() if _sent_before(deps) else ""
        when = (deps.later or {}).get("local", "their time")
        return tools._result(0, (
            f"Ready to schedule for {when}, with {coach}: it takes {minutes} of the listener's minutes when it's "
            "recorded. The page now shows the listener a Schedule it button with that, below your reply. End "
            "your turn: the plan in one line and the time, and that Schedule it starts the writing fifteen "
            "minutes before. Don't say what it costs (the button shows it), and run nothing else."))
    return _step(deps, "Working out what it costs", "schedule_workout", work)


@AGENT.tool(sequential=True)
def list_files(ctx: RunContext[Deps], path: str = "me/") -> ToolResult:
    """List the files under a folder of the listener's, me/ by default."""
    text = WRAPPING_UP if ctx.deps.phase == "recorded" else "Looking through your files"
    return _step(ctx.deps, text, "list_files", lambda: tools.list_files(ctx.deps, path))


# Step 1 of the skill, run by the worker before the first model request, all at once: the model gets the
# same results in the listener's first message, without a round trip for each.
FIRST_RUNS = (["check"], ["content", "plan", "--minutes", "25"], ["get", "coach"], ["coaches", "list", "--json"],
              ["get", "web-builds"], ["get", "limits"])
MINUTES = re.compile(r"\b(\d{1,3})[- ]?(?:minutes?|mins?)\b", re.IGNORECASE)


def first_runs(line: str | None) -> list[list[str]]:
    """Step 1's commands, the rests' plan sized to the length the request names (25 when it names none)."""
    found = MINUTES.search(line or "")
    minutes = found.group(1) if found and 0 < int(found.group(1)) <= 180 else "25"
    return [["content", "plan", "--minutes", minutes] if a[:2] == ["content", "plan"] else list(a) for a in FIRST_RUNS]
SETUP_FIRST = ("This listener isn't set up yet: before the workout, the setup skill's quick start asks what to call "
               "them, their experience, and any injuries or limits, then today's check-in. One question a reply, "
               "as the instructions say: ask the first now, and write each answer as it comes, before the brief runs.")


def _coaches(r: ToolResult) -> ToolResult:
    """`coaches list --json` as the coaches that can speak here, and those that would with a key: the model is
    given the fact, not asked to filter. The raw result when it can't be read."""
    try:
        found = json.loads(r.output)["coaches"]
        speak = [c for c in found if c.get("speaks_here")]
        keyless = [c for c in found if c.get("kind") == "web" and not c.get("speaks_here")]
    except (ValueError, KeyError, TypeError):
        return r

    def name(c: dict) -> str:
        return c["name"] + (" (the default)" if c.get("default") else "") \
            + (" (made the first time it's used)" if c.get("pending") else "")
    lines = ["Coaches who can speak here (offer only these): "
             + ("; ".join(name(c) for c in speak) if speak else "none yet") + "."]
    if keyless:
        lines.append("Not here without a key (never offer these by name; say \"add a key in Settings for more "
                     "voices\" instead): " + ", ".join(f"{c['name']} ({c.get('service_name')})" for c in keyless) + ".")
    return ToolResult(code=r.code, output="\n".join(lines))
def _hosted_listing(deps: Deps, r: ToolResult) -> ToolResult:
    """`coaches list --json` as the site's coaches alone (hosted.coaches), kept for the turn's own checks
    (tools.hosted_coach). The raw result when it can't be read."""
    try:
        rows = tools.hosted.coaches(json.loads(r.output)["coaches"], deps.voiced)
    except (ValueError, KeyError, TypeError):
        return r
    deps.hosted_rows = rows
    return ToolResult(code=r.code, output=json.dumps({"coaches": rows}))


def _picked(deps: Deps, listed: ToolResult) -> str | None:
    """The name of the coach chosen on the page, while it can speak here and no workout logged on a later day
    used another (as the page's first screen shows it); None otherwise."""
    if deps.picked is None:
        return None
    slug, day = deps.picked
    try:
        found = json.loads(listed.output)["coaches"]
        coach = next((c for c in found if isinstance(c, dict) and c.get("slug") == slug and c.get("speaks_here")
                      and isinstance(c.get("name"), str)), None)
        if coach is None:
            return None
        with open(os.path.join(deps.home, "log.md"), encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    except (ValueError, KeyError, TypeError, OSError):
        return None
    from .. import start   # the engine's modules, imported only when a turn needs them
    return coach["name"] if start.chosen_holds(coach, day, start.logged(deps.engine_root, text)) else None


FIRST_READS = ("me/profile.md", "me/training.md", "me/health.md", "me/log.md", "me/content.md", "me/settings.toml")


def _block(title: str, r: ToolResult) -> str:
    body = (r.output + ("\n" + r.error if r.error else "")).strip() or "(nothing)"
    return f"### {title} (exit {r.code})\n````\n{body}\n````"


COACH_FIRST = ("This listener isn't set up yet, and asked about their coach. Do only that, now: coaches are chosen on "
               "the Coaches page, so point them there in a line (or, if they named one that can speak here, use it). "
               "No setup questions and no workout check-in this turn.")
TASK_FIRST = ("This listener isn't set up yet, and asked for one thing. Do only that, now, as the instructions' One "
              "request, one job says: no setup questions and no workout check-in this turn, and only the questions "
              "that one job needs, one a reply. When it's done, say in a line that a few quick questions will set "
              "them up when they want a first workout.")


PREFETCH_AT_ONCE = 3   # step one's engine commands running at once in a worker, across its turns (0.77.0)
_prefetching = threading.BoundedSemaphore(PREFETCH_AT_ONCE)


def _capped(deps: Deps, args: list[str]) -> ToolResult:
    """tools.run within the worker's cap on step one's engine commands."""
    with _prefetching:
        return tools.run(deps, args)


BRIEF_STUB = ("(The brief was here. The plan is laid out from it, so it isn't sent again; if a change to the "
              "plan needs it, read it: {path}.)")


def stub_brief(ctx: RunContext[Deps], messages: list) -> list:
    """Lean only: once a plan is laid out, the brief's result (the longest in the turn) is a line in every request
    after, pointing to its file, so the requests that fix and price the script don't carry it again."""
    planned = ctx.deps.planned
    if not planned:
        return messages
    briefs = {p.tool_call_id for m in messages if isinstance(m, ModelResponse) for p in m.parts
              if isinstance(p, ToolCallPart) and p.tool_name == "run" and isinstance(p.args_as_dict().get("args"), list)
              and (p.args_as_dict()["args"][:1] == ["brief"] or p.args_as_dict()["args"][:2] == ["./harmonicfitness", "brief"])}
    if not briefs:
        return messages
    stub = ToolResult(code=0, output=BRIEF_STUB.format(path=planned[:-len(".draft.txt")] + ".brief.md"))
    out = []
    for m in messages:
        if isinstance(m, ModelRequest) and any(isinstance(p, ToolReturnPart) and p.tool_call_id in briefs
                                               for p in m.parts):
            m = replace(m, parts=[replace(p, content=stub) if isinstance(p, ToolReturnPart)
                                  and p.tool_call_id in briefs else p for p in m.parts])
        out.append(m)
    return out


def lean_step1(results: list) -> list:
    """Lean only, a set-up listener's workout: step 1 without what the writers read for themselves: the content plan
    as its topics (the researcher reads the rest), and the log as its last five sessions and its feedback."""
    out = []
    for title, r in results:
        if r.code == 0 and title.startswith("./harmonicfitness content plan"):
            r = r.model_copy(update={"output": topics_due(r.output)})
        elif r.code == 0 and title == "read me/log.md":
            r = r.model_copy(update={"output": recent_log(r.output)})
        out.append((title, r))
    return out


def topics_due(plan: str) -> str:
    """The content plan's opening line, how many timed sets its stories need, and its topics due, the rest left to
    the researcher. The count is what the skeleton's check holds the plan to (repeats.story_balance): left out of
    here, the agent planned without it and was sent back to plan again (1.5 cents, 2026-12-22)."""
    lines = plan.split("\n")
    head = next((x for x in lines if x.startswith("The session touches")), "").split(". Pick ")[0]
    due, keep = [], False
    for x in lines:
        if x.startswith("## "):
            keep = x.startswith("## Topics due")
        elif keep and x.startswith("- "):
            due.append(x[2:].split(":")[0].split(" (")[0].strip())
    pieces = re.search(r"^In the work: about (\d+) pieces", plan, re.MULTILINE)
    sets = (f"Plan at least {pieces.group(1)} working sets as timed ones (`seconds`, forty or more), each with a story "
            "told during it: a plan with fewer, the rest counted, is sent back to plan again. " if pieces else "")
    return ((head + ". " if head else "") + sets + "Topics due: " + "; ".join(due)
            + ". (The writers read the rest of the content plan themselves.)")


def recent_log(text: str) -> str:
    """log.md with only its last five sessions, and its feedback whole."""
    m = re.search(r"^## Sessions\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not m:
        return text
    sessions = [x for x in m.group(1).split("\n") if x.startswith("- ")]
    kept = "\n".join(sessions[-5:])
    older = len(sessions) - 5
    return (text[:m.start(1)] + (f"({older} older sessions not shown)\n" if older > 0 else "") + kept + "\n\n"
            + text[m.end(1):]).replace("\n\n\n", "\n\n")


def prefetch(deps: Deps, line: str | None = None) -> str:
    """Step 1's commands and reads, run at once; returned as text for the first message. A listener not set up
    yet gets the setup questions only with a workout (or when they ask to be set up): a coach, or any one job
    (their equipment, an injury, their interests), is done on its own first."""
    if writers.LEAN and deps.writers == "three":
        deps.lean = True
    plain = replace(deps, say=None, feeds=None)
    fresh = deps.setup and needs_setup(deps.home)
    want = intent(line)
    first_text = (COACH_FIRST if want == "coach" else TASK_FIRST if want == "task" else SETUP_FIRST) if fresh else ""
    label = ("Looking at your coaches" if fresh and want == "coach" else "Getting you set up"
             if fresh and want in ("setup", "workout") else "Reading your profile"
             if want == "task" else "Reading your profile and today's limits")   # limits only matter to a workout
    step = _begin(deps, label, "prefetch")
    commands = first_runs(line)
    with ThreadPoolExecutor(max_workers=len(commands) + len(FIRST_READS)) as pool:
        runs = [pool.submit(_capped, plain, a) for a in commands]
        sheet = f"me/workouts/research/daily/{deps.today}.md"   # a research sheet a computer wrote today
        extra = (sheet,) if deps.today and os.path.isfile(os.path.join(deps.home, "workouts", "research", "daily",
                                                                       f"{deps.today}.md")) else ()
        reads = [pool.submit(tools.read_file, plain, p) for p in FIRST_READS + extra]
        if extra:
            deps.untrusted = True   # a research sheet quotes the pages it came from
        results = [(f"./harmonicfitness {' '.join(a)}", f.result()) for a, f in zip(commands, runs)]
        results += [(f"read {p}", f.result()) for p, f in zip(FIRST_READS + extra, reads)]
    # only the site's coaches speak here, each ready whatever the listing says of a key
    results[3] = (results[3][0], _hosted_listing(deps, results[3][1]))
    picked = _picked(deps, results[3][1])
    results[3] = ("./harmonicfitness coaches list", _coaches(results[3][1]))
    coach = results[2][1]
    name = None
    if coach.code == 0 and coach.output.strip():
        name = coach.output.strip().splitlines()[0].strip()
    if picked and picked != name:
        results.append(("the coach they chose on the page", ToolResult(code=0, output=(
            f"{picked}: the listener chose this coach in the page's Settings or its sentence. Use {picked} for "
            f"this workout unless they name another; `get coach` above is only the coach used last."))))
        name = picked
    if deps.hosted_rows:
        here = tools.hosted.find(deps.hosted_rows, name)
        if here is None:   # the coach used last is no longer on the site, or there is none yet: the site's default
            name = tools.hosted.default(deps.hosted_rows)["name"]
            results.append(("the coach for this workout", ToolResult(code=0, output=(
                f"{name}: use this coach unless the listener names another of the coaches above. `get coach` "
                "above names one that doesn't speak on this site."))))
        elif here["name"] != name and tools.hosted.successor(name):   # retired: the site moved them to its match
            results.append(("the coach for this workout", ToolResult(code=0, output=(
                f"{here['name']}: use this coach unless the listener names another of the coaches above. `get coach` "
                f"above names {name}, who no longer speaks on this site; {here['name']} took over from them."))))
            name = here["name"]
        else:
            name = here["name"]
        deps.hosted_coach = name
    if name:
        results.append((f"./harmonicfitness get route --coach \"{name}\"",
                        _capped(plain, ["get", "route", "--coach", name])))
    results.append(("today's workout folders (a new workout's stem takes -2, -3 when one is taken)",
                    ToolResult(code=0, output=_todays_folders(deps))))
    # every turn of a set-up listener, not only one read as a workout: "a workout with my hotel kit" reads as a task
    # (it names the kit), and its whole content plan, 11,000 tokens, went with each of the turn's requests (2026-12-19)
    if deps.lean and not fresh:
        results = lean_step1(results)
    _say(deps, label, "prefetch", 0, step)
    first = first_text + "\n\n" if first_text else ""
    return (first + "Step 1 is done: these are its results, run as this turn began. Don't run or read them again "
            "this turn.\n\n" + "\n\n".join(_block(t, r) for t, r in results))


def _todays_folders(deps: Deps) -> str:
    """The workout folders already made today (me/workouts/<today>-...), so the model needn't list them."""
    try:
        names = sorted(n for n in os.listdir(os.path.join(deps.home, "workouts"))
                       if n.startswith(f"{deps.today}-") and os.path.isdir(os.path.join(deps.home, "workouts", n)))
    except OSError:
        names = []
    return "\n".join(f"me/workouts/{n}/" for n in names) or "none yet today"


def start_feeds(deps: Deps, pool: ThreadPoolExecutor) -> Future:
    """`feeds` in the background, so today's research is ready when the script needs it."""
    return pool.submit(tools._plain_run, replace(deps, say=None, feeds=None), ["feeds"])


NOT_OPEN = "not_open"            # TurnError.reason: an answer to a question (this agent asks in the chat)
TIMED_OUT = "timed_out"          # TurnError.reason: the turn ran past TURN_SECONDS and was cancelled
STOPPED = "stopped"              # TurnError.reason: the listener pressed Stop


class TurnError(Exception):
    def __init__(self, message: str, reason: str):
        super().__init__(message)
        self.reason = reason


@dataclass
class TurnOutcome:
    history_json: str
    reply: str | None
    usage: dict
    question: dict | None = None   # always None: questions are asked in the chat
    plan: dict | None = None
    stem: str | None = None


def _usable(history):
    """The history to go on with, or None when it ends on a tool call left without a result (a conversation
    from before this agent, stopped on a question): the chat lines stay, the model starts fresh."""
    called, returned = set(), set()
    for m in history:
        for p in m.parts:
            if isinstance(p, ToolCallPart):
                called.add(p.tool_call_id)
            elif isinstance(p, ToolReturnPart):
                returned.add(p.tool_call_id)
    return history if called <= returned else None


# Past this many characters of saved history, earlier turns' long tool results are shortened (0.76.0)
HISTORY_MOST = 400_000
LONG_RESULT = 2_000   # a tool result longer than this, from an earlier turn, is what gets shortened
LEFT_OUT = "(an earlier result of {n:,} characters, left out to keep the conversation short: run it again if needed)"


def compact(messages: list, earlier: int) -> list:
    """The history as it is saved (0.76.0). Every request's instructions are dropped: each run sends its own, and
    kept they were the whole instructions again for every model request, a megabyte or two a workout. Once the rest
    passes HISTORY_MOST characters, the long tool results of turns before this one (messages[:earlier]) are
    shortened to a line saying so; this turn's are kept whole, and every call keeps its result, so the history
    stays one a model can go on from."""
    out = [replace(m, instructions=None) if isinstance(m, ModelRequest) and m.instructions else m
           for m in messages]
    if len(ModelMessagesTypeAdapter.dump_json(out)) <= HISTORY_MOST:
        return out

    def shorter(m):
        if not isinstance(m, ModelRequest):
            return m
        parts = [replace(p, content=LEFT_OUT.format(n=len(text)))
                 if isinstance(p, ToolReturnPart) and len(text := str(p.content)) > LONG_RESULT else p
                 for p in m.parts]
        return replace(m, parts=parts)
    return [shorter(m) for m in out[:earlier]] + out[earlier:]


# what the saved history holds in place of the listener's kit photos (0.83.0): looked at, never kept
PHOTOS_LEFT_OUT = "[{n} photo{s} of their kit, looked at in that turn and not kept]"


def without_photos(messages: list) -> list:
    """The messages with every image the listener sent replaced by a line saying it was there: the history is
    saved, exported (`pull`) and sent again with each later turn, and a photo is never kept."""
    def plain(part):
        if not (isinstance(part, UserPromptPart) and not isinstance(part.content, str)):
            return part
        images = [c for c in part.content if isinstance(c, BinaryContent)]
        if not images:
            return part
        kept = [c for c in part.content if not isinstance(c, BinaryContent)]
        n = len(images)
        return replace(part, content=kept + [PHOTOS_LEFT_OUT.format(n=n, s="" if n == 1 else "s")])
    return [replace(m, parts=[plain(p) for p in m.parts]) if isinstance(m, ModelRequest) else m for m in messages]


def with_photos(prompt: str, kit) -> str | list:
    """The listener's line as the model reads it: with their kit photos after it, when it carried any."""
    if not kit:
        return prompt
    n = len(kit)
    lead = (f"\n\n(The listener added {n} photo{'' if n == 1 else 's'} of where they train: read the kit from "
            "them as the setup skill's Kits from photos says.)")
    return [prompt + lead] + [BinaryContent(data=body, media_type="image/jpeg") for body in kit]


LISTENER_SAYS = "The listener says:\n\n"   # before their line, where files were read for them first


def native_tools(model) -> list:
    """The writer's web search, where its model supports it; none for a model that doesn't (a test's own)."""
    try:
        supported = model.supported_native_tools()
    except (AttributeError, NotImplementedError):
        return []
    return [SEARCH] if WebSearchTool in supported else []


def room_search(model) -> list:
    """The researcher's web search, held to writers.SEARCHES a request however the draft was planned (OpenRouter holds
    Muse Ember to it: 3 of the 7 it asked for, 2026-12-29)."""
    return [NativeTool(replace(t, max_uses=writers.SEARCHES)) for t in native_tools(model)]


def listener_lines(prompt: str | None, history=None) -> list[str]:
    """What the listener typed, this turn's line last: a saved message less the clock and the files run_turn put
    before it, whose words would read as theirs."""
    said = [part.content for m in history or () for part in getattr(m, "parts", ())
            if type(part).__name__ == "UserPromptPart" and isinstance(part.content, str)]
    said = [re.sub(r"\ANow: [^\n]*\n\n", "", text).rsplit(LISTENER_SAYS, 1)[-1] for text in said]
    return [*said, prompt or ""]


def earlier_draft(history) -> str | None:
    """The draft a brief was last saved for earlier in the conversation."""
    found = None
    for m in history or ():
        for part in getattr(m, "parts", ()):
            if type(part).__name__ == "ToolCallPart" and part.tool_name == "run":
                try:
                    args = part.args_as_dict().get("args")
                except ValueError:
                    continue
                if isinstance(args, list) and "brief" in args[:2]:
                    found = tools._flag([str(x) for x in args], "--save") or found
    return found


def what_they_asked(lines: list[str]) -> str:
    """The request and what they've said since, for those who plan, research and write: the first line that asks for a
    workout, or the first of all, then the last three. Each is cut, never the whole, so the newest is always there."""
    said = [" ".join(x.split()) for x in lines if x and x.strip()]
    if not said:
        return ""
    first = next((i for i, x in enumerate(said) if intent(x) == "workout"), 0)
    kept = [first, *(i for i in range(max(first + 1, len(said) - 3), len(said)))]
    return " / ".join(said[i][:400 if i == first else 240] for i in kept)


def planner_search(deps: Deps, model, lines: list[str]) -> list:
    """The agent's own web search for a turn. None in a lean workout turn: the researcher searches for its stories,
    and OpenRouter ignores the cache mark on a Gemini request that carries web search, so each request paid full
    price for the instructions (measured 2026-12-25). Setup, topics and "Lately I enjoyed..." look things up, so a
    conversation with any of them keeps it, as does one that never asked for a workout."""
    if deps.topics:
        return []
    looks_up = deps.setup or any(TOPIC_WORDS.search(t) or ENJOYED.search(t) for t in lines)
    workout = deps.drafted or deps.scheduled_run or any(t.strip() and intent(t) == "workout" for t in lines)
    if deps.lean and workout and not looks_up:
        return []
    return native_tools(model)


CLOSING = "Your script is written and checked. Press Record when you're ready."
CLOSING_AGAIN = ("The recording stopped partway, so I've fixed the script where it did. Press Record again to finish "
                 "it.")
CLOSING_ALLOWANCE = ("Your script is written and checked, but today's allowance is used up, so it waits for your "
                     "Record.")
CLOSING_OVER = ("Your script is written and checked, but it came out longer than planned, so it waits for your "
                "Record.")
CLOSING_MINUTES = ("Your script is written and checked, but you don't have the minutes to record it. Add minutes in "
                   "Settings, then press Record.")


def closed(deps: Deps) -> bool:
    """Three writers only: the script is priced, nothing was recorded this turn, and the session's log is kept (or
    already logged), so nothing is left for the model to do: the turn ends in code, the Record card showing the plan
    and the price, and the request that would only say so is never sent."""
    offer = deps.offer
    return (deps.writers == "three" and deps.phase == "priced" and bool(offer) and not deps.recorded
            and (bool(offer.get("log")) or deps.logged == offer.get("draft")))


def recorded_done(deps: Deps) -> bool:
    """Three writers only: the workout was recorded this turn (an MP3 made) and the site logged it, with nothing
    refused, and it isn't a new listener's first workout (its quick start's closing is the model's to write): the
    turn ends in code on recorded_reply. The request it saves read the whole turn again, cold after the render, for
    a line (an empty one, 2026-12-19: $0.023)."""
    return (deps.writers == "three" and bool(deps.recorded) and deps.record_code in tools.MADE_MP3
            and deps.logged == deps.recorded and not deps.log_trouble and not quick_setup(deps.home))


def scheduled(deps: Deps, messages: list, request: ModelRequest) -> str | None:
    """The reply a check-in for later ends on, once schedule_workout has priced the plan: the plan in the agent's own
    line, then the button's. None when the model still has something to say or read, and writes the closing itself:
    it gave no plan, said something beside the call, or called another tool with it; or the listener is new (the quick
    start's closing) or has recorded nothing yet (the privacy line). The request it saves only said the plan again
    (2.5 seconds of the check-in's wait, 2026-12-25)."""
    if not deps.schedule or not deps.schedule_plan or deps.scheduled_run or quick_setup(deps.home):
        return None
    answer = next((m for m in reversed(messages) if isinstance(m, ModelResponse)), None)
    if answer is None or any(isinstance(p, TextPart) and p.content.strip() for p in answer.parts):
        return None
    if [getattr(p, "tool_name", None) for p in request.parts if isinstance(p, ToolReturnPart)] != ["schedule_workout"] \
            or len(request.parts) != 1 or getattr(request.parts[0].content, "code", 1) != 0:
        return None
    return f"{deps.schedule_plan}\n\n{turns.press_schedule((deps.later or {}).get('local', 'your time'))}"


def pressed_record(deps: Deps) -> list[str] | None:
    """The build a Record press approved, as the agent would send it (three writers only): the turn runs it in code
    (record_in_code), with no model request to repeat a command the offer already holds whole. None when the
    approval lacks a part of it, and the model runs the turn as before."""
    ok = deps.approved or {}
    if deps.writers != "three" or not all(isinstance(ok.get(k), str) and ok.get(k) for k in ("draft", "name", "coach")):
        return None
    return ["build", ok["draft"], ok["name"], "--coach", ok["coach"]]


RECORD_CALL = "record-press"   # the tool call id the history gives a recording run in code


async def record_in_code(deps: Deps, prompt: str, args: list[str]) -> list:
    """The Record press's turn as the model would have made it, up to the recording's result: the listener's line,
    the build called, and what it returned. The request that only called the build read the whole conversation
    again, cold minutes after the price (about two cents, and seconds before recording began); the model now hears
    from this turn only when something is left to explain (recorded_done says it isn't)."""
    from types import SimpleNamespace
    result = await asyncio.to_thread(run, SimpleNamespace(deps=deps), args)
    return [ModelRequest(parts=[UserPromptPart(content=prompt)]),
            ModelResponse(parts=[ToolCallPart("run", {"args": args}, tool_call_id=RECORD_CALL)]),
            ModelRequest(parts=[ToolReturnPart("run", result, tool_call_id=RECORD_CALL)])]


def quick_setup(home: str) -> bool:
    """Whether the listener's setup is still the quick start's (settings.toml's setup = "quick")."""
    try:
        with open(os.path.join(home, "settings.toml"), "rb") as f:
            return tomllib.load(f).get("setup") == "quick"
    except (OSError, tomllib.TOMLDecodeError):
        return False


def recorded_reply(deps: Deps) -> str:
    """The line a recorded turn ends on: the plan's table where no Record card showed it, then that it's ready, with
    the coach."""
    coach = deps.record_coach or deps.hosted_coach
    by = f" with {coach}" if coach else ""
    line = (f"Your workout{by} is recorded and ready for your time." if deps.scheduled_run
            else f"Your workout{by} is ready: play it below.")
    if deps.record_code == OFF_PLAN:
        line += " It came out a little off its planned length."
    return (deps.record_table + "\n\n" if deps.record_table else "") + line


def closing_reply(deps: Deps) -> str:
    """The coach's line a turn closed in code ends on."""
    if recorded_done(deps):
        return recorded_reply(deps)
    offer = deps.offer or {}
    over = deps.ceiling is not None and int(offer.get("chars") or 0) > deps.ceiling
    if over:
        return CLOSING_OVER
    if deps.minutes_refused:
        return CLOSING_MINUTES
    if deps.allowance_refused:
        return CLOSING_ALLOWANCE
    return CLOSING_AGAIN if deps.stopped else CLOSING


def carry_log(deps: Deps, offer: dict | None, record: bool) -> None:
    """A turn that starts on a conversation's open offer keeps that offer's log: a revision (edit_segments) sends no
    `log`, and the new price copies `pending_log` onto its offer only for the same draft (tools' price checks
    `--draft`), so the session is still logged at Record. The Record turn has its own: the approved offer's."""
    if not record and offer and offer.get("log"):
        deps.pending_log = list(offer["log"])


def _run_loop(coro):
    """`coro` run on a loop of its own, as asyncio.run does, except at the end: what's still running (the
    researcher, a room) is cancelled and settles, but the threads it started its engine commands in aren't joined
    (asyncio.run waits on them, up to an engine command's whole timeout): the turn replies at once and they finish
    on their own."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        try:
            left = asyncio.all_tasks(loop)
            for task in left:
                task.cancel()
            if left:
                loop.run_until_complete(asyncio.gather(*left, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
        finally:
            loop.close()   # its default executor shut down without waiting


def run_turn(model, deps: Deps, history_json: str | None, prompt: str | None,
             answer: tuple[str, dict] | None = None, context: str | None = None, kit=()) -> TurnOutcome:
    """One run of the agent on the user's line, after `context` (prefetch's text) when given, with `kit`, the
    photos it carried (JPEG bytes), which the saved history never holds.
    UsageLimitExceeded and provider errors propagate; the caller decides what they mean."""
    if answer is not None or not prompt:
        raise TurnError("this coach asks its questions in the chat; send a message", NOT_OPEN)
    history = None
    if history_json:
        try:
            history = _usable(ModelMessagesTypeAdapter.validate_json(history_json))
        except ValueError:
            history = None
    if writers.LEAN and deps.writers == "three":
        deps.lean = True
    deps.photos = bool(kit)
    deps.wants = wants(deps, prompt, history)
    deps.drafted = any(type(part).__name__ == "ToolCallPart" and part.tool_name in DRAFTING
                       for m in history or () for part in getattr(m, "parts", ()))
    deps.earlier = earlier_draft(history) if BLOCKS else None   # code plans in the brief's own call, so that's its sign
    deps.drafted = deps.drafted or deps.earlier is not None
    asked = listener_lines(prompt, history)
    deps.asked = what_they_asked(([deps.requested] if deps.requested else []) + (asked[:-1] if deps.scheduled_run else asked))
    search = planner_search(deps, model, asked)
    if context:
        prompt = f"{context}\n\n---\n\n{LISTENER_SAYS}{prompt}"
    prompt = f"{clock(deps)}\n\n{prompt}"
    token = CancellationToken()
    deadline = [time.monotonic() + TURN_SECONDS]
    expired = threading.Event()

    def extend(seconds: float) -> None:   # a recording's limit can run past TURN_SECONDS: the clock waits for it
        deadline[0] = max(deadline[0], time.monotonic() + seconds)
    deps.extend_turn = extend
    done = threading.Event()

    def watch() -> None:   # Stop cancels the run, and so does the clock; the watch ends with the turn
        while not done.is_set():
            # Stop wakes the watch at once; the clock is looked at between
            if (deps.cancel.wait(0.1) if deps.cancel is not None else done.wait(0.1)) and deps.cancel is not None:
                token.cancel()
                return
            if time.monotonic() > deadline[0]:
                expired.set()
                token.cancel()
                if deps.cancel is not None:   # an engine command still running ends too, and stops sending
                    deps.cancel.set()
                return
    threading.Thread(target=watch, daemon=True).start()

    async def go():   # the run, node by node: before each model request, a turn with nothing left closes in code
        asked, history_now, said = [], history, prompt
        pressed = pressed_record(deps) if not kit else None
        if pressed is not None:   # Record: the approved build, run in code
            asked = await record_in_code(deps, prompt, pressed)
            if recorded_done(deps):
                reply = closing_reply(deps)
                ending = asked + [ModelResponse(parts=[TextPart(reply)])]
                return (history or []) + ending, reply, RunUsage(), ending
            history_now, said = (history or []) + asked, None   # the model explains what went wrong, from here
        async with AGENT.iter(with_photos(said, kit) if said is not None else None, model=Narrated(model, deps),
                              deps=deps, message_history=history_now, instructions=instructions(deps),
                              usage_limits=LIMITS, cancellation_token=token,
                              capabilities=[NativeTool(t) for t in search]
                              + ([ProcessHistory(stub_brief)] if deps.lean else [])) as run:
            node = run.next_node
            while not Agent.is_end_node(node):   # the run's end: the model's reply is in
                if Agent.is_model_request_node(node) and (closed(deps) or recorded_done(deps)):
                    # the request it would send holds the tools' results (the price among them): kept, and
                    # answered by the coach's closing line, so the history goes on from a finished turn
                    reply = closing_reply(deps)
                    ending = ([node.request] if node.request.parts else []) + [ModelResponse(parts=[TextPart(reply)])]
                    return run.all_messages() + ending, reply, run.usage, asked + run.new_messages()
                reply = scheduled(deps, run.all_messages(), node.request) if Agent.is_model_request_node(node) else None
                if reply is not None:
                    ending = [node.request, ModelResponse(parts=[TextPart(reply)])]
                    return run.all_messages() + ending, reply, run.usage, asked + run.new_messages()
                node = await run.next(node)
            return run.all_messages(), run.result.output, run.usage, asked + run.new_messages()
    try:
        messages, reply, u, new = _run_loop(go())
    except RunCancelled:
        if not expired.is_set() and deps.cancel is not None and deps.cancel.is_set():
            raise TurnError("stopped", STOPPED) from None
        raise TurnError("the turn ran too long", TIMED_OUT) from None
    finally:
        done.set()
        deps.extend_turn = None
        deps.ended.set()
        if deps.content_job is not None:   # a personal content writer the turn never waited for stops with it
            deps.content_job.cancel()
        if deps.asks_job is not None:   # as does a block draft's checklist
            deps.asks_job.cancel()
        if deps.room_job is not None:   # and so does a writers' room a clean skeleton started
            deps.room_job.cancel()
    searches = sum(isinstance(p, NativeToolCallPart) for m in new for p in m.parts) + deps.room_searches
    usage = {"requests": u.requests, "tool_calls": u.tool_calls, "input_tokens": u.input_tokens,
             "output_tokens": u.output_tokens, "searches": searches}
    kept = compact(without_photos(messages), len(history or ()))
    return TurnOutcome(history_json=ModelMessagesTypeAdapter.dump_json(kept).decode("utf-8"), reply=reply,
                       usage=usage)
