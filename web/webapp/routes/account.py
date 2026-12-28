"""The listener's account: who they are, the computers linked to it, the job options, a coach's sample, the first
screen, their level, and deleting the account."""
import datetime
import json
import re
from pathlib import Path
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Body, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, StringConstraints, model_validator

from .. import APP_NAME, accounts, clerk, computers, hosted, level, prefs, refusals, start, store
from ..refusals import Refusal
from .logs import workout_call
from .state import COOKIE, POST, St, Synced, User, confirming, is_admin, read, tx

router = APIRouter()
late = APIRouter()   # included after the Logs routes, where these always were


class Confirm(BaseModel):
    """What proves it's them: the password, or, for an account that signs in through Clerk, a fresh Clerk session
    token from this browser."""
    model_config = ConfigDict(extra="forbid")
    password: Annotated[StrictStr, StringConstraints(min_length=1, max_length=1024)] | None = None
    token: Annotated[StrictStr, StringConstraints(min_length=1, max_length=clerk.TOKEN_MAX)] | None = None


class ComputerBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[StrictStr, StringConstraints(min_length=1, max_length=200)]


class LevelBody(BaseModel):
    """One of the two: the level, or the most sets of one movement."""
    model_config = ConfigDict(extra="forbid")
    level: Literal["novice", "experienced", "advanced"] | None = None
    max_sets: Annotated[StrictInt, Field(ge=1, le=3)] | None = None

    @model_validator(mode="after")
    def one(self):
        if (self.level is None) == (self.max_sets is None):
            raise ValueError("give either level or max_sets")
        return self


