"""What a job's handler works with (0.111.0, out of worker.py): its context (Ctx: the connection, the listener's
key, the job's args, its folder and its events), the words a stopped job ends on, the model it writes with and how
what that model cost is recorded. The handlers (handlers/) and the worker's loop (worker.py) both use it; it uses
neither."""
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable

import psycopg

from . import config, costs, hosted, jobs, log, minutes, providers, store, turns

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
            log.event(f"worker: job {self.job_id} couldn't send a progress line")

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
                log.event(f"worker: job {self.job_id} lost the database mid-way; saving again on a new connection")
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
        address and token, which speak (when it has one), or, when the site speaks with HeyGen's or Qwen's voices on that same key,
        the setting that says so; and nothing else. engine.run scrubs each from what the
        engine prints, as the engine's own redact does the token."""
        env = {hosted.KEY_VAR: self.settings.openrouter_key}
        if self.settings.voice in hosted.ROUTED:
            env[hosted.SITE_VOICE_VAR] = self.settings.voice
        elif self.settings.voice == "phonon":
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
            log.event(f"worker: job {ctx.job_id} handed back {back} minutes")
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


def _today(today: object) -> str:
    """turns.day, with what it refuses as a job that fails with its words."""
    try:
        return turns.day(today)
    except turns.Invalid as e:
        raise JobFailed(e.message) from None


def _writer_stop(ctx: "Ctx", e: Exception) -> "_Stop":
    """The writer's failure: the account that failed is the site's own, so the listener is told only that it's
    down (the log has the kind, for the maintainer)."""
    log.event(f"worker: job {ctx.job_id} the site's own account failed: {providers.explain(hosted.SERVICE, e).kind}")
    return _Stop(hosted.DOWN)
