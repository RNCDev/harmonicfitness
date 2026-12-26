"""An agent conversation, sealed with the user's data key.

The body (history, chat lines, open question, plan, stem) is one sealed JSON document; the
state, version, times and the id of the job that last began a turn (`job_id`) stay plain. Every query is scoped by user id, so another user's
conversation is missing. None of these commit: the caller does.
"""
import dataclasses
import datetime
import json
from dataclasses import dataclass, field

from . import crypto
from .refusals import NotFound
from .store import UserKey

_STARTABLE = ("waiting", "idle", "failed")
# The model's history sealed in a column of its own (migration 032) rather than inside `body`, so the chat's own reads
# never open it. On since 0.111.1 (0.111.0 read both forms first, for the workers on 0.110.0 its deploy drained); a row
# still in the old form is read as it is and moves over the next time it's saved.
HISTORY_APART = True
INTERRUPTED = "That didn't work: interrupted"


@dataclass
class Conversation:
    id: int
    state: str
    version: int
    history: str | None = None
    lines: list = field(default_factory=list)
    question: dict | None = None
    plan: dict | None = None
    stem: str | None = None
    offer: dict | None = None   # a priced recording waiting for the listener's Record button
    coach: bool = False         # a coach is being made: the coach skill comes with the next turn too
    asked: bool = False         # the coach's last reply asked something (agent.asks): the page offers to pick it up
    # a workout for later (0.60.0): {"at": UTC ISO, "local": "YYYY-MM-DD Weekday HH:MM", "offset": minutes east of
    # UTC}, and once the check-in is done the plan's estimate ("minutes", "coach", "chars", "usd", "ceiling_chars",
    # "ceiling_usd"); "due" (UTC ISO, when the turn that writes it starts) once it's scheduled; "done" once that
    # turn has written it; "picked" when the site planned it from the page's picks, with no turn (frompage)
    later: dict | None = None
    job_id: int | None = None   # plain; written only by set_job, never by save
    updated_at: datetime.datetime | None = None   # plain, as last read; save moves it to now() in the row
    # whether `history` was read (load(..., with_history=False) leaves it unread): save never writes an unread one
    history_read: bool = True


def _aad(uk: UserKey, cid: int) -> bytes:
    return f"{uk.user_id}:conversations:{cid}".encode()


def _history_aad(uk: UserKey, cid: int) -> bytes:
    return f"{uk.user_id}:conversations:{cid}:history".encode()


def _seal(uk: UserKey, c: Conversation, apart: bool = False) -> bytes:
    """The sealed body: what the page shows and the turn's state, with the history inside unless `apart`."""
    body = {"lines": c.lines, "question": c.question, "plan": c.plan, "stem": c.stem, "offer": c.offer,
            "coach": c.coach, "later": c.later, "asked": c.asked}
    if not apart:
        body = {"history": c.history, **body}
    return crypto.seal(uk.key, json.dumps(body).encode("utf-8"), _aad(uk, c.id))


def _seal_history(uk: UserKey, c: Conversation) -> bytes | None:
    return None if c.history is None else crypto.seal(uk.key, c.history.encode("utf-8"), _history_aad(uk, c.id))


def _open(uk: UserKey, cid: int, state: str, version: int, job_id, sealed, updated_at=None, history=None,
          with_history: bool = True) -> Conversation:
    """A row, in either form: the history inside the body (every row before HISTORY_APART), or in its own column,
    opened only `with_history`."""
    body = json.loads(crypto.open_(uk.key, bytes(sealed), _aad(uk, cid)).decode("utf-8"))
    if "history" in body:
        said, read = body.get("history"), True
    elif with_history:
        said = None if history is None else crypto.open_(uk.key, bytes(history), _history_aad(uk, cid)).decode("utf-8")
        read = True
    else:
        said, read = None, False
    return Conversation(id=cid, state=state, version=version, history=said, history_read=read,
                        lines=body.get("lines") or [], question=body.get("question"),
                        plan=body.get("plan"), stem=body.get("stem"), offer=body.get("offer"), coach=body.get("coach") is True, asked=body.get("asked") is True, job_id=job_id, updated_at=updated_at,
                        later=body.get("later") if isinstance(body.get("later"), dict) else None)


