"""The listener's files: the listing, `./harmonicfitness sync`'s routes (the files, and the workout MP3s beside them), a
ZIP import and the export."""
import datetime
from typing import Annotated

import anyio
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from .. import folder, media, store
from .state import POST, SYNC_POST, St, Synced, User, read, tx

router = APIRouter()


class SyncRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paths: Annotated[list[Annotated[str, Field(min_length=1, max_length=400)]], Field(max_length=500)]


class SyncChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: Annotated[str, Field(min_length=1, max_length=400)]
    base: int | None = None   # the version the computer last saw; None for a file new to the site
    body: str | None = None   # base64; None deletes


class SyncWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    changes: Annotated[list[SyncChange], Field(max_length=500)]


# What the sync routes answer (0.111.0): the shapes `./harmonicfitness sync` on listeners' computers reads, declared so
# a renamed key fails here and in webtests/test_contract.py, never silently there. Each route answers with
# response_model_exclude_unset, so no key is added that wasn't sent before.
class SyncedFile(BaseModel):
    path: str
    version: int
    sha256: str


class SyncListing(BaseModel):
    fingerprint: str
    unchanged: bool | None = None
    files: list[SyncedFile] | None = None


class SyncBody(BaseModel):
    path: str
    version: int
    body: str


class SyncFiles(BaseModel):
    files: list[SyncBody]


class SyncWritten(BaseModel):
    written: dict[str, int | None]
    conflicts: list[str]
    refused: list[str]
    fingerprint: str


class SyncAudioItem(BaseModel):
    build_id: str
    id: str
    name: str
    bytes: int
    made_at: str | None


class SyncAudio(BaseModel):
    keep: int
    audio: list[SyncAudioItem]


class AudioKept(BaseModel):
    id: str
    kept: bool


SHAPE = {"response_model_exclude_unset": True}


def _syncable(path: str) -> bool:
    try:
        store.check_path(path)
    except ValueError:
        return False
    return not folder.skipped(path) and not path.startswith(folder.AUDITIONS) and not folder.local_only(path)


@router.get("/api/sync", response_model=SyncListing, **SHAPE)
def sync_listing(st: St, uk: Synced, since: Annotated[str | None, Query(max_length=64)] = None):
    """Every file `./harmonicfitness sync` keeps in step: its path, version and sha256 (the bodies come
    from /api/sync/read, only those the computer lacks). From each file's sealed digest: no body is opened.
    With `since`, the fingerprint the computer last saw: when nothing has changed since, {"unchanged": true} alone,
    so a sync with nothing to do costs one small request."""
    with read(st) as conn:
        mark = store.fingerprint(conn, uk)
        if since is not None and since == mark:
            return {"fingerprint": mark, "unchanged": True}
        files = store.digests(conn, uk)
    return {"fingerprint": mark,
            "files": [{"path": p, "version": v, "sha256": d} for p, (v, d) in files.items() if _syncable(p)]}


@router.post("/api/sync/read", response_model=SyncFiles, **SHAPE, **SYNC_POST)
def sync_read(st: St, uk: Synced, body: SyncRead):
    """The named files' bodies (base64) and versions; a path the site doesn't hold is left out."""
    import base64
    asked = [p for p in dict.fromkeys(body.paths) if _syncable(p)]
    with read(st) as conn:
        files = store.read_many(conn, uk, asked)
    return {"files": [{"path": p, "version": files[p][0], "body": base64.b64encode(files[p][1]).decode("ascii")}
                      for p in asked if p in files]}


@router.post("/api/sync/write", response_model=SyncWritten, **SHAPE, **SYNC_POST)
def sync_write(st: St, uk: Synced, body: SyncWrite):
    """Each change applied only over the version the computer last saw (`base`): a file changed on the
    site since is a conflict, left as the site has it. Returns each written path's new version (None:
    deleted), the conflicts, and the paths refused (one the site doesn't keep, or too large)."""
    import base64
    import binascii
    changes, base, refused, total = {}, {}, [], 0
    for c in body.changes:
        if not _syncable(c.path) or c.path in changes:
            refused.append(c.path)
            continue
        if c.body is None:
            data = None
        else:
            try:
                data = base64.b64decode(c.body, validate=True)
            except (binascii.Error, ValueError):
                refused.append(c.path)
                continue
            if len(data) > folder.IMPORT_MAX_FILE:
                refused.append(c.path)
                continue
            total += len(data)
        if total > folder.IMPORT_MAX_TOTAL:
            raise HTTPException(413, f"Over {folder.IMPORT_MAX_TOTAL // 1_000_000} MB in one sync; "
                                     "send it in parts.")
        changes[c.path] = data
        if c.base is not None:
            base[c.path] = c.base
    with tx(st) as conn:
        conflicts = store.write_back(conn, uk, changes, base)
        versions = {p: v for p, v, _ in store.listing(conn, uk)}
        mark = store.fingerprint(conn, uk)
    written = {p: versions.get(p) for p in changes if p not in conflicts}
    return {"written": written, "conflicts": sorted(conflicts), "refused": sorted(refused), "fingerprint": mark}


