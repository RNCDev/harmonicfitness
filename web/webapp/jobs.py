"""The job queue: one table, claimed with FOR UPDATE SKIP LOCKED.

A job's args, result and events are JSON sealed with its user's data key; `error` is plain text
and holds only wording of the web layer's own (never the engine's output or anything personal).
The database keeps one running job per user in each lane (the partial unique indexes one_running_job_per_user,
one_running_enrich_per_user for enrichment's own lane, migration 015, and one_running_quick_per_user for the quick
lane, migration 023).
A job that dies is failed by `reap`, never requeued: it may already have reached a paid service.

Transactions: as everywhere in webapp/, a function that reads or writes data never commits or rolls back; its
caller owns the transaction (a route's routes.state.tx). `add` queues a job in the caller's transaction, so a job
and what it belongs to commit together; so do cancel_queued and request_stop. The exceptions are the queue's
single-step units of work, which the worker loop calls one at a time: claim, heartbeat, stop_requested, finish,
fail, reap, event and complete each commit their own work (through _done, or as they go). The readers (args,
result, events, status, due_at) run in the caller's transaction.
"""
import json
from dataclasses import dataclass
from typing import Callable
from uuid import UUID

import psycopg

from . import crypto, log
from .refusals import NotFound, QueueFull
from .store import UserKey

MAX_QUEUED = 3            # queued jobs a user may have at once (a guard against a stuck button)


@dataclass(frozen=True)
class Job:
    id: int
    user_id: UUID
    kind: str


def _aad(uk: UserKey, job_id: int, what: str) -> bytes:
    return f"{uk.user_id}:jobs:{job_id}:{what}".encode()


def _event_aad(uk: UserKey, job_id: int) -> bytes:
    return f"{uk.user_id}:job_events:{job_id}".encode()


def _seal(uk: UserKey, value: dict, aad: bytes) -> bytes:
    return crypto.seal(uk.key, json.dumps(value).encode("utf-8"), aad)


def _open(uk: UserKey, sealed, aad: bytes) -> dict:
    return json.loads(crypto.open_(uk.key, bytes(sealed), aad).decode("utf-8"))


def _done(conn, fn):
    """Run fn in a transaction and commit; roll back on any error."""
    try:
        out = fn()
        conn.commit()
        return out
    except Exception:
        conn.rollback()
        raise


def add(conn, uk: UserKey, kind: str, args: dict, not_before=None) -> int:
    """Queue a job in the caller's transaction; the workers wake (NOTIFY jobs_queued) when it
    commits. With `not_before` (an aware datetime), no worker claims it until then. No commit."""
    job_id = conn.execute(
        "insert into jobs (user_id, kind, args, state, not_before) values (%s, %s, %s, 'queued', %s) returning id",
        (uk.user_id, kind, b"", not_before)).fetchone()[0]
    conn.execute("update jobs set args = %s where id = %s",
                 (_seal(uk, args, _aad(uk, job_id, "args")), job_id))
    conn.execute("select pg_notify('jobs_queued', '')")
    log.event(f"job {job_id} queued", job=job_id, kind=kind)   # the request's id beside the job's: one trail
    return job_id


LANES = ("main", "enrich", "quick")   # enrich: enrichment's own lane, beside a turn; quick: QUICK; main: the rest
# quick jobs, never behind a turn (0.77.0). The one there was, the Settings balance check, went with listeners' own
# keys (0.88.0); the lane's loop still reaps and sweeps (worker.lanes), and claims nothing while this is empty
QUICK: tuple[str, ...] = ()
_OWN_LANE = ("enrich", *QUICK)


def _in_lane(lane: str, alias: str) -> str:
    if lane == "enrich":
        return f"{alias}.kind = 'enrich'"
    if lane == "quick":
        return f"{alias}.kind in ({', '.join(repr(k) for k in QUICK)})" if QUICK else "false"
    return f"{alias}.kind not in ({', '.join(repr(k) for k in _OWN_LANE)})"


