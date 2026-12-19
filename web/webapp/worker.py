"""The worker: claims a job, runs its handler in a temporary folder, finishes or fails it.

    python -m webapp.worker        (with DATABASE_URL, HARMONICFITNESS_MASTER_KEY, HARMONICFITNESS_BASE_URL in the environment)

A user's files are touched only through `engine.run` in that user's own temporary folder, which is
removed whatever happens; this process never reads or writes anyone's context as the engine would.
Before importing any engine module (for the session goals and kit presets) the worker points
HARMONICFITNESS_HOME at a folder that doesn't exist, so the engine's libraries never find a real `me/`.
"""
import dataclasses
import datetime
import functools
import json
import os
import re
import shutil
import signal
import sys
import tempfile
import threading
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable

import psycopg

from . import clipcache, codes, config, conversations, costs, db, engine, enginelib, folder, hosted, jobs, log, media, \
    minutes, photos, prefs, providers, retention, spend, store, turns

HEARTBEAT_EVERY = 15      # seconds; jobs.reap fails a job silent for 120
HEARTBEAT_TRIES = 3       # a heartbeat that fails is tried again on a new connection, this many tries in all
HEARTBEAT_RETRY_WAIT = 5  # seconds between those tries: all of them well inside reap's 120
# seconds a job may run on after the worker is told to stop (SIGTERM, a deploy) before it's stopped as Stop does:
# fly.toml's kill_timeout (300) less a minute for it to end cleanly
DRAIN_SECONDS = 240
STOP_SLACK = 45           # seconds past DRAIN_SECONDS a stopping worker waits for its other loops' jobs to end
STOP_POLL = 2             # seconds between the heartbeat's looks for the listener's Stop
CONNECT_TIMEOUT = 10      # seconds, for the heartbeat's connection
JOIN_SLACK = 5            # seconds past CONNECT_TIMEOUT that stopping the heartbeat may wait
IDLE_WAIT = 5             # seconds to wait for NOTIFY jobs_queued before polling again
RECONNECT_WAIT = 2        # seconds before reconnecting after the database closed the worker's connection
MAX_CONNECTION_AGE = 20 * 60   # seconds a lane keeps its connection before opening another, between jobs
# TCP keepalives on every worker connection, so one the network dropped is noticed in a minute, not at the next use
KEEPALIVES = {"keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3}
BRIEF_TIMEOUT = 300       # seconds; the engine's cold start can be slow
NEVER_WRITE_BACK = frozenset()   # the check-in may change health.md, with the listener's permission (the skill's rule)


class JobFailed(Exception):
    """A job that failed in a way the worker expected. `error` is plain, non-personal wording; `detail`
    (what the engine said, say) is stored sealed in the job's result; `code` is what the page can offer for it
    (codes.py), stored beside the words."""

    def __init__(self, error: str, detail: dict | None = None, code: str | None = None):
        super().__init__(error)
        self.error = error
        self.detail = detail
        self.code = code


@dataclass(frozen=True)
class _Outcome:
    """How a job's handler ended: done with its result, or failed with JobFailed's words, detail and code."""
    done: bool
    result: dict | None = None
    error: str = "the job stopped unexpectedly"
    detail: dict | None = None
    code: str | None = None


@dataclass
class Ctx:
    conn: Any
    uk: store.UserKey
    job_id: int
    args: dict
    settings: config.Settings
    home: str
    pending: tuple | None = None   # (changes, base) to write back when the job completes
    keys: dict = field(default_factory=dict, repr=False)   # {key_var: value}: the engine's extra_env, set by run_one
    on_done: Callable[[], None] | None = None   # run in the transaction that marks the job done
    cancel: threading.Event = field(default_factory=threading.Event)   # the listener's Stop
    on_lost: Callable[[str], None] | None = None   # run with the job's error (then committed) when the handler returned but the job wasn't done
    started: dict = field(default_factory=dict, repr=False)   # {step id: when it started}: the log says how long each took
    # opens another connection to the database (run_one's): job events get one of their own, and the job's work a
    # fresh one when the database dropped the first (0.76.0). None (tests): events share `conn`, as before.
    connect: Callable[[], Any] | None = field(default=None, repr=False)
    events_conn: Any = field(default=None, repr=False)
    events_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    # one user of `conn` at a time: the handler, a recording's reserve and checkpoint (run from the build's thread)
    db_lock: threading.RLock = field(default_factory=threading.RLock, repr=False)
    opened: list = field(default_factory=list, repr=False)   # connections this job opened, closed by close()
    lost: threading.Event = field(default_factory=threading.Event)      # the heartbeat lost the job: it was stopped
    drained: threading.Event = field(default_factory=threading.Event)   # the worker's own stop stopped it
    meter: Any = field(default=None, repr=False)   # what OpenRouter charged this job's replies
    builds_before: int | None = None   # builds.jsonl's lines as the job began: its renders are the ones after
    conversation_id: int | None = None   # the workout's conversation (a turn's), stamped on its costs
    build_id: str | None = None          # the workout a job read (an enrich's), stamped on its costs

    def why_stopped(self) -> str:
        """The words for a job that `cancel` stopped: the listener's Stop, a lost heartbeat, or a deploy."""
        return INTERRUPTED if self.lost.is_set() else RESTARTED if self.drained.is_set() else STOPPED

    def say(self, stage: str, **fields) -> None:
        """A job event, committed now so a stream sees it live, on the events' own connection (autocommit), so it
        never commits or rolls back the job's own work, from whichever thread says it. A dropped connection is
        opened again once. Without `connect` (tests) it goes on `conn`, committing what's pending there."""
        body = {"stage": stage, **fields}
        if self.connect is None:
            jobs.event(self.conn, self.uk, self.job_id, body)
            return
        with self.events_lock:
            for attempt in (1, 2):
                try:
                    if self.events_conn is None or self.events_conn.closed:
                        self.events_conn = self.connect()
                        self.events_conn.autocommit = True
                        self.opened.append(self.events_conn)
                    jobs.event(self.events_conn, self.uk, self.job_id, body)
                    return
                except psycopg.OperationalError:
                    _quietly_close(self.events_conn)
                    self.events_conn = None
            # a progress line never fails a job: what the job saves, it saves on its own connection
            print(f"worker: job {self.job_id} couldn't send a progress line", file=sys.stderr, flush=True)

    def fresh(self) -> None:
        """The job's work on a new connection: the old one was dropped (the database closes one now and then)."""
        if self.connect is None:
            raise psycopg.OperationalError("no way to open another connection")
        _quietly_close(self.conn)
        self.conn = self.connect()
        self.opened.append(self.conn)

    def retrying(self, work: Callable[[], Any]) -> Any:
        """`work` (which uses self.conn and commits), done again once on a fresh connection when the database dropped
        the first: what a recording paid for is saved, not lost with the folder. `work` must be safe to repeat: each
        save here writes over the versions it read, or upserts."""
        with self.db_lock:
            try:
                return work()
            except psycopg.OperationalError:
                print(f"worker: job {self.job_id} lost the database mid-way; saving again on a new connection",
                      file=sys.stderr, flush=True)
                self.fresh()
                return work()

    def close(self) -> None:
        """Close the connections this job opened (never run_one's own)."""
        for c in self.opened:
            _quietly_close(c)
        self.opened.clear()
        self.events_conn = None

    def key_env(self) -> dict[str, str]:
        """The engine's keys for a job's extra_env: the site's own OpenRouter key, which writes, and its voice service's
        address and token, which speak (when it has one), and nothing else. engine.run scrubs each from what the
        engine prints, as the engine's own redact does the token."""
        env = {hosted.KEY_VAR: self.settings.openrouter_key}
        if self.settings.voice_url and self.settings.voice_token:
            env.update({hosted.URL_VAR: self.settings.voice_url, hosted.TOKEN_VAR: self.settings.voice_token})
        return env

    def save(self, changes: dict[str, bytes | None], base: dict[str, int]) -> None:
        """Files to write back to the store: run_one writes them in the same transaction that marks the
        job done, and only while it is still running, then says "saved" with the conflicts."""
        self.pending = (changes, base)


def _model(ctx: "Ctx", who: str = "agent"):
    """The language model a job writes with: OpenRouter on the site's own key, metered, so what each reply costs
    goes in the books and each request is itemized as `who`'s, unless a writer asks (ctx.meter, recorded as the job
    ends however it ends)."""
    try:
        model = providers.model_for(hosted.SERVICE, ctx.settings.openrouter_key)
    except Exception as e:  # noqa: BLE001 - the client's own words may hold the key
        log.failure(f"job {ctx.job_id} model client failed", e)
        raise _writer_stop(ctx, e) from None
    ctx.meter = costs.Metered(model, who=who)
    return ctx.meter


def _writer_models(ctx: "Ctx") -> Callable[[str], Any]:
    """Makes a writer's own model from its id (writers.MODELS), for agent.Deps.model_for: on the site's key, one
    client a model a job, and metered beside the job's own, so its cost is in the same total (ctx.meter)."""
    made: dict[str, Any] = {}
    meter, lock = ctx.meter, threading.Lock()

    def model_for(model_id: str):
        with lock:
            if model_id not in made:
                try:
                    plain = providers.model_for(hosted.SERVICE, ctx.settings.openrouter_key, model_id)
                except Exception as e:  # noqa: BLE001 - the client's own words may hold the key
                    log.failure(f"job {ctx.job_id} model client failed", e)
                    raise _writer_stop(ctx, e) from None
                made[model_id] = meter.beside(plain)
            return made[model_id]
    return model_for


def _settle(ctx: "Ctx") -> None:
    """As a turn ends: the minutes held for its recording go back unless the recording was kept (minutes.keep,
    with the MP3). A failure here is left to the sweep, which hands back the same hold."""
    _record_costs(ctx)
    try:
        with ctx.db_lock:
            ctx.conn.rollback()
            back = minutes.release(ctx.conn, ctx.uk.user_id, ctx.job_id)
            ctx.conn.commit()
        if back:
            print(f"worker: job {ctx.job_id} handed back {back} minutes", file=sys.stderr, flush=True)
    except Exception as e:  # noqa: BLE001 - the sweep settles it
        _quietly_rollback(ctx.conn)
        log.failure(f"job {ctx.job_id} settling minutes failed", e)


def _record_costs(ctx: "Ctx") -> None:
    """As a job ends however it ends: what OpenRouter charged for its writing (every reply, as
    OpenRouter reported it) and its recordings (the engine's estimate), into the books, with a line item for each
    request and each render (docs/cost-design.md), all stamped with the workout. Once: the meter is let go."""
    meter, ctx.meter = ctx.meter, None
    before, ctx.builds_before = ctx.builds_before, None
    where = {"conversation_id": ctx.conversation_id, "build_id": ctx.build_id}
    try:
        with ctx.db_lock:
            ctx.conn.rollback()
            if meter is not None:
                usd, items = meter.snapshot()
                costs.record(ctx.conn, ctx.uk.user_id, ctx.job_id, "write", usd, **where)
                _record_items(ctx, items, where)
            if before is not None:
                voiced = costs.voice_items(ctx.home, before)
                builds = {v["build_id"] for v in voiced if v["build_id"]}
                costs.record(ctx.conn, ctx.uk.user_id, ctx.job_id, "voice",
                             sum((v["usd"] for v in voiced), Decimal(0)), estimated=True,
                             conversation_id=ctx.conversation_id,
                             build_id=next(iter(builds)) if len(builds) == 1 else ctx.build_id)
                _record_items(ctx, voiced, where)
            ctx.conn.commit()
    except Exception as e:  # noqa: BLE001 - the books miss a cost; OpenRouter's own count still shows it
        _quietly_rollback(ctx.conn)
        log.failure(f"job {ctx.job_id} recording its cost failed", e)


def _record_items(ctx: "Ctx", items: list[dict], where: dict) -> None:
    """A job's line items, in a savepoint of their own: items that can't be written cost the audit its detail,
    never the books their totals."""
    try:
        with ctx.conn.transaction():
            costs.record_items(ctx.conn, ctx.uk.user_id, ctx.job_id, items, **where)
    except Exception as e:  # noqa: BLE001 - the totals beside them still go in
        log.failure(f"job {ctx.job_id} itemizing its cost failed", e)


def _quietly_close(conn) -> None:
    try:
        if conn is not None:
            conn.close()
    except Exception:  # noqa: BLE001 - closing a connection that's gone
        pass


def _quietly_rollback(conn) -> None:
    """Roll back, when the connection still can: one the database dropped can't, and needn't."""
    try:
        conn.rollback()
    except psycopg.Error:
        pass


def _usable(conn) -> bool:
    return conn is not None and not conn.closed and not getattr(conn, "broken", False)


# ---- the engine's own lists -------------------------------------------------------------------

def _uv_cache() -> None:
    """uv's cache outside every user's folder (the engine runs with HOME set to one)."""
    os.environ.setdefault("UV_CACHE_DIR", os.path.join(tempfile.gettempdir(), "wt-uv-cache"))


# ---- handlers ---------------------------------------------------------------------------------

BRIEF_ARGS = {"goal", "minutes", "preset", "today"}


def _brief_request(args: dict, settings: config.Settings) -> tuple[str, int, str, str]:
    if not isinstance(args, dict) or set(args) != BRIEF_ARGS:
        raise JobFailed("invalid request: needs goal, minutes, preset and today")
    goals, presets = enginelib.lists(settings.engine_root)
    goal, minutes, preset, today = args["goal"], args["minutes"], args["preset"], args["today"]
    if not isinstance(goal, str) or goal not in goals:
        raise JobFailed("invalid request: unknown goal")
    if type(minutes) is not int or not 10 <= minutes <= 60:
        raise JobFailed("invalid request: minutes must be 10..60")
    if not isinstance(preset, str) or preset not in presets:
        raise JobFailed("invalid request: unknown preset")
    return goal, minutes, preset, _today(today)


def brief(ctx: Ctx) -> dict:
    """Run `./harmonicfitness brief` on the user's files and save its brief and menu back."""
    goal, minutes, preset, today = _brief_request(ctx.args, ctx.settings)
    stem = f"{today}-{goal}-{minutes}"
    ctx.say("folder")
    files = store.read_all(ctx.conn, ctx.uk)
    ctx.conn.commit()
    base = {path: version for path, (version, _) in files.items()}
    written = folder.materialize(hosted.engine_files({path: body for path, (_, body) in files.items()}), ctx.home)
    ctx.say("brief")
    draft = os.path.join(ctx.home, "workouts", stem, f"{stem}.draft.txt")
    r = engine.run(ctx.settings.engine_root, ctx.home,
                   ["brief", "--goal", goal, "--minutes", str(minutes), "--preset", preset,
                    "--today", today, "--save", draft], extra_env=ctx.keys, timeout=BRIEF_TIMEOUT)
    if r.code != 0:
        raise JobFailed(f"the engine stopped (exit {r.code})", {"stderr": r.stderr})
    ctx.save(folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK), base)
    return {"brief_md": r.stdout, "stem": stem}


