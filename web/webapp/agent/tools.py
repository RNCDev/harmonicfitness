"""The agent's tools, as in Claude Code: run a `./harmonicfitness` command, read a file, write a file, list
files. Paths are written as the skills write them: `me/...` is the user's own folder (this job's temporary
copy of it), and `knowledge/`, `.claude/skills/` and `coaches/` are the engine's, read-only. Nothing else
is reachable. Keys reach the engine only through engine.run's extra_env; `me/.env` is never read or written.

The engine's own checks (the brief's menu, the build's gate) keep a workout safe; these tools only keep
the agent inside the user's folder and away from what this web client can't do yet."""
import hashlib
import json
import os
import re
import threading
import tomllib
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from webapp import engine, folder, hosted, log, minutes

from .drafttext import (  # noqa: F401 - reached as tools.<name> across the agent and its tests
    _adds_up, _clips, _contract_words, _go_note, _request_seconds, _retime, _split_line, _split_note, _words,
    add_missing_go, BODIES, CLAUSE_FINAL, CONTRACT, contract, EDIT_MAX, empty_segments, GO, hold_clock,
    is_block_draft, is_skeleton,
    LABEL, long_rests, LONGEST_REST, MARK, NEGATIVE, NOT_BUILT, REPS, REST_LABEL, SECONDS, segments_of,
    SENTENCE_END, SETTLE, settle_clock, split_long, SPLIT_OVER, SPLIT_TO, WORD)

LIMIT = 120_000         # what a tool's output or a read may hand the model, in characters (a full brief is ~87,000)
WRITE_LIMIT = 200_000   # the most a write may hold, in characters
LIST_LIMIT = 500        # files a listing names
CUT = "[cut]"
TIMEOUT = 300           # seconds for one engine command; the engine's cold start can be slow
# The least a full build gets: the voice service's cold start (about 38 s) and every batch of a short workout (a ten-minute
# one speaks about five minutes, some 100 s of machine time), with room for one batch dropped twice (2 x voiceclient.TIMEOUT
# and its RETRY_WAIT, about 485 s) and the lint, assembly and encode around them, so the engine itself says the service
# isn't answering and notes what it spent, before this limit kills it
BUILD_TIMEOUT = 900
RECORD_SHARE = 1.0      # a recording may take up to the workout's own length: thirty minutes for a thirty-minute one
TURN_FINISH = 120       # seconds the turn keeps past its recording's limit, to keep the MP3 and end

ENGINE_READ = ("knowledge/", ".claude/skills/", "coaches/")

# The commands the agent may run, and for some, the only subcommands. Everything else (setup, keys init,
# migrate, backup, models, cache) isn't part of this web client yet. `coaches make` designs a stock web
# coach's voice in the listener's account (about a cent), as setup's quick start does. Coaches are chosen here,
# never made (since 0.46.2): no `audition` or `keep`; `forget-audition` stays, to close one opened before.
COMMANDS = {"brief", "build", "check", "content", "coaches", "coverage", "feeds", "get", "help", "interests", "keys",
            "log-session", "movements", "topics", "workouts", "youtube"}
SUBCOMMANDS = {"coaches": {None, "list", "last", "measured", "make", "forget-audition", "archive", "warm"},
               "keys": {None}}
MADE_MP3 = (0, 2)   # the build's exits that made an MP3 (2: its total ran a little off plan)
RECORDED_NOTE = ("Recorded: the MP3 is saved and shows in the chat by itself. This workout is final: don't lint, "
                 "rewrite or build it again. Log the session as the skill says, then end your turn in one line.")
AFTER_RECORDING = ("this workout is already recorded and final for this turn: don't lint, rewrite or build it "
                   "again. Log the session, then end your turn; a new recording needs a new price and the "
                   "listener's Record, next turn.")
# After a recording stopped on its script (a line that lost its cue word in every take, say), the rest is kept: a
# reworded line records in seconds, where a new plan and script took eight minutes and $0.14 (2026-12-22).
ONLY_REWORD = ("the recording stopped partway and everything it didn't name is kept, so this turn only fixes that: "
               "reword what it named with edit_segments (with build_name and coach), which checks the script and goes "
               "on to the recording. No new brief, plan or script. If it can't be fixed, end your turn and say so in "
               "a line.")
SLOW = {("coaches", "make"), ("coaches", "audition"), ("coaches", "keep")}   # a service designs or saves a voice