def _said(text: str, photos: int) -> dict:
    """The listener's line as the chat shows it: with how many photos it carried (0.83.0), never the photos."""
    return {"role": "user", "text": text, **({"photos": photos} if photos else {})}


def create(conn, uk: UserKey, first_line: str, later: dict | None = None, photos: int = 0) -> int:
    """A new working conversation holding the user's first line, with how many photos it carried (and, for a
    workout at a time they picked, `later`). The sealed body's AAD names the row's id, so the row is inserted with an empty body and sealed in
    the same transaction."""
    cid = conn.execute(
        "insert into conversations (user_id, state, body) values (%s, 'working', %s) "
        "returning id", (uk.user_id, b"")).fetchone()[0]
    c = Conversation(id=cid, state="working", version=1,
                     lines=[_said(first_line, photos)], later=later)
    conn.execute("update conversations set body = %s where id = %s and user_id = %s",
                 (_seal(uk, c, apart=HISTORY_APART), cid, uk.user_id))
    return cid


def planned(conn, uk: UserKey, first_line: str, later: dict, reply: str) -> Conversation:
    """A new conversation whose workout for later is planned already (frompage): the listener's line, the site's answer,
    and `later` waiting for Schedule it. No turn runs. As stored."""
    cid = create(conn, uk, first_line, later)
    c = load(conn, uk, cid)
    c.state = "idle"
    c.lines.append({"role": "agent", "text": reply})
    if not save(conn, uk, c, c.version):
        raise RuntimeError("a new conversation changed as it was made")
    return load(conn, uk, cid)


def load(conn, uk: UserKey, cid: int, with_history: bool = True) -> Conversation:
    """The listener's conversation, or NotFound. Without `with_history` (what the page shows), a history kept apart
    is neither read nor opened."""
    row = conn.execute("select state, version, job_id, body, updated_at, case when %s then history end "
                       "from conversations where id = %s and user_id = %s",
                       (with_history, cid, uk.user_id)).fetchone()
    if row is None:
        raise NotFound("no such conversation")
    return _open(uk, cid, *row, with_history=with_history)


def latest(conn, uk: UserKey, with_history: bool = True) -> Conversation | None:
    row = conn.execute("select id, state, version, job_id, body, updated_at, case when %s then history end "
                       "from conversations where user_id = %s order by updated_at desc, id desc limit 1",
                       (with_history, uk.user_id)).fetchone()
    return None if row is None else _open(uk, *row, with_history=with_history)


def save(conn, uk: UserKey, conv: Conversation, expect_version: int) -> bool:
    """Write the conversation if its version is still `expect_version`; bumps the version.
    Leaves job_id as it is (set_job writes it)."""
    if not conv.history_read:   # read without its history (kept apart): the history column is left as it is
        n = conn.execute(
            "update conversations set state = %s, body = %s, version = version + 1, "
            "updated_at = now() where id = %s and user_id = %s and version = %s",
            (conv.state, _seal(uk, conv, apart=True), conv.id, uk.user_id, expect_version)).rowcount
    elif not HISTORY_APART:   # the history inside the body, as 0.110.0 reads it; the column cleared, never stale
        n = conn.execute(
            "update conversations set state = %s, body = %s, history = null, version = version + 1, "
            "updated_at = now() where id = %s and user_id = %s and version = %s",
            (conv.state, _seal(uk, conv), conv.id, uk.user_id, expect_version)).rowcount
    else:
        n = conn.execute(
            "update conversations set state = %s, body = %s, history = %s, version = version + 1, "
            "updated_at = now() where id = %s and user_id = %s and version = %s",
            (conv.state, _seal(uk, conv, apart=True), _seal_history(uk, conv), conv.id, uk.user_id,
             expect_version)).rowcount
    if n == 1:
        conv.version = expect_version + 1
    return n == 1


