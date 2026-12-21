"""A running job's heartbeat (0.111.2, out of worker.py): a thread that marks the job alive on a connection of its
own, notices the listener's Stop, and stops a job still running long after the worker was told to stop."""
import threading
import time
from typing import Any, Callable

from . import jobs, log
from .jobctx import _quietly_close

HEARTBEAT_EVERY = 15      # seconds; jobs.reap fails a job silent for 120
HEARTBEAT_TRIES = 3       # a heartbeat that fails is tried again on a new connection, this many tries in all
HEARTBEAT_RETRY_WAIT = 5  # seconds between those tries: all of them well inside reap's 120
# seconds a job may run on after the worker is told to stop (SIGTERM, a deploy) before it's stopped as Stop does:
# fly.toml's kill_timeout (300) less a minute for it to end cleanly
DRAIN_SECONDS = 240
STOP_POLL = 2             # seconds between the heartbeat's looks for the listener's Stop
CONNECT_TIMEOUT = 10      # seconds, for the heartbeat's connection
JOIN_SLACK = 5            # seconds past CONNECT_TIMEOUT that stopping the heartbeat may wait


class Heartbeat(threading.Thread):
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
