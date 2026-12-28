"""Sign-in: what the sign-in page offers, registering, signing in, a new password, a device's link and signing out.
Failed sign-ins and registrations are throttled in memory (one web process), by username and by client address.

Where Clerk is set up (0.85.0) the page signs in with Clerk and trades its session token for this site's own
session here (POST /api/session); the username and password routes are then off (404), so there is one way in."""
import functools
import html
import json
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs

import anyio
from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, StrictStr, StringConstraints

from .. import APP_NAME, accounts, auth, clerk, minutes, refusals
from ..edge import address as _address, secure as _secure
from ..refusals import SIGNIN_DOWN, Refusal, error_body
from .state import COOKIE, POST, AppState, St, User, confirming, read, tx

router = APIRouter()

# (attempts, seconds): failed sign-ins per username and per address; registrations per address
# and across everyone
LOGIN_PER_NAME = (10, 15 * 60)
LOGIN_PER_ADDRESS = (50, 15 * 60)
REGISTER_PER_ADDRESS = (10, 60 * 60)   # every attempt counts, taken names too
REGISTER_ALL = (50, 60 * 60)
CONFIRM_PER_USER = (10, 15 * 60)       # wrong passwords a signed-in user may give (a new password, deleting the account)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Annotated[StrictStr, StringConstraints(max_length=200)]
    password: Annotated[StrictStr, StringConstraints(max_length=auth.PASSWORD_MAX)]