@dataclass
class Deps:
    engine_root: str
    home: str
    keys: dict[str, str] = field(repr=False)
    today: str
    now: str
    # tells the listener what the coach is doing, as it happens: (step text, tool name, exit code, step id).
    # A step is said twice under one id: with code None when its tool starts, then with the tool's exit code.
    # A thinking step (the model working between tools) is said with think=True: shown while it runs, then dropped.
    say: Callable[..., None] | None = field(default=None, repr=False)
    # `feeds`, started in the background as the turn began: `run feeds` waits for it instead of running again
    feeds: Future | None = field(default=None, repr=False)
    cancel: threading.Event | None = field(default=None, repr=False)   # the listener's Stop
    auditions: int = 0               # auditions run this turn: one, since each is paid for and heard first
    approved: dict | None = None     # the recording the listener approved this turn (the offer, as made)
    chars_left: int | None = None    # what today's allowance has left, in characters
    offer: dict | None = None        # set when a build was priced and waits for the listener's approval
    setup: bool = False              # the setup skill comes with the workout skill this turn
    coach: bool = False              # the coach skill comes too: a coach is being made, or an audition is open
    coach_done: bool = False         # a candidate was kept or the audition closed: the next turn needs no skill
    steps: int = 0                   # the last step id said this turn
    lint_failed: bool = False        # the last check of the script failed: the next draft is a fix, not a first go
    # a skeleton's Balance warning was handed back once this turn: the next clean skeleton goes to the writers as it
    # is, so a day whose heavy work needs its counted sets is never held twice (0.82.0)
    balance_held: bool = False
    # the draft just written is a "skeleton" (no words yet) or "partial" (segments still empty): its build is a
    # lint, whose report is the word budgets; "" otherwise
    skeleton: str = ""
    # each skeleton written this turn, by its draft's path: its segments as (seconds, label), the clock the full
    # draft is held to
    skeletons: dict[str, list] = field(default_factory=dict)
    phase: str = ""                  # what the turn last did (THINK in agent): names what the model is thinking about
    picked: tuple[str, str] | None = None   # the coach chosen on the page (Settings or the sentence): (slug, day)
    recorded: str | None = None      # the draft recorded this turn: the approval is spent, and that workout is final
    # the draft whose recording stopped partway this turn (RENDER_STOPPED), until it's recorded: from then on the turn
    # only rewords it (ONLY_REWORD), and only `fixable`, the segments the recording and the checks since have named
    # (None: any, when one named none, or the total is off and the words to cut may be anywhere)
    stopped: str | None = None
    fixable: set[int] | None = field(default_factory=set)
    # what the recording ended on, for the line a turn closed in code ends with (agent.recorded_reply): the build's
    # exit, the coach, and the plan's table where no Record card showed it (recorded without asking, or on time)
    record_code: int | None = None
    record_coach: str | None = None
    record_table: str = ""
    log_trouble: bool = False        # the site's log after the recording was refused: the model fixes it
    # Logging, done by the site once the recording is made (agent.log_after): the room's stories for content log
    # ({"draft", "items"}), a log-session the agent ran before its draft was built (its argv, kept to run then),
    # and the draft the site logged this turn
    told: dict | None = None
    pending_log: list | None = None
    logged: str | None = None
    topics: bool = False             # a topics job (topics add): no workout skill, no web search, no feeds
    photos: bool = False             # this turn carries kit photos
    # what this turn needs beyond a workout (agent.WANTS, set as the turn starts): its instructions carry those
    # passages and no others; all of them until it's set
    wants: frozenset = frozenset({"setup", "topics", "enjoyed", "later", "photos"})
    allowance_refused: bool = False   # Record without asking was asked for, and today's allowance refused it
    auto_record: bool = False        # Settings' Record without asking: a clean price records at once
    # reserves characters from today's allowance (and commits), as the Record button does; whether it fit
    reserve: Callable[[int], bool] | None = field(default=None, repr=False)
    # the last clean lint: (draft, coach, the draft's sha256, characters it sends), so pricing the same text
    # with the same coach needn't lint it again
    linted: tuple | None = None
    # saves what the recording made (the coach, the MP3, the clips) at once, so a later stop can't lose it
    checkpoint: Callable[[], None] | None = field(default=None, repr=False)
    # the listener's kept clips (clipcache.Kept): begun once a recording is coming, whole before it starts; None in tests
    clips: object = field(default=None, repr=False)
    # the turn's clock: gives it at least this many seconds more from now, for a recording's whole limit
    extend_turn: Callable[[float], None] | None = field(default=None, repr=False)
    # the coach the turn's `brief` was run for: a draft written without its build's coach builds with this one
    brief_coach: str | None = None
    # what the listener typed for this workout, for the host of a block draft: how hard, how they are, what they said hello with
    asked: str = ""
    # each draft's last "add about N words" as shown to the writer, and its words then: (shown, words), so the
    # next ask is scaled by how much of that one the writer delivered
    asks: dict[str, tuple[int, int]] = field(default_factory=dict)
    # who writes the script's words: "three" (the writers' room: a researcher, code's coaching sheets (a trainer with writers.ONE_WRITER off), a host and a review, `write_script`; the
    # site's way since 0.51.0, which the worker sets from settings.writers) or "one" (this agent, in passes; HARMONICFITNESS_WRITERS=one)
    writers: str = "one"
    lean: bool = False   # the lean harness (writers.LEAN): plan_workout, code's quiet, a line back from the room
    planned: str | None = None   # lean: the draft a plan was laid out for; the brief's result is stubbed from then
    drafted: bool = False   # the conversation before this turn made or changed a draft (agent.needs_writing)
    # each skeleton's last lint report, by its draft's path: the word budgets the writers write to
    reports: dict[str, str] = field(default_factory=dict)
    # the personal content writer, started as the brief runs (three writers): its future, and the draft it writes for
    content_job: object = field(default=None, repr=False)
    content_for: str | None = None
    requested: str = ""   # the request the site took itself from the first screen (webapp.frompage), before any turn
    earlier: str | None = None   # the draft an earlier turn of the conversation planned (agent.earlier_draft)
    # what they asked for as a checklist, a future of planner.asks, which a block draft's plan and its research both read
    asks_job: object = field(default=None, repr=False)
    # a workout for later (0.60.0): the conversation's plan for it (conversations.Conversation.later), what
    # schedule_workout worked out for "Schedule it", whether this is the turn that writes it, and the characters
    # the listener's "Schedule it" approved
    later: dict | None = None
    schedule: dict | None = None
    schedule_plan: str = ""   # the plan in a line, as schedule_workout was given it: the turn's reply (agent.scheduled)
    scheduled_run: bool = False
    # the turn has read text strangers wrote (a web search, a feed, a fetched page, the research folder): from then on
    # no limit in health.md may be loosened this turn (0.76.0), so a page can't talk the agent out of one
    untrusted: bool = False
    ceiling: int | None = None
    # the researcher's conversation, for a top-up once the skeleton has more places than it wrote for
    research_history: object = field(default=None, repr=False)
    # makes a writer's own model from its id (writers.MODELS), on the site's key and counted in the job's cost
    # (the worker sets it); None where every writer writes with the turn's model
    model_for: Callable[[str], object] | None = field(default=None, repr=False)
    loop: object = field(default=None, repr=False)   # the turn's event loop, which the personal content writer runs on
    # the web searches the writers' room ran this turn (the researcher's): the turn's usage counts them with its own
    room_searches: int = 0
    # a line for the worker's log about the writers' room (each writer's and lint's time, never what it read or
    # wrote); None in tests
    log: Callable[[str], None] | None = field(default=None, repr=False)
    # the writers' room started by a clean skeleton (agent._chain): its future, cancelled when the turn ends
    room_job: object = field(default=None, repr=False)
    voice_warmed: bool = False   # `coaches warm` sent this turn (agent._warm_voice), or since a recording stopped
    places: int | None = None    # the skeleton's places for a piece, once the writers know them (writers.write)
    ended: threading.Event = field(default_factory=threading.Event, repr=False)   # set as the turn's run ends
    # a job event other than a step, for the chat (the skeleton's plan while the writers' room fills it): (stage,
    # **fields); None in tests
    event: Callable[..., None] | None = field(default=None, repr=False)
    # the site's own key writes and speaks (webapp.hosted), a recording costs the listener minutes, and only the
    # site's coaches speak. `hosted_rows` is their listing, read once a turn; `hosted_coach` the one a brief is run
    # for when it names none; `minutes_refused`: Record without asking found too few minutes
    hosted_rows: list | None = None
    hosted_coach: str | None = None
    # the voice the site speaks with (config.Settings.voice, hosted.VOICES), or "": no workout can be recorded, so none
    # is written
    voiced: str = "phonon"
    minutes_refused: bool = False


class ToolResult(BaseModel):
    code: int
    output: str = ""
    error: str = ""
    # the site refused the call itself (a command or path it won't run): the model's to fix, not the
    # listener's to see as a failed step. Never sent to the model.
    refused: bool = Field(default=False, exclude=True)
    # a recording that stopped partway (RENDER_STOPPED): a line to reword (agent._reword). Never sent to the model.
    stopped: bool = Field(default=False, exclude=True)
    # a draft just written is built right after, unless its seconds don't add up to the request (the write says
    # what to fix first). Never sent to the model.
    build: bool = Field(default=True, exclude=True)
    # a draft just written: its segments, and how many hold no words yet (all of them: a skeleton). Until every
    # segment has words the build is a lint, whose report is the budgets. Never sent to the model.
    segments: int = Field(default=0, exclude=True)
    unfinished: int = Field(default=0, exclude=True)