def listener_zone(now: str, utc: datetime.datetime | None = None) -> str | None:
    """A POSIX TZ for the listener's clock, from the "YYYY-MM-DD Weekday HH:MM" their page sent and the server's
    UTC (to the quarter hour), so every engine command in the turn (the brief's time, the menu's day, the build's)
    reads their local time, not the server's. None when `now` can't be read or is more than 14 hours off."""
    try:
        day, _, clock = now.split(" ")
        local = datetime.datetime.fromisoformat(f"{day} {clock}")
    except (ValueError, AttributeError):
        return None
    utc = (utc or datetime.datetime.now(datetime.timezone.utc)).replace(tzinfo=None)
    minutes = round((local - utc).total_seconds() / 60 / 15) * 15
    if abs(minutes) > 14 * 60:
        return None
    sign = "-" if minutes >= 0 else "+"   # POSIX: the offset to add to local time to reach UTC
    h, m = divmod(abs(minutes), 60)
    return f"LCL{sign}{h}" + (f":{m:02d}" if m else "")


ENRICH_TIMEOUT = 120   # seconds for one enrichment's engine command or model call
ENRICH_REF = re.compile(r"[A-Za-z0-9-]{1,40}")
INTERESTS_FILE = "workouts/research/interests.jsonl"


def enrich(ctx: Ctx) -> dict:
    """What a listener's feedback on one workout teaches (agent.enrich), recorded through `interests add` and
    saved at once, in enrichment's own lane. A write that conflicts with a turn saving the same moment is
    applied again on the files as they now stand (the same signals, no second model call), so no evidence is
    lost. {"summary": what was noted, "signals": how many}."""
    from . import agent
    from .agent import enrich as enricher
    args = ctx.args if isinstance(ctx.args, dict) else {}
    ref, text, today = args.get("ref"), args.get("text"), args.get("today")
    if not (isinstance(ref, str) and ENRICH_REF.fullmatch(ref) and isinstance(text, str) and text.strip()
            and isinstance(today, str) and _date_ok(today)):
        raise JobFailed("invalid request: needs ref, text and today")
    files, base, written = _materialize(ctx)
    r = engine.run(ctx.settings.engine_root, ctx.home, ["workouts", "context", ref], extra_env=ctx.keys,
                   timeout=ENRICH_TIMEOUT, cancel=ctx.cancel)
    if r.code != 0:
        raise JobFailed(f"the engine stopped (exit {r.code})")
    try:
        facts = json.loads(r.stdout)
    except ValueError:
        raise JobFailed("the engine's answer couldn't be read") from None
    ctx.build_id = (facts.get("workout") or {}).get("build_id") if isinstance(facts, dict) else None
    if not isinstance(ctx.build_id, str):
        ctx.build_id = None
    try:
        model = _model(ctx, who="enrich")
        found = enricher.enrich(model, facts, text.strip()[:1000], agent.native_tools(model))
    except _Stop as e:
        raise JobFailed(e.message) from None
    except Exception as e:  # noqa: BLE001 - the site's own account failed; the listener is told only that it's down
        log.failure(f"job {ctx.job_id} enrich stopped", e)
        raise JobFailed(hosted.DOWN) from None
    finally:
        _record_costs(ctx)
    argv = enricher.signal_args(found.signals)
    if not argv:
        return {"summary": found.summary if found.signals else "", "signals": 0}
    build = (facts.get("workout") or {}).get("build_id")
    add = ["interests", "add", "--source", "feedback", "--date", today, *(["--build", build] if build else []), *argv]
    for attempt in range(2):
        r = engine.run(ctx.settings.engine_root, ctx.home, add, extra_env=ctx.keys, timeout=ENRICH_TIMEOUT,
                       cancel=ctx.cancel)
        if r.code != 0:
            raise JobFailed(f"the engine stopped (exit {r.code})")
        changes = folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK)
        try:
            conflicts = store.write_back(ctx.conn, ctx.uk, changes, base)
            ctx.conn.commit()
        except Exception:
            ctx.conn.rollback()
            raise
        if INTERESTS_FILE not in conflicts:
            break
        if attempt == 0:   # a turn saved the evidence at the same moment: again, on the files as they now stand
            shutil.rmtree(ctx.home, ignore_errors=True)
            os.makedirs(ctx.home, exist_ok=True)
            files, base, written = _materialize(ctx)
        else:
            raise JobFailed("your files were changing too fast; try the feedback again")
    return {"summary": found.summary, "signals": len(argv) // 2}


def _materialize(ctx: Ctx) -> tuple:
    """The user's files in ctx.home: (files, base versions, written digests)."""
    files = store.read_all(ctx.conn, ctx.uk)
    ctx.conn.commit()
    base = {path: version for path, (version, _) in files.items()}
    written = folder.materialize(hosted.engine_files({path: body for path, (_, body) in files.items()}), ctx.home)
    return files, base, written


def _date_ok(day: str) -> bool:
    try:
        datetime.date.fromisoformat(day)
        return True
    except ValueError:
        return False


TOO_LONG = "this turn ran too long; try again with less to do"
ANSWER_NOT_OPEN = "that answer didn't match the open question; send a message instead"
CANT_FINISH = "the coach stopped on a step it can't finish here; send a message to carry on"
UNEXPECTED = "the job stopped unexpectedly"
STOPPED = "you stopped it"
INTERRUPTED = "interrupted"   # jobs.reap's word, and a lost heartbeat's
RESTARTED = "the site restarted while it ran; send a message to carry on"   # a deploy stopped it (DRAIN_SECONDS)


class _Stop(Exception):
    """A turn that fails with `message`: the conversation goes failed with it, then the job (with `code`, what the
    page can offer for it)."""

    def __init__(self, message: str, code: str | None = None):
        self.code = code
        super().__init__(message)
        self.message = message


def _turn_request(args: dict) -> tuple[str | None, tuple[str, dict] | None, str, str]:
    """turns.request, with what it refuses as a turn that fails with its words."""
    try:
        return turns.request(args)
    except turns.Invalid as e:
        raise _Stop(e.message) from None


def _today(today: object) -> str:
    """turns.day, with what it refuses as a job that fails with its words."""
    try:
        return turns.day(today)
    except turns.Invalid as e:
        raise JobFailed(e.message) from None


def _save_clips(ctx: Ctx, clips: dict) -> None:
    """The recording's new clips kept, committed (rolled back when it fails, so it can be done again)."""
    try:
        clipcache.save(ctx.conn, ctx.uk, ctx.home, clips)
        ctx.conn.commit()
    except BaseException:
        _quietly_rollback(ctx.conn)
        raise


def _writer_stop(ctx: "Ctx", e: Exception) -> "_Stop":
    """The writer's failure: the account that failed is the site's own, so the listener is told only that it's
    down (the log has the kind, for the maintainer)."""
    print(f"worker: job {ctx.job_id} the site's own account failed: {providers.explain(hosted.SERVICE, e).kind}",
          file=sys.stderr, flush=True)
    return _Stop(hosted.DOWN)


def _agent_line(conv: conversations.Conversation, text: str) -> list:
    return conv.lines + [{"role": "agent", "text": text}]


def _fail_conversation(ctx: Ctx, conv: conversations.Conversation, message: str, audio: list[dict] | None = None) -> None:
    """The conversation as stored (as it was before the turn: its history, plan and stem), failed with
    an agent line. Committed: run_one rolls back on JobFailed. Does nothing once it is no longer working,
    or once its turn is another job's (a late loss of an old job never fails a newer turn)."""
    ctx.conn.rollback()
    try:
        conv = conversations.load(ctx.conn, ctx.uk, conv.id)
    except LookupError:
        conv = None
    if conv is None or conv.state != "working" or conv.job_id != ctx.job_id:
        ctx.conn.rollback()
        return
    said = "Stopped. Send a message when you want to carry on." if message == STOPPED else f"That didn't work: {message}"
    lines = conv.lines + [{"role": "agent", "text": "", "audio": a} for a in audio or ()]
    failed = dataclasses.replace(conv, state="failed", question=None, offer=None if audio else conv.offer,
                                 lines=lines + [{"role": "agent", "text": said}])
    if conversations.save(ctx.conn, ctx.uk, failed, conv.version):
        ctx.conn.commit()
    else:
        ctx.conn.rollback()


AUDIO_KEPT = 2   # a workout's or a coach sample's MP3s a turn keeps, newest first (a turn normally makes one)


def _candidate_names(folder_path: str) -> dict[str, str]:
    """{mp3 file name: chat name} for an audition's candidates: by letter and cost a workout, never the
    service (the listener picks by ear). Empty when its candidates list can't be read."""
    import json
    try:
        with open(os.path.join(folder_path, "candidates.json"), encoding="utf-8") as f:
            cands = json.load(f)
        names = {}
        for c in cands:
            usd = c.get("usd_per_workout")
            cost = f", about ${usd:.2f} a workout" if isinstance(usd, (int, float)) else ""
            if isinstance(c.get("mp3"), str) and isinstance(c.get("letter"), str):
                names[c["mp3"]] = f"Candidate {c['letter']}{cost}"
        return names
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _coach_name(folder_path: str) -> str | None:
    """The coach's name from its persona.md's settings block, else None."""
    try:
        with open(os.path.join(folder_path, "persona.md"), encoding="utf-8") as f:
            text = f.read()
        block = text.split("+++")[1] if text.startswith("+++") else ""
        name = tomllib.loads(block).get("name")
    except (OSError, IndexError, ValueError):
        return None
    return name.strip() if isinstance(name, str) and name.strip() else None


def new_audio(home: str, written: dict[str, str]) -> list[tuple[str, str]]:
    """(path, chat name) of each MP3 this turn made: the newest AUDIO_KEPT workouts or coach samples, then
    every candidate of an audition, in letter order. An MP3 the folder already held (`written`: an audition
    from an earlier turn) isn't one. A coach's sample is named for the coach ("Coach Miles's voice"), and left
    out when the turn also made a workout: the coach was made during that build, and the workout is its voice."""
    found, candidates = [], []
    for top in ("workouts", "coaches"):   # a workout, or a coach's voice sample made at setup or a keep
        for dirpath, _, files in os.walk(os.path.join(home, top)):
            for f in files:
                path = os.path.join(dirpath, f)
                rel = os.path.relpath(path, home).replace(os.sep, "/")
                if not f.endswith(".mp3") or ".web-" in f or rel in written:
                    continue
                (candidates if rel.startswith(folder.AUDITIONS) else found).append(path)
    found.sort(key=os.path.getmtime, reverse=True)
    out = []
    kept = found[:AUDIO_KEPT]
    workout = any(os.path.basename(p) != "sample.mp3" for p in kept)
    for path in kept:
        if os.path.basename(path) != "sample.mp3":
            out.append((path, os.path.basename(path)[:-4]))
        elif not workout:
            where = os.path.dirname(path)
            name = _coach_name(where)
            out.append((path, f"{name}'s voice" if name else f"{os.path.basename(where)}: voice sample"))
    by_audition: dict[str, list[str]] = {}
    for path in sorted(candidates):
        by_audition.setdefault(os.path.dirname(path), []).append(os.path.basename(path))
    named = []
    for where, mp3s in sorted(by_audition.items()):
        names = _candidate_names(where)   # in letter order
        listed = [m for m in names if m in mp3s] + [m for m in mp3s if m not in names]
        named += [(os.path.join(where, m), names.get(m, "Voice candidate")) for m in listed]
    return out + named


def _build_id(mp3: str) -> str | None:
    """The build_id in the build record beside a workout's MP3 (<name>.build.json), or None."""
    import json
    try:
        with open(mp3[:-4] + ".build.json", encoding="utf-8") as f:
            found = json.load(f).get("build_id")
    except (OSError, ValueError, AttributeError):
        return None
    return found if isinstance(found, str) and found else None


def _keep_audio(ctx: Ctx, written: dict[str, str], done: set[str] | None = None) -> list[dict]:
    """The MP3s this turn made (new_audio), kept for the listener (a workout's until five newer ones replace
    it), less those in `done` (kept
    already this turn; each kept one is added to it). Committed now, so the chat can link them as soon as
    the turn is saved."""
    kept, now = [], []
    done = set() if done is None else done
    try:
        for path, name in new_audio(ctx.home, written):
            if path in done:
                continue
            now.append(path)
            with open(path, "rb") as f:
                body = f.read(media.MAX_BYTES + 1)
            try:
                build = _build_id(path)
                kept.append(media.put(ctx.conn, ctx.uk, name, body, build))
            except ValueError:
                continue
            # a workout's recording, made and stored: its minutes are spent, in the same transaction. A hold the
            # sweep handed back (this turn reaped while it ran) is held again; past the balance the listener
            # still gets the recording, and the log says it went unpaid
            if build and not minutes.keep(ctx.conn, ctx.uk.user_id, ctx.job_id):
                print(f"worker: job {ctx.job_id} kept a recording whose minutes were handed back and no longer "
                      "covered", file=sys.stderr, flush=True)
        if kept:
            ctx.conn.commit()
    except BaseException:   # nothing counted as kept: a retry (ctx.retrying) keeps them all again
        _quietly_rollback(ctx.conn)
        raise
    done.update(now)
    if kept:
        ctx.say("step", text="Your audio is ready", failed=False)
    return kept


def _step(ctx: Ctx, text: str, tool: str, code: int | None, step: int | None = None, think: bool = False) -> None:
    """One step of a turn, live in the chat (a sealed job event) and in the worker's log (the tool and its
    exit code only, never what it read or wrote). With a step id, the step is said as it starts (code None:
    state "running") and again under the same id as it ends ("done" or "failed"); an event without an id, as
    before 0.25.2, is a step already done."""
    failed = code not in (0, None)
    if step is None:
        ctx.say("step", text=text, failed=failed)
        return
    if code is None:   # a running step said again (a recording's "18 of 40") keeps the time it began
        ctx.started.setdefault(step, time.monotonic())
    else:
        began = ctx.started.pop(step, None)
        took = f" {time.monotonic() - began:.1f}s" if began is not None else ""
        # how long the model thought, and each tool's exit: the turn's timeline, never what it read or wrote
        line = f"think{' failed' if failed else ''}{took}" if think else f"{tool} exit {code}{took}"
        print(f"worker: job {ctx.job_id} {line}", file=sys.stderr, flush=True)
    kind = codes.step_kind(text, tool, think)
    ctx.say("step", text=text, failed=failed, id=step,
            state="running" if code is None else "failed" if failed else "done", **({"think": True} if think else {}),
            **({"kind": kind} if kind else {}))


def turn(ctx: Ctx) -> dict:
    """One agent turn on the user's folder and the site's language model, saved to their conversation. A scheduled
    turn wakes its conversation first, on the listener's clock as it is now."""
    args = ctx.args
    cid = args.get("conversation_id") if isinstance(args, dict) else None
    if type(cid) is not int:
        raise JobFailed("invalid request: needs conversation_id, line, answer, today and now")
    ctx.conversation_id = cid
    if args.get("scheduled") is True and type(args.get("offset")) is int:
        today, now = turns.local_clock(args["offset"])
        ctx.args = args = dict(args, today=today, now=now)
        woke = conversations.wake(ctx.conn, ctx.uk, cid, ctx.job_id)
        due = jobs.due_at(ctx.conn, ctx.job_id)
        ctx.conn.commit()
        if not woke:
            raise JobFailed("the conversation moved on")   # cancelled, or changed, as the turn was claimed
        if due is not None:   # how early the run starts, for tuning its lead (the log, never the page)
            late = (datetime.datetime.now(datetime.timezone.utc) - due).total_seconds()
            print(f"worker: job {ctx.job_id} scheduled turn began {late:.0f}s after it was due", file=sys.stderr, flush=True)
    try:
        conv = conversations.load(ctx.conn, ctx.uk, cid)
    except LookupError:
        conv = None
    ctx.conn.commit()
    if conv is None or conv.state != "working" or conv.job_id != ctx.job_id:
        raise JobFailed("the conversation moved on")   # another job's turn, or none
    kept: list[dict] = []   # audio the turn has kept so far: a turn that fails after its recording still shows it
    try:
        done = _turn(ctx, conv, kept)
    except _Stop as e:
        _settle(ctx)
        _fail_conversation(ctx, conv, e.message, kept)
        raise JobFailed(e.message, code=e.code) from None
    except Exception:
        _settle(ctx)
        try:
            _fail_conversation(ctx, conv, UNEXPECTED, kept)
        except Exception:  # noqa: BLE001 - the connection may be what broke; the first error is the one to log
            ctx.conn.rollback()
        raise   # run_one logs its type only
    _settle(ctx)
    return done


def _turn(ctx: Ctx, conv: conversations.Conversation, kept: list[dict] | None = None) -> dict:
    from pydantic_ai.exceptions import UsageLimitExceeded   # pydantic-ai only in the jobs that use it
    from . import agent   # agent imports this module
    line, answer, today, now = _turn_request(ctx.args)
    # the kit photos the line carried, deleted as they're read: from here they live only in this turn's memory
    kit = photos.take(ctx.conn, ctx.uk, ctx.job_id)
    picked = prefs.coach(ctx.conn, ctx.uk)
    auto = prefs.auto_record(ctx.conn, ctx.uk)
    ctx.conn.commit()
    model = _model(ctx)

    ctx.say("folder")
    files = store.read_all(ctx.conn, ctx.uk)
    ctx.conn.commit()
    base = {path: version for path, (version, _) in files.items()}
    written = folder.materialize(hosted.engine_files({path: body for path, (_, body) in files.items()}), ctx.home)
    ctx.builds_before = costs.builds_lines(ctx.home)
    zone = listener_zone(now)   # the engine's clock is the listener's: the brief's time, today's date for the menu
    deps = agent.Deps(engine_root=ctx.settings.engine_root, home=ctx.home, writers=ctx.settings.writers,
                      keys=dict(ctx.keys, **({"TZ": zone} if zone else {})), today=today,
                      now=now, say=lambda text, tool, code, step=None, think=False: _step(ctx, text, tool, code, step, think),
                      cancel=ctx.cancel, picked=picked, event=lambda stage, **fields: ctx.say(stage, **fields),
                      voiced=bool(ctx.keys.get(hosted.URL_VAR)),
                      log=lambda text: print(f"worker: job {ctx.job_id} {text}", file=sys.stderr, flush=True))
    deps.model_for = _writer_models(ctx)
    model.phase = lambda: deps.phase   # each request's item says the turn's phase as it was asked
    deps.setup = agent.needs_setup(ctx.home) or agent.wants_setup(line)   # the setup skill comes too
    opening = next((x.get("text") for x in conv.lines if x.get("role") == "user"), None)
    # a topics job (topics add, or trending ideas): a light turn, with no workout skill, web search or feeds
    deps.topics = agent.topics_job(opening, line) and not agent.needs_setup(ctx.home)
    # and the coach skill only while an old audition waits to be closed: coaches are chosen in the gallery
    # here, never made (since 0.46.2), and the skill's text would steer the agent to an audition
    deps.coach = agent.audition_open(ctx.home)
    record = ctx.args.get("record") is True   # the listener pressed Record: the offer is approved
    deps.approved = conv.offer if record else None
    agent.carry_log(deps, conv.offer, record)   # a revision's new offer keeps the session's log
    deps.chars_left = ctx.settings.daily_chars - spend.used(ctx.conn, ctx.uk, today)
    deps.auto_record = auto and not record
    # a new listener's first screen said that their first workout records as soon as it's written, where its script
    # goes and what it costs: that one records with no Record card, once (this conversation's first recording)
    if agent.about_me(opening) and not record and not any(isinstance(x, dict) and x.get("audio") for x in conv.lines):
        deps.auto_record = True
    deps.later = conv.later if conv.later and not conv.offer else None
    if ctx.args.get("scheduled") is True:   # "Schedule it" approved one recording, up to its ceiling
        deps.scheduled_run = True
        deps.auto_record = not record
        deps.ceiling = int((conv.later or {}).get("ceiling_chars") or 0) or None

    reserved = [0]   # characters this turn has reserved already: a script recorded again (its build failed) adds
                     # only what it speaks beyond them, and its minutes become the turn's one hold (minutes.hold)

    def reserve(chars: int) -> bool:
        """Today's allowance, reserved for a recording made without the Record button (as its endpoint does), and
        its minutes held with it, both or neither. Says which refused (deps.allowance_refused, minutes_refused); a
        failure here is neither, and is logged."""
        with ctx.db_lock:
            try:
                more = max(0, chars - reserved[0])
                if not spend.reserve(ctx.conn, ctx.uk, today, more, ctx.settings.daily_chars):
                    _quietly_rollback(ctx.conn)
                    deps.allowance_refused = True
                    return False
                offer = deps.offer or {}
                if not minutes.hold(ctx.conn, ctx.uk.user_id, ctx.job_id, minutes.for_offer(offer),
                                    minutes.offer_tag(ctx.uk, offer)):
                    _quietly_rollback(ctx.conn)   # the allowance too
                    deps.minutes_refused = True
                    return False
                ctx.conn.commit()
                reserved[0] += more
                return True
            except Exception as e:  # noqa: BLE001 - then the Record button is offered, as without the setting
                _quietly_rollback(ctx.conn)
                log.failure(f"job {ctx.job_id} reserving a recording failed", e)
                return False
    deps.reserve = reserve
    # re-recording pays only for changes; a turn that may record on its own needs them too
    clips = clipcache.load(ctx.conn, ctx.uk, ctx.home) if record or deps.auto_record else None
    if clips is None:   # a writing turn still plans by the coach's measured pace
        clipcache.load_pace(ctx.conn, ctx.uk, ctx.home)
    ctx.conn.commit()
    kept = [] if kept is None else kept
    kept_paths: set[str] = set()

    def checkpoint() -> None:
        """What the recording made, kept now (the files written back, the clips, the MP3), so a turn
        that later stops or fails loses none of it: the coach designed for it, above all, paid for once. A dropped
        connection is opened again and the save made once more (ctx.retrying)."""
        changes = folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK)

        def save() -> set:
            try:
                got = set(store.write_back(ctx.conn, ctx.uk, changes, base))
                if clips is not None:
                    clipcache.save(ctx.conn, ctx.uk, ctx.home, clips)
                ctx.conn.commit()
                return got
            except BaseException:
                _quietly_rollback(ctx.conn)
                raise
        try:
            conflicts = ctx.retrying(save)
        except Exception as e:  # noqa: BLE001 - the turn's own save at the end tries again
            log.failure(f"job {ctx.job_id} checkpoint failed", e)
            return
        for path, body in changes.items():   # what the end of the turn compares against from here on
            if path in conflicts:
                continue
            if body is None:
                written.pop(path, None)
                base.pop(path, None)
            else:
                written[path] = folder.digest(body)
                base[path] = base.get(path, 0) + 1
        if clips is not None:
            clips.update(clipcache.current(ctx.home))
        with ctx.db_lock:
            kept.extend(ctx.retrying(lambda: _keep_audio(ctx, written, kept_paths)))
    deps.checkpoint = checkpoint

    def keep_clips() -> None:
        """A recording that stopped or failed partway still paid for each clip it made: kept, so the next
        recording sends only what's missing."""
        if clips is None:
            return
        try:
            ctx.retrying(lambda: _save_clips(ctx, clips))
        except Exception as e:  # noqa: BLE001 - the turn has failed already; this only saves money next time
            log.failure(f"job {ctx.job_id} keeping clips failed", e)
    ctx.say("thinking")
    # a history that's only the site's topics opener: the first turn that reads step 1, should it now be a workout
    first = conv.history is None or agent.only_opener(conv.history)
    background = ThreadPoolExecutor(max_workers=1)
    sheet = os.path.join(ctx.home, "workouts", "research", "daily", f"{today}-feeds.md")
    # the check-in is answered (or, a set-up listener's workout request from the page's sentence, needs none):
    # research begins now, while the model reads
    begin = not first or (agent.intent(line) == "workout" and not agent.needs_setup(ctx.home))
    if begin and not deps.topics and not record and not os.path.exists(sheet):   # a Record press writes nothing
        deps.feeds = agent.start_feeds(deps, background)
    try:
        context = None
        if deps.topics:   # what a topics job reads, in place of step 1
            context = agent.topics_context(ctx.home)
        elif first and line:
            try:
                context = agent.prefetch(deps, line)
            except Exception as e:  # noqa: BLE001 - without it the model reads step 1 itself
                log.failure(f"job {ctx.job_id} prefetch failed", e)
        if ctx.args.get("photos") and not kit:   # sent, but swept before the turn began (an hour in the queue)
            note = ("The listener sent photos of their kit with this message, but they weren't kept long enough to "
                    "reach you. Say so in a line and ask them to add them again, or to list the kit.")
            context = f"{context}\n\n{note}" if context else note
        if deps.later and not deps.scheduled_run and first:   # the page's picked time, said plainly for the check-in
            note = (f"This workout is for later: {turns.said_when(deps.later.get('local', ''))}, the listener's time. Do the "
                    "check-in now; once nothing's left to ask, call schedule_workout and end your turn with the plan "
                    "in a line. The brief, the research and the script come fifteen minutes before their time.")
            context = f"{context}\n\n{note}" if context else note
        began = time.monotonic()
        if conv.history is None and deps.topics and agent.BARE_TOPICS.search(line or ""):
            outcome = agent.opener_turn(line)   # "What's on your mind?": no model request to ask it
        else:
            outcome = agent.run_turn(model, deps, conv.history, line, answer, context=context, kit=kit)
        u = outcome.usage
        print(f"worker: job {ctx.job_id} turn {time.monotonic() - began:.1f}s, {u.get('requests')} model requests, "
              f"{u.get('input_tokens')} tokens in, {u.get('output_tokens')} out, {u.get('searches', 0)} web searches"
              + (f", ${float(ctx.meter.usd):.4f} over {ctx.meter.replies} priced replies" if ctx.meter is not None
                 else ""),
              file=sys.stderr, flush=True)
    except agent.TurnError as e:
        keep_clips()
        raise _Stop({agent.NOT_OPEN: ANSWER_NOT_OPEN, agent.TIMED_OUT: TOO_LONG,
                     agent.STOPPED: ctx.why_stopped()}.get(e.reason, CANT_FINISH)) from None
    except UsageLimitExceeded:
        keep_clips()
        raise _Stop(TOO_LONG) from None
    except Exception as e:  # noqa: BLE001 - a provider's failure; only explain's words go anywhere
        log.failure(f"job {ctx.job_id} turn stopped", e)
        keep_clips()
        raise _writer_stop(ctx, e) from None
    finally:
        background.shutdown(wait=True)   # feeds writes into the folder: done before it's harvested or removed

    if clips is not None:
        ctx.retrying(lambda: _save_clips(ctx, clips))
    lines = conv.lines if outcome.reply is None else _agent_line(conv, outcome.reply)
    kept.extend(ctx.retrying(lambda: _keep_audio(ctx, written, kept_paths)))
    for audio in kept:
        lines = lines + [{"role": "agent", "text": "", "audio": audio}]
    later = conv.later
    if deps.schedule and not deps.scheduled_run:   # the check-in is done: the plan's estimate, for Schedule it
        later = dict(conv.later or {}, **deps.schedule)
    elif deps.scheduled_run:   # written (and recorded, or priced for the Record button): the page opens it on return
        later = dict({k: v for k, v in (conv.later or {}).items() if k in ("at", "local", "due")}, done=True)
    done = dataclasses.replace(conv, state="waiting" if outcome.question else "idle", later=later,
                               history=outcome.history_json, lines=lines, question=outcome.question,
                               plan=outcome.plan, stem=outcome.stem, offer=deps.offer, asked=agent.asks(outcome.reply),
                               coach=deps.coach and not deps.coach_done)   # as returned: None after a failed brief

    def save_turn() -> None:
        if not conversations.save(ctx.conn, ctx.uk, done, conv.version):
            raise RuntimeError("the conversation moved on")   # complete rolls back; the job fails

    ctx.on_done = save_turn
    ctx.on_lost = lambda error: _fail_conversation(ctx, conv, error, kept)
    ctx.save(folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK), base)
    return {"conversation_id": conv.id, "state": done.state}


