"""A workout for later (0.60.0): the listener's Schedule it, the one approval for a workout at their time (0.111.0, out
of its route). Its turn, which writes and records the workout on its own, is queued due LEAD before the time."""
import datetime

from . import conversations, jobs, minutes, refusals, turns
from .store import UserKey

LEAD = datetime.timedelta(minutes=15)    # a scheduled workout's turn starts this long before its time

# What it takes before the script exists, at characters a minute measured from priced scripts (the 0.59.0 bench: a median
# 635 to 660 a minute, at most 749)
CHARS_A_MINUTE = 650
CEILING_A_MINUTE = 800


def estimate(minutes: int, coach: str) -> dict:
    """The plan's part of a conversation's `later`: its length and coach, and the characters expected and allowed."""
    return {"minutes": minutes, "coach": coach, "chars": minutes * CHARS_A_MINUTE,
            "ceiling_chars": minutes * CEILING_A_MINUTE}


class NotSchedulable(Exception):
    """Why it can't be scheduled: `code` (refusals) and `words`; `status` the HTTP status it's refused with."""

    def __init__(self, status: int, words: str, code: str | None = None):
        super().__init__(words)
        self.status, self.words, self.code = status, words, code


class Unpaid(Exception):
    """The balance doesn't cover the minutes asked for."""

    def __init__(self, need: int, have: int):
        super().__init__(f"needs {need}, has {have}")
        self.need, self.have = need, have


def prompt(when: str, ceiling_chars: int) -> str:
    """The line the scheduled turn starts from: the listener isn't there to answer."""
    return (f"(From the site; the listener isn't here.) It's time for the workout they scheduled for {when}: "
            "write it now from the check-in above, then build it. Their Schedule it approved one recording "
            f"of up to {ceiling_chars:,} characters, so a clean price records on its own. Ask nothing: where "
            "anything is open, take your pick and say so in your last line.")


def schedule(conn, uk: UserKey, c: conversations.Conversation, now: datetime.datetime) -> tuple[int, datetime.datetime]:
    """Schedule conversation `c`'s plan for later: (the turn's job id, when it's due). NotSchedulable or Unpaid,
    with nothing changed, when it can't be. Only that the balance covers it is checked here; its minutes are held
    when it records. No commit."""
    later = c.later or {}
    if c.state != "idle" or not later.get("chars") or not later.get("at"):
        raise NotSchedulable(409, "There's nothing waiting to be scheduled here.", refusals.NOTHING_WAITING)
    if conn.execute("select 1 from conversations where user_id = %s and state = 'scheduled'",
                    (uk.user_id,)).fetchone():
        raise NotSchedulable(409, "You've a workout scheduled already: cancel it first.", refusals.ALREADY_SCHEDULED)
    at = datetime.datetime.fromisoformat(later["at"])
    if at <= now:
        raise NotSchedulable(409, "That time has passed: ask for the workout again.", refusals.TIME_PASSED)
    need, left = max(1, int(later.get("minutes") or 0)), minutes.balance(conn, uk.user_id)
    if left < need:
        raise Unpaid(need, left)
    due = max(now, at - LEAD)
    when = turns.said_when(later.get("local", ""))
    today, local_now = turns.local_clock(int(later.get("offset") or 0), now)
    args = {"conversation_id": c.id, "line": prompt(when, int(later.get("ceiling_chars") or 0)), "answer": None,
            "today": today, "now": local_now, "scheduled": True, "offset": int(later.get("offset") or 0)}
    problem = turns.check(args)
    if problem is not None:
        raise NotSchedulable(422, problem)
    if not conversations.schedule(conn, uk, c.id, f"Schedule it for {when}.", due.isoformat()):
        raise NotSchedulable(409, refusals.STILL_WORKING_SAID, refusals.STILL_WORKING)
    job_id = jobs.add(conn, uk, "turn", args, not_before=due)
    conversations.set_job(conn, uk, c.id, job_id)
    return job_id, due