def _cut(text: str, limit: int = LIMIT) -> str:
    return text if len(text) <= limit else text[:limit] + CUT


def _result(code: int, output: str = "", error: str = "") -> ToolResult:
    return ToolResult(code=code, output=_cut(output), error=_cut(error, 20_000))


def _refuse(message: str) -> ToolResult:
    r = _result(64, error=message)
    r.refused = True
    return r


def _inside(base: str, rel: str) -> str | None:
    """`rel` under `base` as an absolute path, or None when it escapes (.., an absolute path, a symlink out)."""
    if not rel or rel.startswith("/") or "\\" in rel or "\x00" in rel or ".." in rel.split("/"):
        return None
    full = os.path.realpath(os.path.join(base, rel))
    root = os.path.realpath(base)
    return full if full == root or full.startswith(root + os.sep) else None


def _mine(deps: Deps, path: str) -> tuple[str | None, str]:
    """A `me/...` path as (absolute path, path inside the folder), or (None, why not)."""
    if path in ("me", "me/"):
        return os.path.realpath(deps.home), ""
    if not path.startswith("me/"):
        return None, "write paths as the skills do: me/... for the listener's folder"
    rel = path[3:].rstrip("/")
    full = _inside(deps.home, rel)
    if full is None:
        return None, "that path leaves the listener's folder"
    if rel == ".env" or rel.endswith("/.env") or rel.startswith(".env"):
        return None, "me/.env is never read or written: keys are entered in Settings"
    return full, rel


def _arg(deps: Deps, value: str) -> str | None:
    """One argument for the engine: a `me/...` path becomes the folder's own path; any other path is refused."""
    if not isinstance(value, str) or "\x00" in value or "\n" in value:
        return None
    flag, eq, rest = value.partition("=") if value.startswith("--") and "=" in value else ("", "", value)
    if rest.startswith("me/") or rest == "me":
        full, _ = _mine(deps, rest)
        if full is None:
            return None
        rest = full
    elif rest.startswith("/") or ".." in rest.split("/"):
        return None
    return f"{flag}{eq}{rest}" if eq else rest


HOSTED_ONLY = ("this site runs on minutes, with its own ready-made coaches: there are no keys here and no coach to "
               "make. Never mention a key; for another voice, point the listener to the Coaches page")


def hosted_rows(deps: Deps) -> list[dict]:
    """The site's coaches (hosted.coaches of the engine's listing), read once a turn; none when the listing
    can't be read, which is asked again next time."""
    if deps.hosted_rows is None:
        r = engine.run(deps.engine_root, deps.home, ["coaches", "list", "--json"], extra_env=deps.keys,
                       timeout=TIMEOUT, cancel=deps.cancel)
        try:
            found = json.loads(r.stdout)["coaches"] if r.code == 0 else None
        except (ValueError, KeyError, TypeError):
            found = None
        if not isinstance(found, list):
            return []
        deps.hosted_rows = hosted.coaches(found, deps.voiced)
    return deps.hosted_rows


def hosted_coach(deps: Deps, name: str | None) -> tuple[str | None, str]:
    """(The coach to use, "") or (None, why this one can't be). With no name it's this turn's
    coach, else the site's default (hosted.DEFAULT). A listing that can't be read refuses nothing: the price's own
    check (in _record) is what keeps another voice from recording."""
    rows = hosted_rows(deps)
    if not rows:
        return name, ""
    if not name:
        return deps.hosted_coach or hosted.default(rows)["name"], ""
    found = hosted.find(rows, name)
    if found is None:
        return None, (f"{name} doesn't speak on this site. The coaches here: " + ", ".join(c["name"] for c in rows)
                      + ". Use one of them; the listener picks on the Coaches page.")
    return found["name"], ""


def run(deps: Deps, args: list[str]) -> ToolResult:
    if not (isinstance(args, list) and args and all(isinstance(a, str) for a in args) and len(args) <= 60):
        return _refuse("args must be a list of strings, the command first: [\"brief\", \"--goal\", ...]")
    if args[0] == "./harmonicfitness":
        args = args[1:]
    command = args[0] if args else ""
    if command not in COMMANDS:
        return _refuse(f"{command or 'nothing'} isn't available here; the commands are {', '.join(sorted(COMMANDS))}")
    if command in FETCHERS:
        deps.untrusted = True   # what it prints was written by strangers
    sub = args[1] if len(args) > 1 and not args[1].startswith("-") else None
    if command == "coaches" and sub in ("audition", "keep"):
        return _refuse("coaches are chosen on this site, not made: point the listener to the Coaches page "
                       "(beside Logs, at the top); a coach of their own is made with HarmonicFitness on their own "
                       "computer")
    if command in SUBCOMMANDS and sub not in SUBCOMMANDS[command]:
        return _refuse(f"{command} {sub} isn't available in the web client yet")
    if command == "keys" or (command, sub) == ("coaches", "make"):
        return _refuse(HOSTED_ONLY)
    if command in ("brief", "build") and not deps.voiced:   # nothing could record it: no workout is written
        return _refuse(hosted.UNAVAILABLE)
    if command in ("brief", "build"):
        named = _flag(args, "--coach")
        coach, why = hosted_coach(deps, named)
        if why:
            return _refuse(why)
        if coach and not named:   # the engine's own default may be a coach that doesn't speak here
            args = args + ["--coach", coach]
    if command == "build" and deps.recorded:
        return _refuse(AFTER_RECORDING)
    if command == "brief" and deps.recorded:
        return _refuse(AFTER_RECORDING)
    if command == "brief" and deps.stopped:
        return _refuse(ONLY_REWORD)
    if command == "build" and any(a in ("--follow", "--clips-only", "--verbose") for a in args):
        return _refuse("--follow, --clips-only and --verbose aren't for the web client: run the build itself")
    if (command, sub) == ("coaches", "audition"):
        if "--play" in args:
            return _refuse("--play isn't for the web client: the candidates play in the chat by themselves")
        if deps.auditions:
            return _refuse("one audition a turn: let the listener hear these candidates first, then audition "
                           "again next turn if none is right")
    if command == "feeds":
        got = None
        if deps.feeds is not None:
            try:
                got = deps.feeds.result(timeout=TIMEOUT)
            except Exception:  # noqa: BLE001 - the background run failed or hung: run it here instead
                got = None
        if got is None:
            got = _plain_run(deps, ["feeds"] + [a for a in args[1:] if a == "--refresh"])
        return _with_sheet(deps, got)
    argv = []
    for a in args:
        mapped = _arg(deps, a)
        if mapped is None:
            return _refuse(f"{a!r}: paths must be me/... inside the listener's folder")
        argv.append(mapped)
    if command == "brief" and deps.later and not deps.scheduled_run:
        return _refuse(f"this workout is for {deps.later.get('local', 'later')}: finish the check-in, then call "
                       "schedule_workout and end your turn with the plan in a line. The brief, the research and the "
                       "script come fifteen minutes before, so the news, the weather and the menu are fresh.")
    if command == "brief" and _flag(args, "--coach"):
        deps.brief_coach = _flag(args, "--coach")
    if command == "build" and "--lint-only" not in args:
        return _record(deps, args, argv)
    if command == "build":   # a lint: remembered when clean, for the price that follows
        deps.linted = None
        r = engine.run(deps.engine_root, deps.home, argv, extra_env=deps.keys, timeout=TIMEOUT, cancel=deps.cancel)
        if r.code == 0 and len(argv) > 1:
            deps.linted = (args[1], _flag(args, "--coach"), _digest(argv[1]), _sends(r.stdout + r.stderr))
        return _result(r.code, *(_mine_text(deps, t) for t in (r.stdout, r.stderr)))
    slow = (command, sub) in SLOW
    if (command, sub) == ("coaches", "audition"):
        deps.auditions += 1   # counted when sent: a failed audition may still have paid for a design
    r = engine.run(deps.engine_root, deps.home, argv, extra_env=_keys(deps, argv), timeout=BUILD_TIMEOUT if slow else TIMEOUT,
                   cancel=deps.cancel)
    if command == "coaches" and sub in ("keep", "forget-audition") and r.code == 0:
        deps.coach_done = True
    home = os.path.realpath(deps.home)
    # the engine prints the folder's real path; the agent knows it as me/
    return _result(r.code, r.stdout.replace(home, "me").replace(deps.home, "me"),
                   r.stderr.replace(home, "me").replace(deps.home, "me"))