HANDLERS: dict[str, Callable[[Ctx], dict]] = {"brief": brief, "turn": turn, "enrich": enrich}


# ---- the loop ---------------------------------------------------------------------------------

class _Heartbeat(threading.Thread):
    """Marks one job alive every HEARTBEAT_EVERY seconds, on a connection of its own, and looks for the listener's
    Stop. A heartbeat that can't be written is tried again on a new connection, HEARTBEAT_TRIES times in all, well
    inside jobs.reap's two minutes (0.76.0: one error used to end it for good, the job spending on unwatched). When
    the job was no longer running, or every try failed, `lost` is set and the job is stopped (`cancel`): it may have
    been reaped, so its files are not written back, and nothing more is spent on it.

    `stopping` is the worker's own stop (SIGTERM, a deploy): a job still running DRAIN_SECONDS after it is stopped
    as Stop stops it, so it ends cleanly (clips kept, the conversation told) before the host kills the machine."""

    def __init__(self, connect: Callable[[], Any], job_id: int, cancel: threading.Event | None = None,
                 stopping: threading.Event | None = None):
        super().__init__(daemon=True, name=f"heartbeat-{job_id}")
        self.connect, self.job_id = connect, job_id
        self.halt, self.lost = threading.Event(), threading.Event()
        self.cancel = cancel if cancel is not None else threading.Event()   # set when the listener presses Stop
        self.stopping = stopping
        self.drained = threading.Event()   # set when the worker's stop ended the job

    def _beat(self, conn) -> tuple[Any, bool | None]:
        """(the connection, whether the job is still running), or (None, None) after HEARTBEAT_TRIES failures."""
        for attempt in range(HEARTBEAT_TRIES):
            try:
                if conn is None:
                    conn = self.connect()
                if not self.cancel.is_set() and jobs.stop_requested(conn, self.job_id):
                    self.cancel.set()
                return conn, jobs.heartbeat(conn, self.job_id)
            except Exception as e:  # noqa: BLE001 - tried again on a new connection; only the type is logged
                print(f"worker: heartbeat for job {self.job_id} failed ({type(e).__name__}), try {attempt + 1} of "
                      f"{HEARTBEAT_TRIES}", file=sys.stderr, flush=True)
                _quietly_close(conn)
                conn = None
                if self.halt.wait(HEARTBEAT_RETRY_WAIT):
                    return None, True   # the job ended meanwhile
        return None, None

    def run(self) -> None:
        conn = None
        try:
            waited, step = 0.0, min(STOP_POLL, HEARTBEAT_EVERY)
            stop_at = None
            conn, alive = self._beat(None)
            while alive and not self.halt.wait(step):
                waited += step
                if self.stopping is not None and self.stopping.is_set() and not self.cancel.is_set():
                    stop_at = stop_at or time.monotonic() + DRAIN_SECONDS
                    if time.monotonic() >= stop_at:
                        print(f"worker: job {self.job_id} still running {DRAIN_SECONDS}s after the worker was "
                              "told to stop: stopping it", file=sys.stderr, flush=True)
                        self.drained.set()
                        self.cancel.set()
                if waited >= HEARTBEAT_EVERY:
                    waited = 0.0
                    conn, alive = self._beat(conn)
                elif conn is not None and not self.cancel.is_set():   # between beats, only the listener's Stop
                    try:
                        if jobs.stop_requested(conn, self.job_id):
                            self.cancel.set()
                    except Exception:  # noqa: BLE001 - the next beat opens a new connection
                        _quietly_close(conn)
                        conn = None
            if not alive and not self.halt.is_set():
                self.lost.set()
                self.cancel.set()   # nothing more is spent on a job whose result can't be kept
                print(f"worker: heartbeat for job {self.job_id} lost: "
                      + ("it was no longer running" if alive is False else "the database didn't answer"),
                      file=sys.stderr, flush=True)
        finally:
            _quietly_close(conn)

    def stop(self) -> None:
        """Stop it; a hung connect never blocks the worker for long (the thread is a daemon)."""
        self.halt.set()
        self.join(timeout=CONNECT_TIMEOUT + JOIN_SLACK)


