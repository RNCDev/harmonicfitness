"""The server's log lines: one JSON object a line on stderr (0.111.0), the same on the web process, the worker and the
voice service, so one workout can be followed from the request that asked for it to the voice that spoke it.

    {"ts": "2026-12-21T21:04:05.123Z", "level": "info", "svc": "worker", "msg": "worker: job 7 turn 41.2s, ...",
     "req": "a1b2c3d4e5f60718", "job": 7}

`msg` is the line as it was written before 0.111.0, so a search for it still finds it. `req` is the web request's id
(X-Request-ID, made when the client sends none); the request that queues a job logs both, and from there on `job`
carries it: through the worker, into the engine (HARMONICFITNESS_JOB_ID) and to the voice service (X-Request-ID
"job-<id>"). Bind them with `bound(...)`; every line logged meanwhile carries them, in this thread and in what runs
with its context (an asyncio task, Starlette's and anyio's threads), but not in a plain Thread or ThreadPoolExecutor
(the heartbeat, the writers' room), whose lines name the job in their words.

What goes wrong is logged where, never what was in hand: an exception's message may carry a listener's words, a path
inside their folder or a provider's answer, so it is never logged; its type is, and since 0.76.0 the frames it passed
through (file, line and function, the code's own names, nothing a listener wrote). No line names a listener, their
email or a key: a user is never logged, a job by its id.
"""
import contextlib
import contextvars
import datetime
import json
import os
import re
import sys
import traceback
import uuid

FRAMES = 8   # the innermost frames kept: enough to place a failure, short enough for one line
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
_context: contextvars.ContextVar[dict] = contextvars.ContextVar("harmonicfitness_log", default={})


def service() -> str:
    """Which process this is: web, worker or voice (HARMONICFITNESS_ROLE, set by the entrypoint)."""
    return os.environ.get("HARMONICFITNESS_ROLE") or "web"


@contextlib.contextmanager
def bound(**fields):
    """Every line logged inside carries `fields` (req, job) as well as those bound already."""
    token = _context.set({**_context.get(), **{k: v for k, v in fields.items() if v is not None}})
    try:
        yield
    finally:
        _context.reset(token)


def current(name: str):
    """A bound field (req, job), or None."""
    return _context.get().get(name)


def line(msg: str, level: str = "info", **fields) -> str:
    """The JSON line `event` writes."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    out = {"ts": now, "level": level, "svc": service(), "msg": msg, **_context.get(),
           **{k: v for k, v in fields.items() if v is not None}}
    return json.dumps(out, ensure_ascii=False, default=str)


def event(msg: str, level: str = "info", **fields) -> None:
    """One log line on stderr."""
    print(line(msg, level, **fields), file=sys.stderr, flush=True)


def _where(filename: str) -> str:
    """A frame's file as the repo names it (web/webapp/worker.py); a library's from its package down; anything else
    by its last two parts."""
    full = os.path.abspath(filename)
    if "site-packages" + os.sep in full:   # a library: from its package down (pydantic_ai/models/wrapper.py)
        return full.split("site-packages" + os.sep, 1)[1].replace(os.sep, "/")
    if full.startswith(_ROOT + os.sep):
        return os.path.relpath(full, _ROOT).replace(os.sep, "/")
    return "/".join(full.replace(os.sep, "/").split("/")[-2:])


def frames(e: BaseException, limit: int = FRAMES) -> str:
    """" [file:line function > ...]", outermost first, for the innermost `limit` frames; "" with no traceback."""
    tb = traceback.extract_tb(e.__traceback__)[-limit:]
    if not tb:
        return ""
    return " [" + " > ".join(f"{_where(f.filename)}:{f.lineno} {f.name}" for f in tb) + "]"


def failure(what: str, e: BaseException, prefix: str = "worker") -> None:
    """`<prefix>: <what>: <ExceptionType> [frames]` as an error line: never the exception's message."""
    event(f"{prefix}: {what}: {type(e).__name__}{frames(e)}", "error", exc=type(e).__name__)


class Failures:
    """For a service with no error handling of its own (the voice service): an exception no route caught is logged by
    type and frames, never its message, and answered 500 with {"error": "internal"}, never a traceback."""

    def __init__(self, app, prefix: str):
        self.app = app
        self.prefix = prefix

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = False

        async def sending(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)
        try:
            await self.app(scope, receive, sending)
        except Exception as e:  # noqa: BLE001 - the one place an unexpected error ends: logged, then a 500
            failure(f"{scope.get('method', '')} {scope.get('path', '')}", e, prefix=self.prefix)
            if started:
                return
            body = b'{"error": "internal"}'
            await send({"type": "http.response.start", "status": 500,
                        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})


class RequestIds:
    """Every request has an id, its client's X-Request-ID when it's a plain token, else one made here: bound for the
    request's log lines (bound(req=...)) and sent back in the response's X-Request-ID, so a listener's report of
    "it failed at 9:04" can be found, and the job it queued followed (jobs.add logs both)."""

    GOOD = re.compile(r"[A-Za-z0-9._-]{4,64}")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        given = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k.lower() == b"x-request-id"), "")
        rid = given if self.GOOD.fullmatch(given) else uuid.uuid4().hex[:16]

        async def sending(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), (b"x-request-id", rid.encode())]}
            await send(message)
        with bound(req=rid):
            await self.app(scope, receive, sending)