# The commands that fetch web pages, at addresses the listener or the model gave: they never need a voice key, so
# none is in their environment (0.76.0).
FETCHERS = frozenset({"feeds", "topics", "youtube", "content"})


def _keys(deps: Deps, argv: list[str]) -> dict:
    """The keys for an engine command's environment (the site's own): none for a command that fetches pages, which keeps
    only the listener's clock (TZ), for today's date."""
    if argv and argv[0] in FETCHERS:
        return {k: v for k, v in deps.keys.items() if k == "TZ"}
    return deps.keys


def _plain_run(deps: Deps, argv: list[str]) -> ToolResult:
    r = engine.run(deps.engine_root, deps.home, argv, extra_env=_keys(deps, argv), timeout=TIMEOUT, cancel=deps.cancel)
    return _result(r.code, _mine_text(deps, r.stdout), _mine_text(deps, r.stderr))


def _with_sheet(deps: Deps, got: ToolResult) -> ToolResult:
    """`feeds` prints only the weather; here its sheet comes with it, so reading it isn't another round trip."""
    if got.code != 0 or not deps.today:
        return got
    sheet = os.path.join(deps.home, "workouts", "research", "daily", f"{deps.today}-feeds.md")
    try:
        with open(sheet, encoding="utf-8") as f:
            text = f.read(LIMIT)
    except OSError:
        return got
    return got.model_copy(update={"output": got.output + f"\n\n### the feeds sheet (me/workouts/research/daily/"
                                  f"{deps.today}-feeds.md; already read: don't read it again)\n" + text})


def _read(full: str) -> ToolResult:
    try:
        with open(full, encoding="utf-8") as f:
            return _result(0, f.read(LIMIT + 1))
    except FileNotFoundError:
        return _result(1, error="no such file")
    except IsADirectoryError:
        return _result(1, error="that's a folder: use list_files")
    except (OSError, UnicodeDecodeError):
        return _result(1, error="that file can't be read as text")


def read_file(deps: Deps, path: str) -> ToolResult:
    if not isinstance(path, str):
        return _refuse("path must be a string")
    if path.startswith("me/"):
        full, why = _mine(deps, path)
        if full is not None and why.startswith(RESEARCH):
            deps.untrusted = True   # research notes quote the pages they came from
        return _refuse(why) if full is None else _read(full)
    if path.startswith(ENGINE_READ):
        full = _inside(deps.engine_root, path)
        if full is None or not any(full.startswith(os.path.realpath(os.path.join(deps.engine_root, p)))
                                   for p in ENGINE_READ):
            return _refuse("that path leaves the engine's knowledge")
        return _read(full)
    return _refuse(f"readable: me/... and the engine's {', '.join(ENGINE_READ)}")


def write_file(deps: Deps, path: str, content: str) -> ToolResult:
    if not (isinstance(path, str) and isinstance(content, str)):
        return _refuse("path and content must be strings")
    full, rel = _mine(deps, path)
    if full is None:
        return _refuse(rel)
    if not rel:
        return _refuse("give a file's path: me/...")
    if folder.skipped(rel):
        return _refuse("that kind of file isn't kept here")
    if folder.COACH_SAMPLE.fullmatch(rel):
        return _refuse("a coach's sample is the engine's: it's made when the coach is kept")
    if rel.startswith(folder.AUDITIONS) and "/" in rel[len(folder.AUDITIONS):]:
        return _refuse("an audition's own files are the engine's: write only the narrative, "
                       "me/coaches/.auditions/<slug>.md")
    if len(content) > WRITE_LIMIT:
        return _refuse(f"too long: at most {WRITE_LIMIT} characters")
    if deps.recorded and rel.endswith(".draft.txt"):
        return _refuse(AFTER_RECORDING)
    if deps.stopped and rel.endswith(".draft.txt"):
        return _refuse(ONLY_REWORD)
    if rel == "health.md":
        refused = _health_write(deps, full, content)
        if refused:
            return _refuse(refused)
    split = 0
    went = 0
    note = ""
    if rel.endswith(".draft.txt"):
        content, split = split_long(content)
        content, _ = contract(content)
        if is_skeleton(content):
            if deps.writers == "three":
                content, went = add_missing_go(content)
            content, note = settle_clock(content, _request_seconds(full))
            note += long_rests(content) + _go_note(went)
            deps.skeletons[rel] = segments_of(content)
        else:
            content, note = hold_clock(content, deps.skeletons.get(rel), _request_seconds(full))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    tmp = full + ".tmp-write"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
    os.replace(tmp, full)
    if rel.endswith(".draft.txt"):   # the request's length is the brief's: check them against it before linting
        out = _result(0, f"wrote {path} ({len(content)} characters): {_adds_up(content)}.{_split_note(split)}{note}")
        out.build = not note.startswith(NOT_BUILT)
        out.segments, out.unfinished = empty_segments(content)
        return out
    return _result(0, f"wrote {path} ({len(content)} characters)")