SWEEP_EVERY = 60   # seconds between the main lane's sweeps of expired media, unused clips and finished jobs
SPEND_EVERY = 600  # seconds between readings of OpenRouter's own count of the site key's spend
_last_spend = [float("-inf")]
_last_sweep = [float("-inf")]


def _sweep_due() -> bool:
    """Whether the sweeps are due (at most once a SWEEP_EVERY, not on every five-second poll), marking them done."""
    now = time.monotonic()
    if now - _last_sweep[0] < SWEEP_EVERY:
        return False
    _last_sweep[0] = now
    return True


def run_one(conn, settings: config.Settings, connect: Callable[[], Any] | None = None, lane: str = "main",
            stopping: threading.Event | None = None, upkeep: bool | None = None) -> bool:
    """Reap stale jobs, claim one in `lane` and run it; whether a job ran. `connect` opens the heartbeat's
    own connection (default: settings.database_url), and the job's others. Only a lane with `upkeep` reaps and
    sweeps (the worker gives it to the quick lane, never busy long; called alone, the main lane has it).
    `stopping` is the worker's own stop: a job still running DRAIN_SECONDS after it is set is stopped."""
    _uv_cache()
    connect = connect or (lambda: psycopg.connect(settings.database_url, connect_timeout=CONNECT_TIMEOUT, **KEEPALIVES))
    if upkeep if upkeep is not None else lane == "main":
        jobs.reap(conn)
        if _sweep_due():
            media.sweep(conn)
            clipcache.prune(conn)
            if minutes.sweep(conn):   # holds a dead turn left: handed back
                conn.commit()
            if time.monotonic() - _last_spend[0] >= SPEND_EVERY:
                _last_spend[0] = time.monotonic()
                try:
                    if costs.read_spend(conn, settings.openrouter_key) is not None:
                        conn.commit()
                except Exception as e:  # noqa: BLE001 - the books miss a reading; the next one comes
                    _quietly_rollback(conn)
                    log.failure("reading OpenRouter's spend failed", e)
            gone = retention.sweep(conn)
            if any(gone.values()):
                print("worker: swept " + ", ".join(f"{n} {t}" for t, n in gone.items() if n), file=sys.stderr,
                      flush=True)
    job = jobs.claim(conn, lane)
    if job is None:
        return False
    cancel = threading.Event()
    beat = _Heartbeat(connect, job.id, cancel, stopping)
    beat.start()
    home = None
    uk = None
    ctx = None
    outcome = _Outcome(done=False)
    try:
        uk = store.user_key(conn, settings, job.user_id)
        args = jobs.args(conn, uk, job.id)
        conn.commit()
        home = tempfile.mkdtemp(prefix="wt-job-")
        handler = HANDLERS.get(job.kind)
        if handler is None:
            raise JobFailed("unknown job kind")
        ctx = Ctx(conn=conn, uk=uk, job_id=job.id, args=args, settings=settings, home=home, cancel=cancel,
                  connect=connect, lost=beat.lost, drained=beat.drained)
        ctx.keys = ctx.key_env()   # every handler passes ctx.keys as the engine's extra_env
        outcome = _Outcome(done=True, result=handler(ctx))
    except JobFailed as e:
        _quietly_rollback(ctx.conn if ctx else conn)
        outcome = _Outcome(done=False, error=e.error, detail=e.detail, code=e.code)
    except Exception as e:  # noqa: BLE001 - only the type is logged: the message may be personal
        _quietly_rollback(ctx.conn if ctx else conn)
        log.failure(f"job {job.id} stopped", e)
    finally:
        beat.stop()
        if home is not None:
            shutil.rmtree(home, ignore_errors=True)
    # the job is finished on a connection that works: the handler's own (a fresh one, if it had to open one), else
    # a new one when the database dropped it, so the job is failed or done now rather than reaped two minutes on
    work = ctx.conn if ctx is not None else conn
    if not _usable(work):
        try:
            work = connect()
            if ctx is not None:
                ctx.conn = work
                ctx.opened.append(work)
        except psycopg.Error:
            if ctx is not None:
                ctx.close()
            raise
    try:
        if outcome.done and beat.lost.is_set():
            print(f"worker: job {job.id} lost its heartbeat; nothing written back", file=sys.stderr)
            outcome = _Outcome(done=False, error="interrupted")
            _lost(work, job.id, ctx, "interrupted")
        if outcome.done:
            error = _complete(work, uk, job.id, outcome.result, ctx)
            if error is not None:
                _lost(work, job.id, ctx, error)
        elif not jobs.fail(work, uk, job.id, outcome.error, outcome.detail if uk is not None else None,
                           code=outcome.code):
            print(f"worker: job {job.id} was no longer running", file=sys.stderr)
    finally:
        if ctx is not None:
            ctx.close()
        elif work is not conn:
            _quietly_close(work)
    return True


