"""The Logs page: the logged workouts, a script, feedback (and the enrich job it starts), a rating and a delete."""
import datetime
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Body, HTTPException
from fastapi import Path as PathParam
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from .. import jobs, media, refusals, store, workouts
from ..refusals import QueueFull, Refusal
from .state import POST, AppState, St, User, read, tx

router = APIRouter()


class FeedbackBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, Field(min_length=1, max_length=1000)]


class RatingBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: Literal["positive", "neutral", "negative", "none"]


def workout_call(st: AppState, uk: store.UserKey, call, *args, change: bool = False, then=None):
    """Run a Logs-page call on the listener's files (those workouts.needed takes); a change is written back against
    the versions read (a conflict, from a turn saving at the same moment, is a 409 to try again). `then(conn, files,
    changed)` runs in the write-back's transaction, so what it does goes with the change or not at all."""
    with read(st) as conn:
        held = store.read_where(conn, uk, workouts.needed)
    files = {p: body for p, (_, body) in held.items()}
    try:
        out = call(st.settings.engine_root, files, *args)
    except workouts.Refused as e:
        if e.kind == "failed":
            raise Refusal(502, str(e), refusals.ENGINE_FAILED) from None
        raise HTTPException(404 if e.kind == "not_found" else 400, str(e)) from None
    if not change:
        return out
    with tx(st) as conn:
        if store.write_back(conn, uk, out, {p: v for p, (v, _) in held.items()}):
            raise Refusal(409, "Your files changed at the same moment. Try again.", refusals.FILES_CHANGED)
        if then is not None:
            then(conn, files, out)
    return None


@router.get("/api/workouts")
async def list_workouts(st: St, uk: User):
    """The logged workouts, newest first: date, length, kit, coach, format, movements, topics, build id,
    feedback, rating, whether a script is kept, and its MP3 while the site keeps it (`audio`: the five newest)."""
    def listed() -> list:   # kept per listener until a file changes
        with read(st) as conn:
            mark = store.fingerprint(conn, uk)
        rows = workouts.kept_listing(uk.user_id, mark)
        if rows is None:
            rows = workout_call(st, uk, workouts.listing)
            workouts.keep_listing(uk.user_id, mark, rows)
        return rows
    rows = await anyio.to_thread.run_sync(listed)

    def kept() -> dict[str, dict]:
        with read(st) as conn:
            return media.by_build(conn, uk)
    audio = await anyio.to_thread.run_sync(kept)
    for row in rows:   # the MP3 still kept (the newest five workouts') for a workout, to play or download from Logs
        if isinstance(row, dict) and row.get("build_id") in audio:
            row["audio"] = audio[row["build_id"]]
    return {"workouts": rows}


@router.get("/api/workouts/{ref}/script")
async def workout_script(st: St, uk: User, ref: Annotated[str, PathParam(max_length=40)], download: bool = False):
    """A logged workout's script: {"script"} to show, or with `download` the text as a file to keep (every script
    is kept, whatever happens to its MP3)."""
    text = await anyio.to_thread.run_sync(lambda: workout_call(st, uk, workouts.script, ref))
    if download:
        safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in ref)[:40]
        return Response(text, media_type="text/plain; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="workout-{safe}.txt"', "Cache-Control": "private, no-store"})
    return {"script": text}


@router.post("/api/workouts/{ref}/feedback", status_code=202, **POST)
async def workout_feedback(st: St, uk: User, ref: Annotated[str, PathParam(max_length=40)],
                           body: Annotated[FeedbackBody, Body()]):
    """The feedback line, saved; then an enrich job, in its own lane, works out what it teaches (interests the
    next workouts lean on), on the site's own key. {"job_id"}: poll /api/jobs/{id} for its summary."""
    await anyio.to_thread.run_sync(lambda: workout_call(st, uk, workouts.add_feedback, ref, body.text,
                                                         change=True))

    def queue() -> int | None:
        try:
            with tx(st) as conn:
                # within the cap, counting only enrichment, which runs in a lane of its own: the feedback itself is
                # saved either way, so a full queue is 202 with no job (`queued` false), never a refusal
                jobs.reserve_slot(conn, uk, kinds=("enrich",))
                return jobs.add(conn, uk, "enrich", {"ref": workouts.check_ref(ref), "text": body.text,
                                                     "today": datetime.date.today().isoformat()})
        except QueueFull:
            return None
    job_id = await anyio.to_thread.run_sync(queue)
    return {"job_id": job_id, "queued": job_id is not None}


@router.put("/api/workouts/{ref}/rating", status_code=204, **POST)
async def workout_rating(st: St, uk: User, ref: Annotated[str, PathParam(max_length=40)],
                         body: Annotated[RatingBody, Body()]):
    await anyio.to_thread.run_sync(lambda: workout_call(st, uk, workouts.rate, ref, body.rating, change=True))
    return Response(status_code=204)


@router.delete("/api/workouts/{ref}", status_code=204, **POST)
async def workout_delete(st: St, uk: User, ref: Annotated[str, PathParam(max_length=40)]):
    """Take a workout back: its files, and its MP3 the site keeps (the conversation that made it then shows it gone)."""
    def mp3s_too(conn, files, changed):
        media.forget_builds(conn, uk, workouts.deleted_builds(files, changed))
    await anyio.to_thread.run_sync(lambda: workout_call(st, uk, workouts.delete, ref, change=True, then=mp3s_too))
    return Response(status_code=204)
