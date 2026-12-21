"""Every refusal in one shape (0.76.0), and the codes the page branches on (0.111.0: moved here from api.py, with a code
for each distinct refusal and the typed errors a service raises that the app maps once).

The body: `detail` as before (the words, or a validation error's list), `error` beside it ({"code", "message",
"field"}), and `code` and `field` at the top, which the page and older pages read. A code is the page's to branch on,
never the words: the words may change, a code only grows. `./harmonicfitness sync` reads `detail` alone."""
from fastapi import HTTPException

# a status's code when a route names none
ERROR_CODES = {400: "invalid", 401: "not_signed_in", 402: "no_minutes", 403: "forbidden", 404: "not_found",
               405: "not_allowed", 409: "conflict", 410: "gone", 413: "too_large", 415: "unsupported_type",
               416: "bad_range", 422: "invalid", 429: "too_many", 500: "internal", 502: "upstream",
               503: "unavailable"}
INTERNAL = "Something went wrong on the site's side. Try again in a minute."

# the codes a route names, each for one refusal the page may want to tell apart
QUEUE_FULL = "queue_full"                 # 429: MAX_QUEUED jobs already waiting
DAILY_TURNS = "daily_turns"               # 429: the day's turns are spent
DAILY_CHARS = "daily_chars"               # 409: over the day's characters of recording
STILL_WORKING = "still_working"           # 409: the coach is still on the last message
NOTHING_WAITING = "nothing_waiting"       # 409: no recording or schedule waiting to approve
ALREADY_SCHEDULED = "already_scheduled"   # 409: a workout is scheduled already
TIME_PASSED = "time_passed"               # 409: the picked time has gone by
BEING_WRITTEN = "being_written"           # 409: a scheduled workout is being written now
FILES_CHANGED = "files_changed"           # 409: the listener's files changed at the same moment
TOO_MANY_COMPUTERS = "too_many_computers" # 409: the most computers are linked already
SIGNIN_UNAVAILABLE = "signin_unavailable" # 503: Clerk isn't answering
CHECKOUT_UNAVAILABLE = "checkout_unavailable"   # 503: Stripe isn't answering
ENGINE_FAILED = "engine_failed"           # 502: the engine didn't finish what a Logs or Level action asked


def error_body(status: int, detail, code: str | None = None, field: str | None = None) -> dict:
    """A refusal's body: {"detail", "code", "error": {"code", "message", "field"}}, with `field` at the top when
    given."""
    message = detail if isinstance(detail, str) else "That request isn't right."
    code = code or ERROR_CODES.get(status, "error")
    body = {"detail": detail, "code": code, "error": {"code": code, "message": message, "field": field}}
    if field:
        body["field"] = field
    return body


class Refusal(HTTPException):
    """An HTTPException that names its code: the app's handler puts it in the body."""

    def __init__(self, status: int, detail: str, code: str, headers: dict | None = None):
        super().__init__(status, detail, headers=headers)
        self.code = code


class NotFound(LookupError):
    """What a service raises for a row the listener doesn't have (or another listener's: the same): 404 with its
    words. A LookupError, so code that catches those still does."""


class QueueFull(Exception):
    """The listener already has jobs.MAX_QUEUED jobs of the kind counted waiting: 429 queue_full."""


TOO_MANY_JOBS = "too many jobs waiting"
STILL_WORKING_SAID = "Still working on the last message."
SIGNIN_DOWN = "Sign-in isn't answering just now. Try again in a minute."