RESEARCH = "workouts/research/"
STRICTER = {"delicate": 1, "off-limits": 2}
FRONT = re.compile(r"\A\ufeff?\+\+\+\s*\n(.*?)\n\+\+\+", re.DOTALL)
NOT_HERE = ("health.md isn't changed on a scheduled workout's turn: the listener isn't here to say so. Write today's "
            "workout within the limits as they stand, and mention what to change in your last line.")
NOT_AFTER_PAGES = ("that would loosen a limit ({what}) after this turn read web pages or feeds, which never decide "
                   "a limit. Keep the limits as they are this turn, and ask the listener to say it in their own words "
                   "in their next message, where the check-in can change it.")


def _in_force(text: str) -> dict | None:
    """{(area, side): level} of health.md's [[limits]] rows still in force, or None when its settings can't be read."""
    m = FRONT.match(text)
    try:
        data = tomllib.loads(m.group(1)) if m else None
    except tomllib.TOMLDecodeError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("limits", []), list):
        return None
    return {(r.get("area"), r.get("side", "both")): r.get("level") for r in data.get("limits", [])
            if isinstance(r, dict) and "cleared" not in r}


def _clinician(text: str) -> set[str]:
    """The lines under health.md's ## Clinician rules, each as written."""
    part = text.split("\n## Clinician rules", 1)
    if len(part) < 2:
        return set()
    body = part[1].split("\n## ", 1)[0]
    return {line.strip() for line in body.splitlines()[1:] if line.strip()}


def loosened(old: str, new: str) -> str | None:
    """What a new health.md loosens against the old one, in a few words, or None: a limit in force gone (removed or
    cleared), one eased from off-limits to delicate, a clinician's rule dropped, or the settings no longer readable
    (which would drop every limit)."""
    before, after = _in_force(old), _in_force(new)
    if before is None:
        return None   # the old file's own problem; the screen and check say so
    if after is None:
        return "health.md's settings couldn't be read"
    for (area, side), level in sorted(before.items(), key=str):
        if (area, side) not in after:
            return f"the {side} {area} limit lifted"
        if STRICTER.get(after[(area, side)], 0) < STRICTER.get(level, 0):
            return f"the {side} {area} limit eased to {after[(area, side)]}"
    gone = _clinician(old) - _clinician(new)
    if gone:
        return "a clinician's rule dropped"
    return None


def _health_write(deps: Deps, full: str, content: str) -> str | None:
    """Why this write to health.md is refused, or None: never on a scheduled turn, and no loosening once the turn has
    read text strangers wrote. A tightening (a new limit, a stricter level) always goes through."""
    if deps.scheduled_run:
        return NOT_HERE
    try:
        with open(full, encoding="utf-8") as f:
            old = f.read()
    except OSError:
        return None
    what = loosened(old, content)
    if what and deps.untrusted:
        return NOT_AFTER_PAGES.format(what=what)
    return None


SEGMENT = re.compile(r"^@@\s*\d+\s*\|")   # a draft's segment marker, as tools/draft.py reads it


class SegmentEdit(BaseModel):
    number: int = Field(description="the segment's place in the draft, from 1: the lint's # column")
    text: str = Field(description="the whole new segment, its own @@ <seconds> | <label> line first")


class PlanItem(BaseModel):
    movement: str = Field(description="the movement's id on the brief's menu")
    seconds: int | None = Field(default=None, ge=5, le=3600, description="a timed set's work in whole seconds (a side, for a one-sided "
                                                          "movement)")
    reps: int | None = Field(default=None, ge=1, le=100, description="a counted set's reps (a side, for a one-sided movement)")
    load: str = Field(default="", description="its load as the plan has it: '20 lb pair', 'light band', 'bodyweight'")
    rest: int = Field(default=0, ge=0, le=600, description="the rest after it, in seconds (0 for none)")


class PlanPart(BaseModel):
    name: str = Field(description="the part's name: 'Warm-up', 'Circuit', 'Strength', 'Cool-down'")
    rounds: int = Field(default=1, ge=1, le=50, description="how many times its items run through")
    rest_after: int = Field(default=0, ge=0, le=600, description="the rest after each round but the last, in seconds, in place "
                                                   "of the last item's own")
    transition: int = Field(default=0, ge=0, le=600, description="seconds before the part to change kit or place (0 for none)")
    # offered only where a plan is laid out as blocks (tools/skeleton.py): elsewhere the planner's tool is unchanged
    fixed: (bool if os.environ.get("HARMONICFITNESS_BLOCKS") == "1" else SkipJsonSchema[bool]) = Field(
        default=False, description="true when this part's rests are the method's own dose, kept exactly as planned; "
                                   "each item then needs its rest written, 5 seconds or more")
    items: list[PlanItem]


# a plan's length refusal (tools/skeleton.py's _settle): the seconds it's off, and what's left once settled
OFF_BY = re.compile(r"\bthe plan comes to \d+ seconds, (\d+) (over|short of) the request's \d+: "
                    r"(?:add|take away) between (\d+) and ")


def _off_by(kind: str, said: str) -> str:
    """How far off a plan refused for its length was, for the log: numbers alone, never the refusal's words."""
    m = OFF_BY.search(said) if kind in ("TooLong", "TooShort") else None
    return f", {m.group(1)} s {'over' if m.group(2) == 'over' else 'short'}, {m.group(3)} s once settled" if m else ""


def plan_skeleton(deps: Deps, path: str, parts: list[dict]) -> ToolResult:
    """The skeleton the engine lays out from a plan (`skeleton`), for the draft at `path`; its refusal as it says it
    (a movement off the menu, a plan too far from the request's length). The worker's log gets the refusal's kind,
    and for its length the seconds (_off_by), never its words: a movement off the menu can say what a listener's body won't do."""
    import tempfile
    full, rel = _mine(deps, path) if isinstance(path, str) else (None, "give the draft's path: me/workouts/...")
    if full is None:
        return _refuse(rel)
    if not rel.endswith(".draft.txt"):
        return _refuse("give the draft's path, as the brief's --save named it: me/workouts/<stem>/<stem>.draft.txt")
    if deps.recorded:
        return _refuse(AFTER_RECORDING)
    if deps.stopped:
        return _refuse(ONLY_REWORD)
    with tempfile.TemporaryDirectory(prefix="hf-plan-") as tmp:
        plan = os.path.join(tmp, "plan.json")
        with open(plan, "w", encoding="utf-8") as f:
            json.dump({"parts": parts}, f)
        argv = ["skeleton", full, "--plan", plan]
        r = engine.run(deps.engine_root, deps.home, argv, extra_env={**_keys(deps, argv), **engine.KINDS},
                       timeout=TIMEOUT, cancel=deps.cancel)
    said, kind = engine.split_kind(r.stderr)
    if r.code != 0 and deps.log is not None:
        deps.log(f"plan refused: {kind}{_off_by(kind, said)}" if kind else f"plan failed: exit {r.code}")
    return _result(r.code, _mine_text(deps, r.stdout), _mine_text(deps, said))


