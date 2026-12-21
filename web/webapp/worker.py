"""The worker: claims a job, runs its handler in a temporary folder, finishes or fails it. This is the loop (lanes,
heartbeat, upkeep, shutdown); each job kind is a module of handlers/, and what they work with is jobctx.py (0.111.0).

    python -m webapp.worker        (with DATABASE_URL, HARMONICFITNESS_MASTER_KEY, HARMONICFITNESS_BASE_URL in the environment)

A user's files are touched only through `engine.run` in that user's own temporary folder, which is
removed whatever happens; this process never reads or writes anyone's context as the engine would.
Before importing any engine module (for the session goals and kit presets) the worker points
HARMONICFITNESS_HOME at a folder that doesn't exist, so the engine's libraries never find a real `me/`.
"""
import functools
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

import psycopg

from . import clipcache, config, costs, db, engine, enginelib, jobs, log, media, minutes, retention, store
from . import folder  # noqa: F401 - the tests reach it through here
from .handlers.brief import brief
from .handlers.enrich import enrich
from .handlers.turn import turn
from .jobctx import (  # noqa: F401 - Ctx, JobFailed, RESTARTED and _record_costs are reached through here
    Ctx, JobFailed, RESTARTED, UNEXPECTED, _record_costs, _quietly_close, _quietly_rollback, _usable)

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


@dataclass(frozen=True)
class _Outcome:
    """How a job's handler ended: done with its result, or failed with JobFailed's words, detail and code."""
    done: bool
    result: dict | None = None
    error: str = "the job stopped unexpectedly"
    detail: dict | None = None
    code: str | None = None


# ---- the engine's own lists -------------------------------------------------------------------

def _uv_cache() -> None:
    """uv's cache outside every user's folder (the engine runs with HOME set to one)."""
    os.environ.setdefault("UV_CACHE_DIR", os.path.join(tempfile.gettempdir(), "wt-uv-cache"))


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
                log.event(f"worker: heartbeat for job {self.job_id} failed ({type(e).__name__}), try {attempt + 1} of "
                      f"{HEARTBEAT_TRIES}")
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
                        log.event(f"worker: job {self.job_id} still running {DRAIN_SECONDS}s after the worker was "
                              "told to stop: stopping it")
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
                log.event(f"worker: heartbeat for job {self.job_id} lost: "
                          + ("it was no longer running" if alive is False else "the database didn't answer"), "warning")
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
                log.event("worker: swept " + ", ".join(f"{n} {t}" for t, n in gone.items() if n))
    job = jobs.claim(conn, lane)
    if job is None:
        return False
    with log.bound(job=job.id):   # every line from here, and the engine and voice service it calls, carries the job
        _run_claimed(conn, settings, connect, job, stopping)
    return True


def _run_claimed(conn, settings: config.Settings, connect: Callable[[], Any], job: jobs.Job,
                 stopping: threading.Event | None) -> None:
    """Run a claimed job and write back how it ended."""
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
            log.event(f"worker: job {job.id} lost its heartbeat; nothing written back")
            outcome = _Outcome(done=False, error="interrupted")
            _lost(work, job.id, ctx, "interrupted")
        if outcome.done:
            error = _complete(work, uk, job.id, outcome.result, ctx)
            if error is not None:
                _lost(work, job.id, ctx, error)
        elif not jobs.fail(work, uk, job.id, outcome.error, outcome.detail if uk is not None else None,
                           code=outcome.code):
            log.event(f"worker: job {job.id} was no longer running")
    finally:
        if ctx is not None:
            ctx.close()
        elif work is not conn:
            _quietly_close(work)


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
        log.event(f"worker: job {job_id} was no longer running")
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
        log.event(f"worker: {e}")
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
        log.event(f"worker: {e}")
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
                log.event(f"worker: lost the database ({type(e).__name__}); reconnecting")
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