def _complete(conn, uk, job_id: int, result: dict, ctx: Ctx) -> str | None:
    """Run the handler's on_done, write back its files and mark the job done, in one transaction, only
    while it is running. None when it was; else the job's error."""
    def apply() -> list[dict]:
        if ctx.on_done is not None:
            ctx.on_done()
        if ctx.pending is None:
            return []
        conflicts = store.write_back(conn, uk, *ctx.pending)
        return [{"stage": "saved", "conflicts": conflicts}]
    done = False
    try:
        done = jobs.complete(conn, uk, job_id, result, apply)
    except Exception as e:  # noqa: BLE001 - only the type is logged: the message may be personal
        log.failure(f"job {job_id} stopped", e)
        jobs.fail(conn, uk, job_id, UNEXPECTED)
        return UNEXPECTED
    if not done:
        print(f"worker: job {job_id} was no longer running", file=sys.stderr)
        return "interrupted"   # reaped: jobs.reap's word
    return None


def _lost(conn, job_id: int, ctx: Ctx | None, error: str) -> None:
    """The handler's on_lost with the job's error, committed, for a job that returned but was never
    marked done."""
    conn.rollback()
    if ctx is None or ctx.on_lost is None:
        return
    try:
        ctx.on_lost(error)
        conn.commit()
    except Exception as e:  # noqa: BLE001 - only the type is logged
        conn.rollback()
        log.failure(f"job {job_id} couldn't record the loss", e)


