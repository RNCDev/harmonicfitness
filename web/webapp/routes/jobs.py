"""Jobs: a brief, a balance check, a job's status and its event stream.

An event stream holds no connection or thread of its own (0.77.0): it waits on the app's one listener
(webapp/streams.py) for a NOTIFY naming its job, and reads the job's status and events through the pool in short
calls, each its own transaction, so it sees every commit."""
import asyncio
import json
import time
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, StringConstraints

from .. import codes, enginelib, jobs, store
from .state import JOB_ID, POST, AppState, St, User, read, tx

router = APIRouter()

KEEP_ALIVE = 15           # seconds between keep-alive comments on an event stream
POLL_EVERY = 5            # seconds between status reads without a NOTIFY (fail and reap send none)
CLOSED_RETRY_MS = 15_000  # how long a browser waits to reopen a stream the listener's fourth closed
WAIT_SLICE = 1.0          # seconds a stream blocks at most, so a client gone away is noticed soon


Name = Annotated[StrictStr, StringConstraints(min_length=1, max_length=64)]


class BriefJob(BaseModel):
    """A brief on its own (no page sends one since the chat writes the brief in a turn; kept for scripts and the
    worker's tests). Checked here, as the worker checks it again: a goal and kit the engine knows, 10 to 60 minutes."""
    model_config = ConfigDict(extra="forbid")
    kind: Literal["brief"]
    goal: Name
    minutes: Annotated[StrictInt, Field(ge=10, le=60)]
    preset: Name
    today: Annotated[StrictStr, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]


@router.post("/api/jobs", status_code=202, **POST)
def post_job(st: St, uk: User, body: Annotated[BriefJob, Body()]):
    goals, presets = enginelib.lists(st.settings.engine_root)
    if body.goal not in goals:
        raise HTTPException(422, "That isn't a goal the engine knows.")
    if body.preset not in presets:
        raise HTTPException(422, "That isn't a kit the engine knows.")
    args = {"goal": body.goal, "minutes": body.minutes, "preset": body.preset,
            "today": body.today}
    with tx(st) as conn:   # commits the job, releasing the lock
        jobs.reserve_slot(conn, uk)   # every queued job counts here
        job_id = jobs.add(conn, uk, body.kind, args)
    return {"id": job_id, "job_id": job_id}   # job_id as every other route names it; id kept for older pages



@router.get("/api/jobs/{job_id}")
def get_job(st: St, uk: User, job_id: Annotated[int, JOB_ID]):
    with read(st) as conn:
        status = jobs.status(conn, uk, job_id)
        # a failed job's result is what the engine said (kept sealed for the record): never sent, as no engine output
        # or traceback ever is (0.111.0); the page reads `error` and `code`
        res = jobs.result(conn, uk, job_id) if status["state"] == "done" else None
    return {"id": job_id, "state": status["state"], "error": status["error"], "code": codes.of_status(status),
            "result": res}


@router.get("/api/jobs/{job_id}/events")
def job_events(st: St, request: Request, uk: User, job_id: Annotated[int, JOB_ID]):
    with read(st) as conn:
        jobs.status(conn, uk, job_id)
    try:
        after = max(0, int(request.headers.get("last-event-id", "0")))
    except ValueError:
        after = 0
    return StreamingResponse(_stream(st, uk, job_id, after),
                             media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


async def _stream(st: AppState, uk: store.UserKey, job_id: int, after: int):
    """The job's events after `after`, then a `state` event once it is done or failed.

    It joins the listener before the first read, so an event committed between them still wakes it. Each round
    reads the status first and the events after it: complete() writes its events in the same transaction that
    marks the job done, so a done status means every event is readable. A stream the listener closed (the
    listener's fourth) just ends: the browser opens it again from its last event."""
    run = anyio.to_thread.run_sync
    loop = asyncio.get_running_loop()
    sub = await run(lambda: st.hub.subscribe(uk.user_id, job_id, loop))
    try:
        def read_now():
            with read(st) as conn:
                return jobs.status(conn, uk, job_id), jobs.events(conn, uk, job_id, after)

        check, last_read, last_sent = True, 0.0, time.monotonic()
        while not sub.closed:
            if check:
                try:
                    status, evs = await run(read_now)
                except LookupError:
                    return
                last_read = time.monotonic()
                for event_id, body in evs:
                    after = event_id
                    last_sent = time.monotonic()
                    yield f"id: {event_id}\ndata: {json.dumps(body)}\n\n"
                if status["state"] in ("done", "failed"):
                    end = {"state": status["state"], "error": status["error"], "code": codes.of_status(status)}
                    yield f"event: state\ndata: {json.dumps(end)}\n\n"
                    return
            notified = await sub.wait(min(WAIT_SLICE, POLL_EVERY, KEEP_ALIVE))
            now = time.monotonic()
            check = notified or now - last_read >= POLL_EVERY
            if now - last_sent >= KEEP_ALIVE:
                last_sent = now
                yield ": keep-alive\n\n"
        yield f"retry: {CLOSED_RETRY_MS}\n\n"   # closed for the listener's fourth: not straight back
    finally:
        st.hub.unsubscribe(sub)
