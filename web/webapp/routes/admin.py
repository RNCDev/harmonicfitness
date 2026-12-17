"""The admin routes: the site's books for a range of days (0.87.0), and what each workout cost, itemized (0.105.0,
webapp.costaudit). Only an account HARMONICFITNESS_ADMINS names gets an answer; anyone else gets 404, signed in or
not."""
import anyio
from fastapi import APIRouter, HTTPException

from .. import books, costaudit, fly
from .state import Admin, St, read

router = APIRouter()


@router.get("/api/admin/books")
async def get_books(st: St, uk: Admin, days: int = 30):
    if days not in books.WINDOWS:
        raise HTTPException(400, f"days must be one of {', '.join(str(d) for d in books.WINDOWS)}")

    def work() -> dict:
        est = fly.estimate(st.settings.fly_token, st.settings.fly_app)
        with read(st) as conn:
            return books.summary(conn, days, est)
    return await anyio.to_thread.run_sync(work)


@router.get("/api/admin/costs/recent")
async def get_cost_recent(st: St, uk: Admin, days: int = costaudit.DAYS, limit: int = costaudit.LIMIT):
    """A line per workout that made an MP3, as `python -m webapp.costaudit recent --json` prints it."""
    if not (1 <= days <= 3650 and 1 <= limit <= 1000):
        raise HTTPException(400, "days is 1 to 3650 and limit 1 to 1000")

    def work() -> list:
        with read(st) as conn:
            return costaudit.recent(conn, days, limit)
    return await anyio.to_thread.run_sync(work)


@router.get("/api/admin/costs/check")
async def get_cost_check(st: St, uk: Admin, days: int = costaudit.DAYS):
    """The cost invariants and the spend no job claimed, as `costaudit check --json` prints them."""
    if not 1 <= days <= 3650:
        raise HTTPException(400, "days is 1 to 3650")

    def work() -> dict:
        with read(st) as conn:
            return costaudit.check(conn, days)
    return await anyio.to_thread.run_sync(work)


@router.get("/api/admin/costs/workout/{ref}")
async def get_cost_workout(st: St, uk: Admin, ref: str):
    """One workout itemized, by its conversation id or a build id, as `costaudit workout --json` prints it."""
    if not (0 < len(ref) <= 64 and all(c.isalnum() or c in "-_" for c in ref)):
        raise HTTPException(400, "a conversation id or a build id")

    def work() -> dict:
        with read(st) as conn:
            try:
                return costaudit.workout(conn, ref)
            except LookupError:
                return None
    got = await anyio.to_thread.run_sync(work)
    if got is None:
        raise HTTPException(404, "no itemized costs for that workout")
    return got