def stock_sample_url(engine_root: str, slug: str, voiced: str = "phonon") -> str | None:
    """A stock coach's sample on the media bucket, from coaches/samples.json (tools/media.py writes it), or None.
    Only an https:// address counts. The sample is always in the voice the site speaks with (`voiced`): on HeyGen's
    or Qwen's, a coach whose sample in it isn't there yet has none."""
    try:
        data = json.loads(Path(engine_root, "coaches", "samples.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    url = str(data.get("url") or "").rstrip("/")
    listed, name = (data.get("samples"), "sample.mp3") if voiced not in hosted.ROUTED else (
        (data.get("site_samples") or {}).get(voiced), f"sample-{voiced}.mp3")
    if slug not in (listed or {}) or not url.startswith("https://"):
        return None
    return f"{url}/coaches/{slug}/{name}"


LEVELS = Path(__file__).resolve().parent.parent / "levels.json"


def stock_sample_levels(engine_root: str, slug: str, voiced: str = "phonon", path: Path = LEVELS) -> dict | None:
    """How loud a stock coach's sample is, `rate` times a second, one base-36 digit each (levels.json, measured by
    tools/coachmaker/levels.py), for the Coaches page's letters: {"rate", "levels"}, or None. Only the levels of
    the sample coaches/samples.json lists in this voice now (by its SHA-256), so a sample remade since has none,
    never another take's."""
    try:
        listed = json.loads(Path(engine_root, "coaches", "samples.json").read_text(encoding="utf-8"))
        kept = json.loads(path.read_text(encoding="utf-8"))
        samples = listed.get("samples") if voiced not in hosted.ROUTED else (listed.get("site_samples") or {}).get(voiced)
        sample, mine = (samples or {}).get(slug), kept["voices"].get(voiced, {}).get(slug)
        if not sample or not mine or mine["sha256"] != sample.get("sha256"):
            return None
        return {"rate": int(kept["rate"]), "levels": str(mine["levels"])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


@router.get("/api/me")
def me(st: St, uk: Synced):
    with read(st) as conn:
        who = accounts.profile(conn, uk)
        sky = prefs.sky(conn, uk)
        auto = prefs.auto_record(conn, uk)
    # clerk: sign-in goes through Clerk here (no password to set or ask for); `minutes` is the balance
    return {"app_name": APP_NAME, "username": who.username, "has_password": who.has_password, "version": st.version,
            "sky": sky, "auto_record": auto, "clerk": st.clerk is not None, "clerk_linked": who.clerk_linked,
            "minutes": who.minutes,
            "admin": is_admin(st, uk)}


coach_slug = re.compile(r"coach-[a-z0-9-]{1,60}")


@router.get("/api/computers")
def list_computers(st: St, uk: User):
    """The computers linked to the account (`./harmonicfitness sync` signs in with each one's key), the one used last
    first. Never a key: only its hash is kept."""
    with read(st) as conn:
        return {"computers": computers.listing(conn, uk)}


@router.post("/api/computers", **POST)
def link_computer(st: St, uk: User, body: ComputerBody):
    """Link a computer: its key, shown this once ({"id", "name", "key"}). The listener copies it, and on the computer
    `./harmonicfitness keys paste computer` saves it in me/.env, never through a chat."""
    try:
        with tx(st) as conn:
            cid, key = computers.make(conn, uk, body.name)
    except computers.TooMany:
        raise Refusal(409, f"{computers.MOST} computers are linked already: revoke one first.",
                      refusals.TOO_MANY_COMPUTERS) from None
    return {"id": cid, "name": computers.clean_name(body.name), "key": key}


@router.delete("/api/computers/{cid}", status_code=204, **POST)
def revoke_computer(st: St, uk: User, cid: Annotated[str, PathParam(max_length=40)]):
    """Revoke a computer: its key stops at once, and its next sync says so."""
    with tx(st) as conn:
        if not computers.revoke(conn, uk, cid):
            raise HTTPException(404, "No such computer.")
    return Response(status_code=204)


@router.get("/api/coaches/{slug}/sample.mp3")
def coach_sample(st: St, uk: User, slug: str, request: Request):
    """A coach's sample for the gallery: the listener's own copy (me/coaches/<slug>/sample.mp3, kept with
    their files), which wins as their coach does, else a stock coach's from the media bucket (a redirect to
    the address coaches/samples.json lists), which plays before the listener has a key."""
    if not coach_slug.fullmatch(slug):
        raise HTTPException(404, "no such coach")
    with read(st) as conn:
        own = store.read_one(conn, uk, f"coaches/{slug}/sample.mp3")
    # no-cache: the browser asks again each time (a 304 by its ETag when unchanged), so a re-recorded sample
    # is heard at once, never a day-old copy
    if own is not None:
        version, body = own
        tag = f'"own-{version:x}-{len(body):x}"'
    else:
        path = Path(st.settings.engine_root, "coaches", slug, "sample.mp3")
        if st.settings.voice in hosted.ROUTED or not path.is_file():   # a stock coach's sample is on the media bucket, listed in coaches/samples.json
            url = stock_sample_url(st.settings.engine_root, slug, st.settings.voice)
            if url is None:
                raise HTTPException(404, "no sample for this coach")
            return RedirectResponse(url, status_code=307, headers={"Cache-Control": "public, max-age=3600"})
        info = path.stat()
        tag = f'"{info.st_mtime_ns:x}-{info.st_size:x}"'
    headers = {"Cache-Control": "private, no-cache", "ETag": tag}
    if tag in (request.headers.get("if-none-match") or ""):
        return Response(status_code=304, headers=headers)
    if own is not None:
        return Response(own[1], media_type="audio/mpeg", headers=headers)
    return FileResponse(path, media_type="audio/mpeg", headers=headers)


@router.get("/api/coaches/{slug}/sample.levels")
def coach_sample_levels(st: St, uk: User, slug: str):
    """How loud the sample above is as it plays, for the Coaches page, where a name's letters rise with the voice:
    a stock coach's only (a listener's own sample was never measured), a 404 otherwise, and the page fills the
    letters plainly."""
    if not coach_slug.fullmatch(slug):
        raise HTTPException(404, "no such coach")
    with read(st) as conn:
        own = store.read_one(conn, uk, f"coaches/{slug}/sample.mp3")
    levels = None if own is not None else stock_sample_levels(st.settings.engine_root, slug, st.settings.voice)
    if levels is None:
        raise HTTPException(404, "no levels for this coach's sample")
    return JSONResponse(levels, headers={"Cache-Control": "private, max-age=300"})


@router.get("/api/start")
async def start_screen(st: St, uk: User):
    """What the first screen's sentence is filled in with: the web coaches (current first), the kits,
    the usual length, today's limits, what the last workout was asked for, and whether setup is still quick. Kept
    per listener until a file, the chosen coach or the day changes (start.cached)."""
    return await anyio.to_thread.run_sync(lambda: start.current(lambda: read(st), uk, st.settings))


@late.get("/api/level")
async def get_level(st: St, uk: User):
    """The listener's level (novice when none is set) and the three to choose from, each as they'd say it.
    Only the profile's files are read, not all of them: Settings asks for this on every page load."""
    def work() -> dict:
        with read(st) as conn:
            files = {p: got[1] for p in level.parts(st.settings.engine_root)
                     if (got := store.read_one(conn, uk, p)) is not None}
        return level.current(st.settings.engine_root, files)
    return await anyio.to_thread.run_sync(work)

@late.put("/api/level", status_code=204, **POST)
async def put_level(st: St, uk: User, body: Annotated[LevelBody, Body()]):
    """Set the level in the listener's profile, or the most sets of one movement in training.md, every other line
    kept."""
    if body.max_sets is not None:
        await anyio.to_thread.run_sync(lambda: workout_call(st, uk, level.choose_sets, body.max_sets, change=True))
    else:
        await anyio.to_thread.run_sync(lambda: workout_call(st, uk, level.choose, body.level, change=True))
    return Response(status_code=204)

@late.post("/api/account/delete", status_code=204, **POST)
def delete_account(st: St, uk: User, body: Annotated[Confirm, Body()]):
    """Delete the account and everything it holds: files, keys, chats, audio, kept clips, jobs, and any minutes
    left. Needs the password, or, where sign-in goes through Clerk, a fresh Clerk session token for this account
    (its Clerk user is deleted too); nothing can bring it back."""
    key = confirming(st, uk)
    try:
        with read(st) as conn:
            proof = accounts.proof(conn, uk)
        try:
            accounts.check(proof, st.clerk, body.password, body.token)   # no connection held while Clerk is asked
        except clerk.Unavailable:
            raise Refusal(503, refusals.SIGNIN_DOWN, refusals.SIGNIN_UNAVAILABLE) from None
        with tx(st) as conn:
            accounts.delete(conn, uk, proof, st.clerk)
    except accounts.NotProven as e:
        st.throttles["confirms"].hit(key)
        raise HTTPException(400, str(e)) from None
    except accounts.Changed:
        raise HTTPException(409, "Your account changed just now. Sign in again, then try once more.") from None
    except clerk.Unavailable:
        raise Refusal(503, "The account couldn't be deleted just now. Try again in a minute.",
                      refusals.SIGNIN_UNAVAILABLE) from None
    accounts.forget(uk.user_id)
    r = Response(status_code=204)
    r.delete_cookie(COOKIE, path="/")
    return r