def main() -> int:
    try:
        settings = config.load(os.environ)
    except config.ConfigError as e:
        print(f"worker: {e}", file=sys.stderr)
        return 2
    engine.not_dumpable()   # Linux: the engine child can't read our environment via /proc
    _uv_cache()
    enginelib.lists(settings.engine_root)
    stopping = threading.Event()
    stopped_at = [float("inf")]

    def stop(*_) -> None:
        stopped_at[0] = min(stopped_at[0], time.monotonic())
        stopping.set()
    signal.signal(signal.SIGTERM, stop)
    try:
        if not db.wait_for_migrations(lambda: psycopg.connect(settings.database_url,
                                                              connect_timeout=CONNECT_TIMEOUT),
                                      stop=stopping):
            return 0
    except db.MigrationsPending as e:
        print(f"worker: {e}", file=sys.stderr)
        return 3
    *others, last = lanes(settings)
    threads = [threading.Thread(target=_lane, args=(settings, stopping, lane, upkeep), daemon=True, name=name)
               for name, lane, upkeep in others]
    for t in threads:
        t.start()
    _lane(settings, stopping, last[1], last[2])   # the last main slot, on this thread
    # the other loops' jobs finish too: a deploy's drain stops each DRAIN_SECONDS after SIGTERM, inside fly.toml's
    # kill_timeout, so none is cut off for reap to find
    deadline = stopped_at[0] + DRAIN_SECONDS + STOP_SLACK
    for t in threads:
        t.join(timeout=max(0.0, deadline - time.monotonic()))
    return 0


