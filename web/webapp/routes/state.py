"""What every router shares: the app's state, the session and same-origin dependencies, and the two ways a route
holds a transaction (tx commits on the way out, read never does; either rolls back on any raise)."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Callable, Iterator

import psycopg
from fastapi import Depends, HTTPException, Request
from fastapi import Path as PathParam
from pydantic import StrictStr, StringConstraints

from .. import auth, computers, config, store
from ..api import _origin

if TYPE_CHECKING:
    from .. import streams
    from ..api import Throttle
    from ..billing import Client as Stripe
    from ..clerk import Client as Clerk

COOKIE = "wt_session"
MAX_QUEUED = 3            # queued jobs a user may have at once (a guard against a stuck button)
JOB_ID = PathParam(ge=1, le=2**63 - 1)
Day = Annotated[StrictStr, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]


@dataclass
class AppState:
    settings: config.Settings
    connection: Callable[[], Any]         # a contextmanager: a pooled connection, or the tests' own
    open_stream: Callable[[], psycopg.Connection]   # the job events listener's connection
    services: dict[str, dict]
    version: str
    dist: Path
    origin: str
    throttles: "dict[str, Throttle]"      # login_name, login_addr, reg_addr, reg_all, confirms
    hub: "streams.Hub"                    # the one job events listener every progress stream shares
    clerk: "Clerk | None" = None      # sign-in through Clerk, where it's set up (else usernames and passwords)
    billing: "Stripe | None" = None   # minute packs through Stripe, where it's set up


def state(request: Request) -> AppState:
    return request.app.state.hf


St = Annotated[AppState, Depends(state)]


@contextmanager
def tx(st: AppState) -> Iterator[psycopg.Connection]:
    """A connection whose work commits when the block ends, and rolls back on any raise (a refusal too)."""
    with st.connection() as conn:
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


@contextmanager
def read(st: AppState) -> Iterator[psycopg.Connection]:
    """A connection for reading: whatever the block did is rolled back as it ends."""
    with st.connection() as conn:
        try:
            yield conn
        finally:
            conn.rollback()


def same_origin(request: Request) -> None:
    """CSRF: a POST must come from our own origin."""
    sent = request.headers.get("origin")
    if sent is None:
        referer = request.headers.get("referer")
        sent = _origin(referer) if referer else None
    if sent is None or sent.lower() != state(request).origin:
        raise HTTPException(403, "cross-origin request refused")


def session(request: Request) -> store.UserKey:
    st = state(request)
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "not signed in")
    with tx(st) as conn:   # a renewal, or an expired session's delete, is kept even when the answer is 401
        user_id = auth.user_for(conn, st.settings, token)
        uk = store.user_key(conn, st.settings, user_id) if user_id is not None else None
    if uk is None:
        raise HTTPException(401, "not signed in")
    return uk


User = Annotated[store.UserKey, Depends(session)]


def _computer_key(request: Request) -> str | None:
    """The computer key a request carries (`Authorization: Bearer hfc_...`), else None."""
    sent = request.headers.get("authorization") or ""
    scheme, _, key = sent.partition(" ")
    return key.strip() if scheme.lower() == "bearer" and key.strip().startswith(computers.PREFIX) else None


def synced(request: Request) -> store.UserKey:
    """The account, from a linked computer's key (./harmonicfitness sync), else the session. Only the sync routes take
    a key: everywhere else a key is no sign-in at all."""
    key = _computer_key(request)
    if key is None:
        return session(request)
    st = state(request)
    with tx(st) as conn:   # the computer's last sync is noted even when the answer is refused below
        user_id = computers.user_for(conn, key, request.headers.get("x-harmonicfitness-version"))
        uk = store.user_key(conn, st.settings, user_id) if user_id is not None else None
    if uk is None:
        raise HTTPException(401, "This computer's key isn't linked to an account (revoked, or never made): link it "
                                 "again in Settings > Account > Computers.")
    return uk


Synced = Annotated[store.UserKey, Depends(synced)]


def same_origin_unless_key(request: Request) -> None:
    """CSRF, as same_origin, for a sync route a computer also calls: a request with a computer key carries no cookie,
    so a page elsewhere can't make one on the listener's behalf."""
    if _computer_key(request) is None:
        same_origin(request)


def is_admin(st: AppState, uk: store.UserKey) -> bool:
    """Whether this account is one HARMONICFITNESS_ADMINS names, by its id (a username can be taken again)."""
    return str(uk.user_id) in st.settings.admins


def admin(request: Request) -> store.UserKey:
    """A signed-in admin; anyone else is told there's nothing here (404), as if the page weren't there at all."""
    uk = session(request)
    if not is_admin(state(request), uk):
        raise HTTPException(404, "not found")
    return uk


Admin = Annotated[store.UserKey, Depends(admin)]
POST = {"dependencies": [Depends(same_origin)]}
SYNC_POST = {"dependencies": [Depends(same_origin_unless_key)]}


def confirming(st: AppState, uk: store.UserKey) -> str:
    """The throttle's key for a signed-in user's password checks; 429 once they've given too many wrong."""
    key = str(uk.user_id)
    if st.throttles["confirms"].full(key):
        raise HTTPException(429, "Too many tries. Wait 15 minutes and try again.")
    return key
