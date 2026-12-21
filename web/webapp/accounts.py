"""The account itself (0.111.0, out of the routes): who the listener is, proving it's them before the account goes,
deleting it, and forgetting what this process keeps for them.

Deleting is two steps so Clerk is never asked while the listener's row is locked to check a token: `proof` reads and
`check` checks (a password, or a fresh Clerk session token), then `delete` locks the row, finds it as it was proven, and
deletes. Clerk's own user is deleted inside that transaction, before its commit, so a Clerk that can't leaves nothing
deleted here and the listener can try again: the one call to another service a route makes inside its transaction
(clerk's own timeout bounds it)."""
from dataclasses import dataclass

from . import auth, clerk, start, workouts
from .store import UserKey


@dataclass(frozen=True)
class Profile:
    username: str | None
    has_password: bool
    clerk_linked: bool
    minutes: int


@dataclass(frozen=True)
class Proof:
    """What deleting is checked against: the row as it was read."""
    password_hash: str | None
    clerk_id: str | None


class NotProven(Exception):
    """The password or token didn't prove it's them; the words say which."""


class Changed(Exception):
    """The account changed (or went) between the proof and the delete."""


WRONG_PASSWORD = "That password isn't right."
NOT_THEM = "That didn't confirm it's you. Sign in again, then try once more."


def profile(conn, uk: UserKey) -> Profile:
    name, pw, linked, have = conn.execute(
        "select username, password_hash is not null, clerk_id is not null, minutes from users where id = %s",
        (uk.user_id,)).fetchone()
    return Profile(name, pw, linked, have)


def by_clerk_id(conn, clerk_id: str):
    """The user id of the account signed in through this Clerk user, or None."""
    row = conn.execute("select id from users where clerk_id = %s", (clerk_id,)).fetchone()
    return None if row is None else row[0]


def proof(conn, uk: UserKey) -> Proof:
    """What `check` proves against, read in the caller's transaction (a short read: Clerk is asked after it);
    NotProven when the account is gone."""
    row = conn.execute("select password_hash, clerk_id from users where id = %s", (uk.user_id,)).fetchone()
    if row is None:
        raise NotProven(WRONG_PASSWORD)
    return Proof(row[0], row[1])


def check(proof: Proof, client: "clerk.Client | None", password: str | None, token: str | None) -> None:
    """NotProven unless the password or token proves it (clerk.Unavailable when Clerk can't say). Holds no
    connection: a token check asks Clerk for its keys at most once an hour, and a password check is scrypt."""
    if client is not None and proof.clerk_id:
        try:
            if token is None or client.verify(token) != proof.clerk_id:
                raise NotProven(NOT_THEM)
        except clerk.Refused:
            raise NotProven(NOT_THEM) from None
    elif not auth.verify_password(password or "", proof.password_hash):
        raise NotProven(WRONG_PASSWORD)


def delete(conn, uk: UserKey, proof: Proof, client: "clerk.Client | None") -> None:
    """Delete the account as it was proven (Changed if it changed since), and its Clerk user before the commit
    (clerk.Unavailable, and nothing deleted, when Clerk can't). No commit."""
    row = conn.execute("select password_hash, clerk_id from users where id = %s for update",
                       (uk.user_id,)).fetchone()
    if row is None or Proof(row[0], row[1]) != proof:
        raise Changed()
    conn.execute("delete from users where id = %s", (uk.user_id,))
    if client is not None and proof.clerk_id:
        client.delete(proof.clerk_id)


def forget(user_id) -> None:
    """Drop what this process keeps for the listener (signing out, deleting the account): the one place to add a
    cache that holds a listener's answers."""
    start.forget(user_id)
    workouts.forget(user_id)