def block_words(deps: Deps, path: str, coach: str) -> list[dict]:
    """A block draft's blocks as the engine reads them (`skeleton --json`), each with its `least`, `most` and
    `closing` words at `coach`'s pace. ValueError, with the engine's reason, when it can't."""
    full, rel = _mine(deps, path)
    if full is None:
        raise ValueError(rel)
    argv = ["skeleton", full, "--json", "--coach", coach]
    r = engine.run(deps.engine_root, deps.home, argv, extra_env={**_keys(deps, argv), **engine.KINDS},
                   timeout=TIMEOUT, cancel=deps.cancel)
    if r.code != 0:
        raise ValueError(_mine_text(deps, engine.split_kind(r.stderr)[0]).strip() or f"skeleton: exit {r.code}")
    return json.loads(r.stdout)["blocks"]


class LogFields(BaseModel):
    """What log-session takes, carried on the skeleton's write so the site logs the session once it's recorded."""
    format: str = Field(description="the session method, as log-session's --format takes it")
    topics: str = Field(description="the content plan's topics")
    loads: str = Field(description="'<movement> = <load and tempo>; ...', as the plan has them, with the reps aimed for: "
                                   "the next session moves up from these")


def log_argv(path: str, coach: str, fields: LogFields) -> list[str]:
    """The log-session the agent would have sent: the engine takes each value as given, so nothing is quoted."""
    return ["log-session", "--draft", path, "--coach", coach, "--format", fields.format,
            "--topics", fields.topics, "--loads", fields.loads]



# A writer asked to "add about 600 words" re-emits the segments with a third of that (16 to 47 percent in 0.50.2's
# loop), so a draft fifteen percent short took three to five fixes. The site scales the build's ask by what this
# writer delivered on its last one (twice, the first time), so one fix lands.
ASK = re.compile(r"To land on plan, add about (\d+) words in one edit:[^\n]*")
FIRST_ASK = 2.0
MOST_ASK = 3.0
NUMBER = re.compile(r"(about |\+)(\d+)")


def scale_ask(deps: Deps, path: str, output: str, words: int) -> str:
    """The build's output with its "To land on plan, add about N words" ask scaled to this writer, and the ask as
    shown remembered for the next build of `path`; a build that asks nothing forgets it."""
    found = ASK.search(output)
    if not found:
        deps.asks.pop(path, None)
        return output
    factor = FIRST_ASK
    if path in deps.asks:   # the last ask as shown, and what the writer added for it
        shown, before = deps.asks[path]
        delivered = words - before
        factor = min(MOST_ASK, max(1.0, shown / delivered)) if delivered > 0 else MOST_ASK
    line = NUMBER.sub(lambda m: (m.group(1) or "") + str(round(int(m.group(2)) * factor)), found.group(0))
    deps.asks[path] = (round(int(found.group(1)) * factor), words)
    return output[:found.start()] + line + output[found.end():]


STEM = re.compile(r"(\d{4}-\d{2}-\d{2})-([a-z]+(?:-[a-z]+)*)-(\d+)(?:-\d+)?\.draft\.txt$")   # "full-body" too


def build_name(path: str) -> str | None:
    """A draft's build name from its stem, as the skill names one: "Workout 2026-11-01 Strength 30 min"."""
    found = STEM.search(path)
    return f"Workout {found.group(1)} {found.group(2).capitalize()} {found.group(3)} min" if found else None


def edit_segments(deps: Deps, path: str, edits: list) -> ToolResult:
    """Replace segments of a draft in one go, each by its place from 1 (the lint's # column) with the whole new
    segment, `@@` line first: every fix one lint names, in one call. All or nothing: nothing is written when any
    edit can't apply."""
    if not isinstance(path, str) or not path.endswith(".draft.txt"):
        return _refuse("edit_segments edits a draft (me/workouts/<stem>/<stem>.draft.txt); use write_file otherwise")
    if not isinstance(edits, list) or not edits or len(edits) > EDIT_MAX:
        return _refuse(f"edits must be a list of 1 to {EDIT_MAX} {{number, text}}")
    full, rel = _mine(deps, path)
    if full is None:
        return _refuse(rel)
    if deps.recorded:
        return _refuse(AFTER_RECORDING)
    if deps.stopped and path != deps.stopped:
        return _refuse(ONLY_REWORD)
    try:
        with open(full, encoding="utf-8") as f:
            old = f.read().split("\n")
    except FileNotFoundError:
        return _result(1, error="no such draft yet: write it with write_file first")
    starts = [i for i, x in enumerate(old) if SEGMENT.match(x)]
    wanted = {}
    for e in edits:
        number = e.get("number") if isinstance(e, dict) else getattr(e, "number", None)
        text = e.get("text") if isinstance(e, dict) else getattr(e, "text", None)
        if type(number) is not int or not isinstance(text, str):
            return _refuse("each edit is {number: a whole number, text: the segment}")
        if not 1 <= number <= len(starts):
            return _refuse(f"the draft has {len(starts)} segments: number must be 1 to {len(starts)} (not {number})")
        if number in wanted:
            return _refuse(f"segment {number} is edited twice: one edit a segment")
        if deps.stopped and deps.fixable and number not in deps.fixable:
            return _refuse(f"segment {number} wasn't named: edit only {', '.join(map(str, sorted(deps.fixable)))}, "
                           "so the rest of the recording is kept as it is")
        lines = text.strip("\n").split("\n")
        if not SEGMENT.match(lines[0]) or any(SEGMENT.match(x) for x in lines[1:]):
            return _refuse(f"edit {number}: text must be exactly one segment, its own @@ <seconds> | <label> line "
                           "first, then its lines")
        wanted[number] = lines
    out = old[:starts[0]] if starts else list(old)
    for n, begin in enumerate(starts, 1):
        end = starts[n] if n < len(starts) else len(old)
        if n in wanted:
            last = n == len(starts)
            out += wanted[n] + ([""] if not last or (old and old[-1] == "") else [])
        else:
            out += old[begin:end]
    new, split = split_long("\n".join(out))
    new, _ = contract(new)
    if len(new) > WRITE_LIMIT:
        return _refuse(f"too long: at most {WRITE_LIMIT} characters")
    if is_skeleton(new):
        went = 0
        if deps.writers == "three":
            new, went = add_missing_go(new)
        new, note = settle_clock(new, _request_seconds(full))
        note += long_rests(new) + _go_note(went)
        deps.skeletons[rel] = segments_of(new)
    else:
        new, note = hold_clock(new, deps.skeletons.get(rel), _request_seconds(full))
    tmp = full + ".tmp-write"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(tmp, full)
    result = _result(0, f"replaced segment{'s' if len(wanted) > 1 else ''} {', '.join(map(str, sorted(wanted)))} in "
                        f"{path}: now {_adds_up(new)}.{_split_note(split)}{note}")
    result.build = not note.startswith(NOT_BUILT)
    result.segments, result.unfinished = empty_segments(new)
    return result