class ClerkToken(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: Annotated[StrictStr, StringConstraints(min_length=1, max_length=clerk.TOKEN_MAX)]


class NewPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current: Annotated[StrictStr, StringConstraints(max_length=auth.PASSWORD_MAX)] | None = None
    new: Annotated[StrictStr, StringConstraints(max_length=auth.PASSWORD_MAX)]


# The two pages a sign-in link opens (a QR code from Settings, or a reset link): plain HTML with no script, in the
# site's own look. The colours are the browser client's tokens, read from its stylesheet; without it, still readable.
TOKENS_CSS = Path(__file__).resolve().parents[2] / "client" / "src" / "tokens.css"
LINK_CSS = """
* { box-sizing: border-box }
body { margin: 0; min-height: 100vh; display: grid; align-content: center; background: var(--surface); color: var(--text);
  font: var(--fs-body)/var(--lh-body) var(--font) }
main { width: 100%; max-width: var(--task); margin: 0 auto; padding: var(--s-6) var(--s-5) }
h1 { margin: 0 0 var(--s-3); font: var(--w-bold) var(--fs-d4)/var(--lh-tight) var(--display); text-transform: uppercase }
p { margin: 0 0 var(--s-5); color: var(--text-2) }
.go { display: inline-block; min-height: var(--hit); padding: var(--s-3h) var(--s-5); border: 0; background: var(--action);
  color: var(--on-action); font: var(--w-bold) var(--fs-lg)/var(--lh-solid) var(--display); letter-spacing: var(--track-btn);
  text-transform: uppercase; text-decoration: none; cursor: pointer }
.go:focus-visible { outline: var(--focus-ring); outline-offset: var(--focus-offset) }
"""


@functools.cache
def _look() -> str:
    try:
        return TOKENS_CSS.read_text(encoding="utf-8") + LINK_CSS
    except OSError:
        return LINK_CSS


def _page(title: str, body: str) -> str:
    """`title` is text; `body` is HTML whose every value is already escaped."""
    return (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex">'
            f"<title>{html.escape(title)}</title><style>{_look()}</style></head>\n<body><main>{body}</main></body></html>\n")


def _link_page(token: str) -> str:
    """Opening the link uses nothing up: only the button's POST does."""
    title = f"Sign in to {APP_NAME}"
    return _page(title, f"<h1>{html.escape(title)}</h1>"
                 f"<p>This signs you in on this device. The link works once.</p>"
                 f'<form method="post" action="/api/link/redeem">'
                 f'<input type="hidden" name="token" value="{html.escape(token, quote=True)}">'
                 f'<button class="go" type="submit">Sign in</button></form>')


def _refused_page() -> str:
    return _page(APP_NAME, f"<h1>This link has expired</h1>"
                 f"<p>It has expired or was already used. To sign in on this device, make a new one where you're signed "
                 f"in, under Settings, then Account. If someone sent you this link, ask them for another.</p>"
                 f'<a class="go" href="/">Go to {html.escape(APP_NAME)}</a>')


def _refused(status: int, message: str, field: str) -> JSONResponse:
    """A refusal about one box of a form: `detail` says why, as every refusal does, and `field` names the box (the
    request's own key: "username", "password", "current", "new"), so the page can say it there."""
    return JSONResponse(error_body(status, message, field=field), status)


def signed_in(st: AppState, token: str, status: int = 204) -> Response:
    r = Response(status_code=status)
    r.set_cookie(COOKIE, token, max_age=st.settings.session_days * 86400, path="/",
                 secure=_secure(st.settings), httponly=True, samesite="lax")
    return r


@router.get("/api/auth")
def auth_info(st: St):
    """What the sign-in page offers: `clerk` is the instance's publishable key (public by design) when sign-in
    goes through Clerk, else null and the page shows its own username and password form."""
    return {"app_name": APP_NAME, "registration": st.settings.registration, "version": st.version,
            "clerk": st.settings.clerk_publishable_key if st.clerk is not None else None}


def _passwords(st: AppState) -> None:
    """The username and password routes are off where sign-in goes through Clerk."""
    if st.clerk is not None:
        raise HTTPException(404, "not found")


@router.post("/api/session", status_code=204, **POST)
def clerk_session(st: St, request: Request, body: Annotated[ClerkToken, Body()]):
    """Trade a Clerk session token for this site's session. A Clerk user new here gets an account (unless new
    accounts are closed), and the minutes one starts with once their email address is verified."""
    if st.clerk is None:
        raise HTTPException(404, "not found")
    addr = _address(request)
    if st.throttles["login_addr"].full(addr):
        raise HTTPException(429, "Too many tries. Wait 15 minutes and try again.")
    try:
        clerk_id = st.clerk.verify(body.token)
        with read(st) as conn:
            known = accounts.by_clerk_id(conn, clerk_id)
        # Clerk is asked who this is only the first time (never inside a transaction): later sign-ins need no call
        person = clerk.Person(clerk_id, None, None) if known else st.clerk.person(clerk_id)
        with tx(st) as conn:
            user_id, token = auth.for_clerk(conn, st.settings, person, open_to_new=st.settings.registration)
            if person.email:
                minutes.welcome(conn, user_id, minutes.who(st.settings.master_key, person.email))
    except clerk.Refused:
        st.throttles["login_addr"].hit(addr)
        raise HTTPException(401, "That sign-in didn't work. Try again.") from None
    except clerk.Unavailable:
        raise Refusal(503, SIGNIN_DOWN, refusals.SIGNIN_UNAVAILABLE) from None
    except auth.Closed:
        raise HTTPException(403, "New accounts are closed for now.") from None
    return signed_in(st, token)


@router.post("/api/register", status_code=201, **POST)
def register(st: St, request: Request, body: Annotated[Credentials, Body()]):
    _passwords(st)
    if not st.settings.registration:
        raise HTTPException(403, "New accounts are closed for now.")
    addr = _address(request)
    if st.throttles["reg_addr"].full(addr) or st.throttles["reg_all"].full("all"):
        raise HTTPException(429, "Too many new accounts just now. Try again in an hour.")
    st.throttles["reg_addr"].hit(addr)
    try:
        with tx(st) as conn:
            token = auth.register(conn, st.settings, body.username, body.password)
    except auth.Invalid as e:
        return _refused(400, str(e), e.field)
    except auth.Taken:
        return _refused(409, "That username is taken.", "username")
    st.throttles["reg_all"].hit("all")
    return signed_in(st, token, 201)


@router.post("/api/sign-in", status_code=204, **POST)
def sign_in(st: St, request: Request, body: Annotated[Credentials, Body()]):
    _passwords(st)
    name, addr = body.username.strip().lower(), _address(request)
    if st.throttles["login_name"].full(name) or st.throttles["login_addr"].full(addr):
        raise HTTPException(429, "Too many tries. Wait 15 minutes and try again.")
    try:
        with tx(st) as conn:
            token = auth.sign_in(conn, st.settings, body.username, body.password)
    except auth.WrongPassword:
        st.throttles["login_name"].hit(name)
        st.throttles["login_addr"].hit(addr)
        raise HTTPException(400, "Wrong username or password.") from None
    return signed_in(st, token)


@router.post("/api/password", status_code=204, **POST)
def password(st: St, request: Request, uk: User, body: Annotated[NewPassword, Body()]):
    _passwords(st)
    key = confirming(st, uk)
    try:
        with tx(st) as conn:
            auth.set_password(conn, uk.user_id, body.current, body.new,
                              keep_session=request.cookies.get(COOKIE))
    except auth.Invalid as e:
        return _refused(400, str(e), "new" if e.field == "password" else e.field)
    except auth.WrongPassword:
        st.throttles["confirms"].hit(key)
        return _refused(400, "Your current password isn't right.", "current")
    return Response(status_code=204)


@router.get("/link/{token}", response_class=HTMLResponse)
def link_page(token: str):
    """A page whose button signs in; opening it (as a link preview does) uses nothing up."""
    return HTMLResponse(_link_page(token), headers={"Cache-Control": "no-store"})


@router.post("/api/link/redeem", **POST)
async def redeem(st: St, request: Request):
    raw = await request.body()
    is_json = request.headers.get("content-type", "").split(";")[0].strip() == "application/json"
    try:
        if is_json:
            token = json.loads(raw).get("token")
        else:
            token = (parse_qs(raw.decode("utf-8")).get("token") or [None])[0]
    except (ValueError, AttributeError):
        token = None
    if not isinstance(token, str) or not token:
        raise HTTPException(400, "a token is needed")

    def work():
        with tx(st) as conn:
            return auth.redeem(conn, st.settings, token)
    try:
        session_token = await anyio.to_thread.run_sync(work)
    except auth.Refused:
        if is_json:
            return JSONResponse(error_body(410, "This link has expired or was already used."), 410)
        return HTMLResponse(_refused_page(), 410, headers={"Cache-Control": "no-store"})
    r = RedirectResponse("/", status_code=303)
    r.set_cookie(COOKIE, session_token, max_age=st.settings.session_days * 86400, path="/",
                 secure=_secure(st.settings), httponly=True, samesite="lax")
    return r


@router.post("/api/sign-out", status_code=204, **POST)
def sign_out(st: St, request: Request, uk: User):
    with tx(st) as conn:
        auth.sign_out(conn, request.cookies[COOKIE])
    accounts.forget(uk.user_id)
    r = Response(status_code=204)
    r.delete_cookie(COOKIE, path="/", secure=_secure(st.settings), httponly=True, samesite="lax")
    return r


@router.post("/api/device-link", **POST)
def device_link(st: St, uk: User):
    with tx(st) as conn:
        link = auth.device_link(conn, st.settings, uk.user_id)
    return {"url": link.url, "expires_at": link.expires_at.isoformat()}