def set_job(conn, uk: UserKey, cid: int, job_id: int | None) -> None:
    """Record the turn job that now runs the conversation (in the transaction that queues it)."""
    conn.execute("update conversations set job_id = %s where id = %s and user_id = %s",
                 (job_id, cid, uk.user_id))


def heal(conn, uk: UserKey, conv: Conversation) -> Conversation:
    """A working (or scheduled) conversation whose turn job is done, failed or gone (the worker died mid-turn,
    say) failed with the agent line "That didn't work: interrupted", under the version check. Returns the
    conversation as it now stands; unchanged when it isn't working or its job is queued or running."""
    if conv.state not in ("working", "scheduled"):
        return conv
    row = None if conv.job_id is None else conn.execute(
        "select state from jobs where id = %s and user_id = %s", (conv.job_id, uk.user_id)).fetchone()
    if row is not None and row[0] in ("queued", "running"):
        return conv
    failed = dataclasses.replace(conv, state="failed", question=None,
                                 lines=conv.lines + [{"role": "agent", "text": INTERRUPTED}])
    if save(conn, uk, failed, conv.version):
        return failed
    return load(conn, uk, conv.id)   # moved on meanwhile: as stored


def answer_line(question: dict, answer: dict) -> str:
    """The user's answers as one chat line: "Limits: Nothing new · Length: 25 min"."""
    parts = []
    for q in question.get("questions", []):
        if q["id"] not in answer:
            continue
        a = answer[q["id"]]
        if isinstance(a, str):
            text = a[len("other:"):].strip() if a.startswith("other:") else a
        else:
            text = ", ".join(a)
        parts.append(f"{q['prompt'].rstrip('?:')}: {text}")
    return " · ".join(parts)


def begin_turn(conn, uk: UserKey, cid: int, line: str | None, answer: dict | None, photos: int = 0) -> bool:
    """Start a turn from waiting, idle or failed: add the user's line, with how many photos it carried (or the
    answer's line),
    clear the question, go working. False when missing, not the user's, or already working."""
    try:
        c = load(conn, uk, cid)
    except LookupError:
        return False
    if c.state not in _STARTABLE:
        return False
    text = answer_line(c.question or {}, answer) if answer is not None else line
    if text:
        c.lines.append(_said(text, photos if answer is None else 0))
    c.question = None
    c.asked = False
    c.state = "working"
    return save(conn, uk, c, c.version)


def schedule(conn, uk: UserKey, cid: int, line: str, due: str) -> bool:
    """The listener's "Schedule it": an idle conversation with a later plan goes scheduled, their line added and
    the turn's start (`due`) noted. False when it isn't idle or has no plan for later. The caller sets the job."""
    try:
        c = load(conn, uk, cid)
    except LookupError:
        return False
    if c.state != "idle" or not (c.later and c.later.get("chars")):
        return False
    c.lines.append({"role": "user", "text": line})
    c.later = dict(c.later, due=due)
    c.state = "scheduled"
    return save(conn, uk, c, c.version)


def wake(conn, uk: UserKey, cid: int, job_id: int) -> bool:
    """A scheduled conversation's own turn begins: working from here. False when it isn't scheduled for that job
    (cancelled, or changed meanwhile), so the job ends without touching it."""
    try:
        c = load(conn, uk, cid)
    except LookupError:
        return False
    if c.state != "scheduled" or c.job_id != job_id:
        return False
    c.state = "working"
    return save(conn, uk, c, c.version)


CANCELLED = "Cancelled: nothing was written or recorded. Schedule it again, or tell me what to change."


def unschedule(conn, uk: UserKey, cid: int) -> Conversation | None:
    """Cancel: a scheduled conversation back to idle, its plan for later kept (so it can be scheduled again),
    with a line saying so. None when it wasn't scheduled. The caller cancels the job first."""
    try:
        c = load(conn, uk, cid)
    except LookupError:
        return None
    if c.state != "scheduled":
        return None
    c.state = "idle"
    c.later = {k: v for k, v in (c.later or {}).items() if k != "due"} or None
    c.lines.append({"role": "agent", "text": CANCELLED})
    return c if save(conn, uk, c, c.version) else None