def lanes(settings: config.Settings) -> list[tuple[str, str, bool]]:
    """(thread name, lane, whether it reaps and sweeps) of each loop the worker runs: the quick lane (no job kind
    of its own just now: it reaps and sweeps), enrichment's own, and settings.worker_slots main-lane loops (0.77.0), so one listener's
    recording never holds up another's turn."""
    return [("quick-lane", "quick", True), ("enrich-lane", "enrich", False),
            *((f"main-{n}", "main", False) for n in range(1, settings.worker_slots + 1))]


def _lane(settings: config.Settings, stopping: threading.Event, lane: str, upkeep: bool | None = None) -> None:
    """A lane's loop, run again after anything that stops it (logged, by type), until `stopping`: the main lane too
    (0.76.0), so one unexpected error never ends the worker with everyone's jobs left queued."""
    while not stopping.is_set():
        try:
            serve(settings, stopping, lane=lane, **({} if upkeep is None else {"upkeep": upkeep}))
        except Exception as e:  # noqa: BLE001 - only the type: the message may be personal
            log.failure(f"the {lane} lane stopped, starting it again", e)
            stopping.wait(RECONNECT_WAIT)


def serve(settings: config.Settings, stopping: threading.Event, connect: Callable[[config.Settings], tuple] | None = None,
          run: Callable[..., bool] | None = None, lane: str = "main", upkeep: bool | None = None) -> None:
    """Run jobs until `stopping` is set, waiting on NOTIFY between them. When the database closes the
    connection (it does, about hourly), it reconnects rather than exiting; a job running then fails as
    any interrupted job does."""
    connect = connect or _connect
    run = run or functools.partial(run_one, stopping=stopping)
    conn = listen = None
    opened = 0.0
    try:
        while not stopping.is_set():
            try:
                # a connection a job had to replace, or one old enough that the database may close it mid-job, is
                # opened again now, between jobs (0.76.0)
                if conn is not None and (not _usable(conn) or time.monotonic() - opened > MAX_CONNECTION_AGE):
                    _close(conn, listen)
                    conn = listen = None
                if conn is None:
                    conn, listen = connect(settings)
                    opened = time.monotonic()
                kw = {**({"lane": lane} if lane != "main" else {}), **({} if upkeep is None else {"upkeep": upkeep})}
                if run(conn, settings, **kw):
                    continue
                for _ in listen.notifies(timeout=IDLE_WAIT, stop_after=1):
                    pass
            except psycopg.OperationalError as e:   # the database closed the connection (it does, about hourly)
                print(f"worker: lost the database ({type(e).__name__}); reconnecting", file=sys.stderr, flush=True)
                _close(conn, listen)
                conn = listen = None
                stopping.wait(RECONNECT_WAIT)
    finally:
        _close(conn, listen)


def _connect(settings: config.Settings) -> tuple:
    """The worker's connection and its listening one (autocommit, on jobs_queued)."""
    conn = psycopg.connect(settings.database_url, connect_timeout=CONNECT_TIMEOUT, **KEEPALIVES)
    try:
        listen = psycopg.connect(settings.database_url, autocommit=True, connect_timeout=CONNECT_TIMEOUT, **KEEPALIVES)
        listen.execute("listen jobs_queued")
    except BaseException:
        conn.close()
        raise
    return conn, listen


def _close(*conns) -> None:
    for c in conns:
        if c is not None:
            try:
                c.close()
            except Exception:  # noqa: BLE001 - a dead connection may not close cleanly
                pass


if __name__ == "__main__":
    sys.exit(main())