def list_files(deps: Deps, path: str = "me/") -> ToolResult:
    full, why = _mine(deps, path if path.startswith("me") else "")
    if full is None:
        return _refuse(why)
    if not os.path.isdir(full):
        return _result(1, error="no such folder")
    home = os.path.realpath(deps.home)
    names = []
    for dirpath, dirs, files in os.walk(full):
        dirs.sort()
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(dirpath, name), home).replace(os.sep, "/")
            if not folder.skipped(rel):
                names.append("me/" + rel)
            if len(names) >= LIST_LIMIT:
                return _result(0, "\n".join(names) + f"\n[more than {LIST_LIMIT}: list a smaller folder]")
    return _result(0, "\n".join(names) or "(empty)")


SPEAKS = re.compile(r"the script speaks ([\d,]+) characters")
SENDS = re.compile(r"Sends ([\d,]+) characters to the voice service")   # a web voice's lint, since 0.48.0


def _sends(text: str) -> int | None:
    found = SENDS.search(text) or SPEAKS.search(text)
    return int(found.group(1).replace(",", "")) if found else None


def build_timeout(path: str) -> float:
    """How long a full build of the draft at `path` may run: the workout's own length, never under BUILD_TIMEOUT.
    The voice service takes most of it: about a third of a second a second of speech with the take check, so a
    forty-minute workout (some 1,500 to 2,400 s of speech) is busy some 500 to 800 s, plus a cold start (about 38 s)
    and one batch tried twice (2 x voiceclient.TIMEOUT), well inside its own 2,400 s."""
    try:
        with open(path, encoding="utf-8") as f:
            seconds = sum(int(m.group(1)) for m in LABEL.finditer(f.read()))
    except (OSError, UnicodeDecodeError):
        seconds = 0
    return max(BUILD_TIMEOUT, RECORD_SHARE * seconds)


def _digest(path: str) -> str | None:
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _flag(args: list[str], name: str) -> str | None:
    for i, a in enumerate(args):
        if a == name and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return None


VOICE_DOWN_NOTE = (f"Not recorded: the voice service didn't answer. Tell the listener, in a line: \"{hosted.DOWN}\" "
                   "Their minutes are handed back; don't build again this turn.")


RENDER_STOPPED = "RenderStopped"   # the kind of a build that stopped once it was recording (errors.RenderStopped)
VOICE_SERVICE_DOWN = "the voice service isn't answering"   # how every voice service failure starts (errors.VoiceServiceError)


def _voice_down(r: engine.Result) -> bool:
    """Whether a recording failed because the site's voice service didn't answer (or the build ran out of time
    waiting on it), not because of the script: the listener is told the service is down, never the engine's words."""
    if r.code in MADE_MP3 or r.code == engine.STOPPED:
        return False
    return r.code == engine.TIMED_OUT or VOICE_SERVICE_DOWN in r.stderr.casefold()


RECORDING = threading.Lock()   # one recording at a time in a worker (0.77.0): its render and encode are the memory
WAIT_SLICE = 0.5               # seconds between looks at the listener's Stop while another recording finishes


def _one_recording(cancel: threading.Event | None, waiting: Callable[[], None]) -> bool:
    """Wait for the worker's other recording to finish, calling `waiting` meanwhile (the turn's clock waits too);
    False when the listener stopped first."""
    while not RECORDING.acquire(timeout=WAIT_SLICE):
        if cancel is not None and cancel.is_set():
            return False
        waiting()
    return True


