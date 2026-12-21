"""The worker: claims a job, runs its handler in a temporary folder, finishes or fails it. This is its loop (the
lanes, each on a connection kept fresh, and the shutdown); one job's run is jobrun.py, its heartbeat heartbeat.py, the
sweeps upkeep.py (0.111.2), each job kind a module of handlers/ and what they work with jobctx.py (0.111.0).

    python -m webapp.worker        (with DATABASE_URL, HARMONICFITNESS_MASTER_KEY, HARMONICFITNESS_BASE_URL in the environment)

A user's files are touched only through `engine.run` in that user's own temporary folder, which is
removed whatever happens; this process never reads or writes anyone's context as the engine would.
Before importing any engine module (for the session goals and kit presets) the worker points
HARMONICFITNESS_HOME at a folder that doesn't exist, so the engine's libraries never find a real `me/`.
"""
import functools
import os
import signal
import sys
import threading
import time
from typing import Callable

import psycopg

from . import config, db, engine, enginelib, log
from . import folder, store  # noqa: F401 - the tests reach them through here
from .heartbeat import CONNECT_TIMEOUT, DRAIN_SECONDS
from .jobctx import Ctx, JobFailed, RESTARTED, _record_costs, _usable  # noqa: F401 - reached through here
from .jobrun import HANDLERS, KEEPALIVES, _uv_cache, run_one  # noqa: F401 - HANDLERS is reached through here

STOP_SLACK = 45           # seconds past DRAIN_SECONDS a stopping worker waits for its other loops' jobs to end
IDLE_WAIT = 5             # seconds to wait for NOTIFY jobs_queued before polling again
RECONNECT_WAIT = 2        # seconds before reconnecting after the database closed the worker's connection
MAX_CONNECTION_AGE = 20 * 60   # seconds a lane keeps its connection before opening another, between jobs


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