# A build's id, as the engine makes them (uuid4 hex, 12 characters; up to the 64 media.put keeps)
BUILD_ID = r"[0-9a-f]{6,64}"


def _is_mp3(body: bytes) -> bool:
    """An MP3 as the engine's encoder writes one: an ID3 tag, or an MPEG audio frame's sync word, first."""
    return body[:3] == b"ID3" or (len(body) > 1 and body[0] == 0xFF and body[1] & 0xE0 == 0xE0)


@router.get("/api/sync/audio", response_model=SyncAudio, **SHAPE)
def sync_audio(st: St, uk: Synced):
    """The workout MP3s the site keeps (the newest `keep`), by the build that made each, with when it was made:
    `./harmonicfitness sync` sends the newer ones it has and fetches the ones it lacks (`/api/media/{id}`)."""
    with read(st) as conn:
        kept = media.kept_workouts(conn, uk)
    return {"keep": media.WORKOUTS,
            "audio": [{"build_id": b, **{k: a[k] for k in ("id", "name", "bytes", "made_at")}} for b, a in kept.items()]}


@router.put("/api/sync/audio/{build_id}", response_model=AudioKept, **SHAPE, **SYNC_POST)
async def sync_audio_put(st: St, uk: Synced, request: Request,
                         build_id: Annotated[str, PathParam(pattern=f"^{BUILD_ID}$")],
                         name: Annotated[str, Query(min_length=1, max_length=200)],
                         made_at: datetime.datetime):
    """A workout MP3 made on the listener's computer (the body, audio/mpeg), kept as the site keeps its own: by its
    build, so the Logs page plays it, and counted as made at `made_at` (when its build ran), so it never pushes out a
    newer one. A build already kept is left as it is. {"id", "kept"}: kept false when it was older than the newest
    media.WORKOUTS, and so went at once."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "audio/mpeg":
        raise HTTPException(415, "Send the MP3 as audio/mpeg.")
    if made_at.tzinfo is None:
        raise HTTPException(400, "made_at needs its time zone.")
    now = datetime.datetime.now(datetime.timezone.utc)
    made_at = min(made_at, now)   # a computer's clock running ahead never makes one outlast newer workouts
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > media.MAX_BYTES:
            raise HTTPException(413, f"That MP3 is over {media.MAX_BYTES // 1_000_000} MB.")
    if not _is_mp3(bytes(body[:4])):
        raise HTTPException(400, "That isn't an MP3.")

    def save() -> dict:
        with tx(st) as conn:
            have = media.kept_workouts(conn, uk).get(build_id)
            if have is not None:
                return {"id": have["id"], "kept": True}
            got = media.put(conn, uk, name, memoryview(body), build_id=build_id, made_at=made_at)
            return {"id": got["id"], "kept": media.describe(conn, uk, got["id"]) is not None}
    return await anyio.to_thread.run_sync(save)


@router.post("/api/import", **POST)
async def import_folder(st: St, uk: User, request: Request):
    """A ZIP of the listener's me/ folder, brought in once: every file kept as it is, over the
    starter files of the same name. Key files, audio, caches, logs and backups are left out."""
    body = await request.body()
    if len(body) > folder.IMPORT_MAX_ZIP:
        raise HTTPException(413, f"That ZIP is over {folder.IMPORT_MAX_ZIP // 1_000_000} MB.")
    try:
        files, left_out = folder.folder_from_zip(body)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    if not files:
        raise HTTPException(400, "That ZIP holds none of your folder's files.")

    def save() -> None:
        with tx(st) as conn:
            for path in sorted(files):
                store.put(conn, uk, path, files[path])
    await anyio.to_thread.run_sync(save)
    return {"imported": len(files), "left_out": left_out}


@router.get("/api/export")
def export(st: St, uk: User):
    """Every file of the listener's folder as a ZIP, the same layout as me/ on a computer (unzip it as
    me/ and HarmonicFitness on a computer reads it). Keys are never in it: they aren't files here."""
    import io
    import zipfile
    with read(st) as conn:
        files = store.read_all(conn, uk)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(files):
            z.writestr(f"me/{path}", files[path][1])
    day = datetime.date.today().isoformat()
    return Response(buf.getvalue(), media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="harmonicfitness-me-{day}.zip"', "Cache-Control": "no-store"})