def claim(conn, lane: str = "main", _tries: int = 3) -> Job | None:
    """The oldest queued job in `lane` that's due (no `not_before`, or it has passed) and whose user has none
    running in that lane, now running; None if there is none. Commits.

    Two workers claiming jobs of one user at once: the loser hits the unique index and gets None."""
    if lane not in LANES:
        raise ValueError(f"unknown lane: {lane}")
    try:
        row = conn.execute(
            f"select id, user_id, kind from jobs j where state = 'queued' and {_in_lane(lane, 'j')} "
            "and (j.not_before is null or j.not_before <= now()) and not exists "
            f"(select 1 from jobs r where r.user_id = j.user_id and r.state = 'running' and {_in_lane(lane, 'r')}) "
            "order by id for update of j skip locked limit 1").fetchone()
        if row is None:
            conn.commit()
            return None
        conn.execute("update jobs set state = 'running', started_at = now(), heartbeat_at = now() "
                     "where id = %s", (row[0],))
        conn.commit()
    except psycopg.errors.UniqueViolation:
        # another worker started a job of this user's in the lane meanwhile: try for the next one now (0.76.0), so
        # other listeners' queued jobs don't wait out the idle poll; their own waits until that one is done
        conn.rollback()
        return claim(conn, lane, _tries - 1) if _tries > 1 else None
    except Exception:
        conn.rollback()
        raise
    return Job(id=row[0], user_id=UUID(str(row[1])), kind=row[2])


def cancel_queued(conn, uk: UserKey, job_id: int) -> bool:
    """A queued job of the user's, failed as cancelled before any worker claimed it; False once it's running or
    gone. No commit: the caller does."""
    return conn.execute("update jobs set state = 'failed', error = 'cancelled', finished_at = now() "
                        "where id = %s and user_id = %s and state = 'queued' returning id",
                        (job_id, uk.user_id)).fetchone() is not None


def due_at(conn, job_id: int):
    """When a job was due (its not_before), or None. No commit."""
    row = conn.execute("select not_before from jobs where id = %s", (job_id,)).fetchone()
    return row[0] if row else None


def heartbeat(conn, job_id: int) -> bool:
    """Mark a running job alive. Commits."""
    return _done(conn, lambda: conn.execute(
        "update jobs set heartbeat_at = now() where id = %s and state = 'running'",
        (job_id,)).rowcount == 1)


def request_stop(conn, uk: UserKey, job_id: int) -> bool:
    """The listener's Stop, for their own queued or running job. No commit: the caller does."""
    return conn.execute("update jobs set stop_requested = true where id = %s and user_id = %s "
                        "and state in ('queued', 'running')", (job_id, uk.user_id)).rowcount == 1


def stop_requested(conn, job_id: int) -> bool:
    """Whether Stop was pressed for the job. Commits (the heartbeat's own connection)."""
    return _done(conn, lambda: bool((conn.execute("select stop_requested from jobs where id = %s", (job_id,))
                                     .fetchone() or (False,))[0]))


def finish(conn, uk: UserKey, job_id: int, result: dict) -> bool:
    """A running job done, with its sealed result; False if it was no longer running. Commits."""
    return _done(conn, lambda: conn.execute(
        "update jobs set state = 'done', result = %s, finished_at = now() "
        "where id = %s and user_id = %s and state = 'running'",
        (_seal(uk, result, _aad(uk, job_id, "result")), job_id, uk.user_id)).rowcount == 1)


def fail(conn, uk: UserKey | None, job_id: int, error: str, result: dict | None = None,
         code: str | None = None) -> bool:
    """A queued or running job failed. `error` is plain text: the web layer's own words, nothing
    personal and nothing from the engine; what the engine said goes in the sealed `result` (which
    needs `uk`; with no result, `uk` may be None, as when the user's key couldn't be read). `code` is what the page
    can offer for it (codes.py), stored beside the words (migration 020). Commits."""
    sealed = None if result is None else _seal(uk, result, _aad(uk, job_id, "result"))
    return _done(conn, lambda: conn.execute(
        "update jobs set state = 'failed', error = %s, error_code = %s, result = %s, finished_at = now() "
        "where id = %s and state in ('queued', 'running')",
        (error, code, sealed, job_id)).rowcount == 1)


def reap(conn, stale_after: int = 120) -> list[int]:
    """Fail every running job whose heartbeat is older than `stale_after` seconds ("interrupted"),
    freeing its user. Never requeues. Commits."""
    return _done(conn, lambda: sorted(r[0] for r in conn.execute(
        "update jobs set state = 'failed', error = 'interrupted', finished_at = now() "
        "where state = 'running' and heartbeat_at < now() - make_interval(secs => %s) returning id",
        (stale_after,)).fetchall()))