def _record(deps: Deps, args: list[str], argv: list[str]) -> ToolResult:
    """A full build sends the script to a paid voice service, so it runs only once the listener has
    approved this draft with this coach, within the price they saw: until then it's priced and offered."""
    draft, coach = (args[1] if len(args) > 1 else ""), _flag(args, "--coach")
    if not draft.startswith("me/") or len(args) < 3 or not coach:
        return _refuse('run it as build "me/workouts/<stem>/<stem>.draft.txt" "<name>" --coach "<coach>"')
    ok = deps.approved
    if ok and ok.get("draft") == draft and ok.get("coach") == coach:
        deps.approved = None   # one approval, one recording: another needs a new price and the listener's Record
        cap = ok["chars"]
        if _flag(args, "--max-chars") is None:
            argv = argv + ["--max-chars", str(cap)]
        timeout = build_timeout(argv[1])
        def extend() -> None:   # the turn's own clock never cuts the recording short, nor its wait for another
            if deps.extend_turn is not None:
                deps.extend_turn(timeout + TURN_FINISH)
        extend()
        if deps.clips is not None:   # only the lines that changed are spoken again
            deps.clips.ready(deps.cancel)
        if not _one_recording(deps.cancel, extend):
            return _result(engine.STOPPED, "", "stopped\n")
        def build(voice: dict) -> tuple[engine.Result, str | None]:
            r = engine.run(deps.engine_root, deps.home, argv, extra_env={**deps.keys, **engine.KINDS, **voice},
                           timeout=timeout, cancel=deps.cancel)
            said, kind = engine.split_kind(r.stderr)
            return r._replace(stderr=said), kind
        try:
            r, kind = build({})
            backup = hosted.BACKUP.get(deps.voiced)
            # the first voice failed (its outage, or a line it refuses): the whole workout again in the coach's other
            # voice, under the same approval. A build out of time isn't: the turn has no second build's time to give
            if backup and r.code not in (engine.TIMED_OUT, engine.STOPPED) and (kind == RENDER_STOPPED or _voice_down(r)):
                log.event(f"voice: {deps.voiced} failed a recording, so {backup} records it", "warning")
                extend()
                r, kind = build({hosted.SITE_VOICE_VAR: backup})
        finally:
            RECORDING.release()
        if r.code in MADE_MP3:
            deps.recorded = draft   # the agent's run tool saves it (deps.checkpoint) once its steps are said
            deps.stopped = None
        elif kind == RENDER_STOPPED:   # a line of the script, and only that, is to fix (agent._reword says which);
            deps.stopped = draft       # any other stop (a menu from another day, say) may well need a new brief
        out, err = (_mine_text(deps, t) for t in (r.stdout, r.stderr))
        if r.code in MADE_MP3:
            out += "\n" + RECORDED_NOTE
        elif _voice_down(r):
            err = (err.rstrip("\n") + "\n" if err.strip() else "") + VOICE_DOWN_NOTE
        done = _result(r.code, out, err)
        done.stopped = kind == RENDER_STOPPED
        return done
    seen = deps.linted
    if seen and seen[3] is not None and seen[:3] == (draft, coach, _digest(argv[1])):
        chars = seen[3]   # linted clean just now, as it stands: no second lint
    else:
        lint = engine.run(deps.engine_root, deps.home, argv + ["--lint-only"], extra_env=deps.keys, timeout=TIMEOUT,
                          cancel=deps.cancel)
        if lint.code != 0:   # fix the draft first: nothing is priced, offered or billed
            return _result(lint.code, *(_mine_text(deps, t) for t in (lint.stdout, lint.stderr)))
        chars = _sends(lint.stdout + lint.stderr)
    if chars is None:   # an engine from before 0.48.0 prints no count: ask it the old way
        count = engine.run(deps.engine_root, deps.home, argv + ["--lint-only", "--max-chars", "1"], extra_env=deps.keys,
                           timeout=TIMEOUT, cancel=deps.cancel)
        chars = _sends(count.stdout + count.stderr)
    if chars is None:
        return _refuse("couldn't count the script's characters for its price")
    notes = _offer_notes(deps, argv[1])   # the draft's own path; side by side with the price, neither waits
    priced = engine.run(deps.engine_root, deps.home, ["get", "cost", "--coach", coach, "--chars", str(chars), "--json"],
                        extra_env=deps.keys, timeout=TIMEOUT, cancel=deps.cancel)
    try:
        cost = json.loads(priced.stdout)
    except ValueError:
        return _result(priced.code or 1, priced.stdout, priced.stderr)
    usd = float(cost.get("usd") or 0) + (float(cost.get("design_usd") or 0) if cost.get("pending_design") else 0)
    # the site's money rule: a minute is sold against the cost of the voice the site speaks with, so no other records
    # here. Its price is the engine's estimate (tools/cost.py): characters on HeyGen or Qwen, machine time on the voice service
    if not hosted.priced_here(cost, deps.voiced):
        return _refuse(hosted_coach(deps, coach)[1] or f"{coach} doesn't speak on this site: use one of its coaches "
                                                       "(coaches list)")
    if deps.chars_left is not None and chars > deps.chars_left:
        return _refuse(f"not recorded: the script speaks {chars:,} characters and today's allowance has "
                       f"{max(deps.chars_left, 0):,} left. Tell the listener; a shorter workout fits, or tomorrow.")
    deps.offer = {"draft": draft, "name": args[2], "coach": coach, "chars": chars, "usd": round(usd, 3),
                  "service": cost.get("service"), "design": bool(cost.get("pending_design"))}
    deps.offer.update(notes())
    # what the site logs once it's recorded, carried to the Record button's turn with the offer
    if deps.pending_log and _flag(deps.pending_log, "--draft") == draft:
        deps.offer["log"] = list(deps.pending_log)
    if deps.told and deps.told.get("draft") == draft and deps.told.get("items"):
        deps.offer["told"] = list(deps.told["items"])
    # what Record takes: the workout's planned length (by its characters when no plan was read)
    seconds = (deps.offer.get("plan") or {}).get("seconds")
    need = minutes.needed(seconds, _request_seconds(argv[1])) if seconds else max(1, -(-chars // hosted.CHARS_A_MINUTE))
    deps.offer["minutes"] = need
    if deps.ceiling is not None and chars > deps.ceiling:
        deps.auto_record = False
        return _result(0, (f"Not recorded: the script came out longer than the listener approved when they scheduled "
                           f"it ({need} minutes of theirs now). The page shows them a Record button with that when "
                           "they come back. End your turn: say in a line that the script is ready and checked but "
                           "came out longer than planned, so it waits for their Record."))
    return _result(0, (f"Not recorded yet: recording takes {need} of the listener's minutes. The page now shows "
                       "the listener a Record button with that. End your turn: say in a line that the script is "
                       "ready and checked (the button shows the minutes: don't say them). Don't build again "
                       "until they approve."))


PLAN_ROWS = 40   # a plan's rows shown while the writers write: far more than any workout has


def show_plan(deps: Deps, path: str) -> None:
    """The clean skeleton's plan, worked out by the engine from its own segments, shown in the chat while the
    writers' room fills it (a minute or three), so the listener sees the workout's shape before its words. A plan
    that can't be worked out is simply not shown: the Record card shows it again with the price."""
    full, _ = _mine(deps, path)
    if deps.event is None or full is None:
        return
    try:
        r = engine.run(deps.engine_root, deps.home, ["get", "plan", "--draft", full, "--json"], extra_env=deps.keys,
                       timeout=TIMEOUT, cancel=deps.cancel)
        plan = json.loads(r.stdout) if r.code == 0 else None
        if isinstance(plan, dict) and isinstance(plan.get("rows"), list) and 0 < len(plan["rows"]) <= PLAN_ROWS:
            deps.event("plan", plan=plan)
    except Exception:  # noqa: BLE001 - a preview the turn can do without
        pass


def _offer_notes(deps: Deps, draft: str) -> Callable[[], dict]:
    """What the Record card shows beside the price, started now and read by calling the result: the plan, worked
    out by the engine from the draft's own segments (so its times add up, which a plan the model wrote by hand
    didn't), and `first` when no build has sent a script to a voice service yet, so the card says where the script
    goes before the first one does. Both only read, so they run while the price is worked out. `draft` is the
    engine's path for it (the build's argv, mapped from me/...), not the agent's."""
    def ask(argv: list[str]) -> Future:
        done: Future = Future()

        def go() -> None:
            try:
                done.set_result(engine.run(deps.engine_root, deps.home, argv, extra_env=deps.keys, timeout=TIMEOUT,
                                           cancel=deps.cancel))
            except BaseException as e:  # noqa: BLE001 - a note the card can do without
                done.set_exception(e)
        threading.Thread(target=go, daemon=True).start()
        return done
    plan, sent = ask(["get", "plan", "--draft", draft, "--json"]), ask(["get", "web-builds", "--json"])

    def read(job: Future) -> object:
        try:
            r = job.result()
            return json.loads(r.stdout) if r.code == 0 else None
        except Exception:  # noqa: BLE001 - no note, no harm: the card shows the price alone
            return None

    def notes() -> dict:
        out: dict = {}
        value = read(plan)
        if isinstance(value, dict) and isinstance(value.get("rows"), list):
            out["plan"] = value
        count = read(sent)
        if isinstance(count, dict) and isinstance(count.get("web_builds"), int):
            out["first"] = count["web_builds"] == 0
        return out
    return notes


def plan_table(offer: dict | None) -> str:
    """The offer's plan as the engine's Markdown table, for a reply that has no Record card to show it."""
    plan = (offer or {}).get("plan")
    if not plan:
        return ""
    clock = lambda sec: f"{sec // 60}:{sec % 60:02d}"   # noqa: E731
    lines = ["| | Sets | Time |", "|---|---|---|"]
    for r in plan["rows"]:
        lines.append(f"| {r['what']} | {'' if r['kind'] == 'talk' else r['segments']} | {clock(r['seconds'])} |")
    lines.append(f"| **Total** | | **{clock(plan['seconds'])}** |")
    return "\n".join(lines)


def _mine_text(deps: Deps, text: str) -> str:
    home = os.path.realpath(deps.home)
    return text.replace(home, "me").replace(deps.home, "me")
