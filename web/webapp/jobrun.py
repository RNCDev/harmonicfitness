"""Running one job (0.111.2, out of worker.py): claim it, run its handler (handlers/) in a temporary folder with a
heartbeat beside it, then mark it done, with what it changed written back, or failed. The loop that calls this is
worker.py."""
import os
import shutil
import tempfile
import threading
from dataclasses import dataclass
from typing import Any, Callable

import psycopg

from . import config, jobs, log, store
from . import upkeep as upkeep_
from .handlers.brief import brief
from .handlers.enrich import enrich
from .handlers.turn import turn
from .heartbeat import CONNECT_TIMEOUT, Heartbeat
from .jobctx import Ctx, JobFailed, UNEXPECTED, _quietly_close, _quietly_rollback, _usable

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


def _uv_cache() -> None:
    """uv's cache outside every user's folder (the engine runs with HOME set to one)."""
    os.environ.setdefault("UV_CACHE_DIR", os.path.join(tempfile.gettempdir(), "wt-uv-cache"))


HANDLERS: dict[str, Callable[[Ctx], dict]] = {"brief": brief, "turn": turn, "enrich": enrich}


def run_one(conn, settings: config.Settings, connect: Callable[[], Any] | None = None, lane: str = "main",
            stopping: threading.Event | None = None, upkeep: bool | None = None) -> bool:
    """Reap stale jobs, claim one in `lane` and run it; whether a job ran. `connect` opens the heartbeat's
    own connection (default: settings.database_url), and the job's others. Only a lane with `upkeep` reaps and
    sweeps (the worker gives it to the quick lane, never busy long; called alone, the main lane has it).
    `stopping` is the worker's own stop: a job still running DRAIN_SECONDS after it is set is stopped."""
    _uv_cache()
    connect = connect or (lambda: psycopg.connect(settings.database_url, connect_timeout=CONNECT_TIMEOUT, **KEEPALIVES))
    if upkeep if upkeep is not None else lane == "main":
        upkeep_.run(conn, settings)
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
    beat = Heartbeat(connect, job.id, cancel, stopping)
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