def _insert_event(conn, uk: UserKey, job_id: int, body: dict) -> int:
    event_id = conn.execute(
        "insert into job_events (job_id, body) values (%s, %s) returning id",
        (job_id, _seal(uk, body, _event_aad(uk, job_id)))).fetchone()[0]
    conn.execute("select pg_notify('job_events', %s)", (str(job_id),))   # delivered on commit
    return event_id


def event(conn, uk: UserKey, job_id: int, body: dict) -> int:
    """Record a sealed event and NOTIFY job_events with the job id. Commits (with whatever else the
    connection has pending), so a stream sees it now."""
    return _done(conn, lambda: _insert_event(conn, uk, job_id, body))


def complete(conn, uk: UserKey, job_id: int, result: dict,
             apply: Callable[[], list[dict]] | None = None) -> bool:
    """Finish a running job in ONE transaction with its side effects: lock the job's row; if it is no
    longer running (reaped, say), roll back and return False, so nothing of `apply` happens. Else run
    `apply()` (such as a write-back of the user's files) in the same transaction, record the events it
    returns, set the job done with its sealed result and commit. Commits or rolls back."""
    try:
        row = conn.execute("select 1 from jobs where id = %s and state = 'running' for update",
                           (job_id,)).fetchone()
        if row is None:
            conn.rollback()
            return False
        for body in (apply() if apply else []):
            _insert_event(conn, uk, job_id, body)
        conn.execute("update jobs set state = 'done', result = %s, finished_at = now() where id = %s",
                     (_seal(uk, result, _aad(uk, job_id, "result")), job_id))
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise


def events(conn, uk: UserKey, job_id: int, after: int = 0) -> list[tuple[int, dict]]:
    """The job's events after event id `after`, oldest first. Only the job's own user's. No commit."""
    rows = conn.execute(
        "select e.id, e.body from job_events e join jobs j on j.id = e.job_id "
        "where e.job_id = %s and j.user_id = %s and e.id > %s order by e.id",
        (job_id, uk.user_id, after)).fetchall()
    return [(i, _open(uk, b, _event_aad(uk, job_id))) for i, b in rows]


def _row(conn, uk: UserKey, job_id: int, column: str):
    row = conn.execute(f"select {column} from jobs where id = %s and user_id = %s",
                       (job_id, uk.user_id)).fetchone()
    if row is None:
        raise NotFound("no such job")
    return row[0]


def reserve_slot(conn, uk: UserKey, *, kinds: tuple[str, ...] | None = None, due_only: bool = False,
                 cap: int = MAX_QUEUED) -> None:
    """Room for one more queued job, or QueueFull (429 queue_full): the one rule every route that queues asks
    (0.111.0; three routes each counted their own way before). Locks the user's row, serialising this count against
    their other posts until the caller's transaction ends. What counts:
      kinds     None counts every kind; feedback's enrichment counts only its own (it runs in a lane of its own)
      due_only  leaves out a turn scheduled for later (not_before still ahead), so a scheduled workout never blocks
                chatting now
    No commit."""
    conn.execute("select 1 from users where id = %s for update", (uk.user_id,))
    sql = "select count(*) from jobs where user_id = %s and state = 'queued'"
    params: list = [uk.user_id]
    if kinds:
        sql += " and kind = any(%s)"
        params.append(list(kinds))
    if due_only:
        sql += " and (not_before is null or not_before <= now())"
    if conn.execute(sql, params).fetchone()[0] >= cap:
        raise QueueFull()


def args(conn, uk: UserKey, job_id: int) -> dict:
    """The job's arguments. No commit."""
    return _open(uk, _row(conn, uk, job_id, "args"), _aad(uk, job_id, "args"))


def result(conn, uk: UserKey, job_id: int) -> dict | None:
    """The job's result (on failure, what the engine said), or None. No commit."""
    sealed = _row(conn, uk, job_id, "result")
    return None if sealed is None else _open(uk, sealed, _aad(uk, job_id, "result"))


def status(conn, uk: UserKey, job_id: int) -> dict:
    """{'kind', 'state', 'error', 'code'} of the user's job (`code`: the stored error code, or None). No commit."""
    row = conn.execute("select kind, state, error, error_code from jobs where id = %s and user_id = %s",
                       (job_id, uk.user_id)).fetchone()
    if row is None:
        raise NotFound("no such job")
    return {"kind": row[0], "state": row[1], "error": row[2], "code": row[3]}
