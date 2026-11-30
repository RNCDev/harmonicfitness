"""A key for each computer that syncs with the account (docs/sync-design.md): `./harmonicfitness sync` sends it as a
bearer token, so a computer is linked once rather than signing in each time.

A key is `hfc_` and 32 random bytes (URL-safe base64), shown once when it's made. Only its sha256 is kept, which finds
the account; the computer's name is sealed with the user's data key. A key opens the sync routes alone (the files,
the workout MP3s, who is signed in): never minutes, recording, conversations, billing, keys or the account itself.
Revoking a computer deletes it, so its key stops at once. None of these commit: the caller does.
"""
import base64
import hashlib
import re
import secrets
import uuid

from . import crypto
from .store import UserKey

PREFIX = "hfc_"
KEY = re.compile(r"hfc_[A-Za-z0-9_-]{43}")   # what _key makes
MOST = 20                                  # computers an account may link at once
NAME_MOST = 60


class TooMany(Exception):
    """The account has linked MOST computers already."""


def _key() -> str:
    return PREFIX + base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()


def _hash(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def _aad(uk: UserKey, cid: uuid.UUID) -> bytes:
    return f"{uk.user_id}:computers:{cid}".encode()


def clean_name(name: str) -> str:
    """The computer's name as kept: one line, the spaces settled, at most NAME_MOST characters."""
    return " ".join(str(name or "").split())[:NAME_MOST] or "A computer"


def make(conn, uk: UserKey, name: str) -> tuple[str, str]:
    """(its id, the key) for a newly linked computer: the key is shown this once and never kept."""
    if conn.execute("select count(*) from computers where user_id = %s", (uk.user_id,)).fetchone()[0] >= MOST:
        raise TooMany()
    cid, key = uuid.uuid4(), _key()
    conn.execute("insert into computers (id, user_id, key_hash, name) values (%s, %s, %s, %s)",
                 (cid, uk.user_id, _hash(key), crypto.seal(uk.key, clean_name(name).encode(), _aad(uk, cid))))
    return str(cid), key


def listing(conn, uk: UserKey) -> list[dict]:
    """The account's linked computers, the one used last first: id, name, when linked, when it last synced and the
    engine version it last synced with."""
    rows = conn.execute("select id, name, created_at, last_seen_at, last_version from computers where user_id = %s "
                        "order by coalesce(last_seen_at, created_at) desc, id", (uk.user_id,)).fetchall()
    iso = lambda t: t.isoformat() if t else None
    return [{"id": str(i), "name": crypto.open_(uk.key, bytes(n), _aad(uk, i)).decode(), "created_at": iso(c),
             "last_seen_at": iso(s), "version": v} for i, n, c, s, v in rows]


def revoke(conn, uk: UserKey, cid: str) -> bool:
    """Revoke one of the account's computers: its key stops now. Whether there was one."""
    try:
        key = uuid.UUID(cid)
    except ValueError:
        return False
    return conn.execute("delete from computers where id = %s and user_id = %s", (key, uk.user_id)).rowcount > 0


def user_for(conn, key: str, version: str | None = None) -> uuid.UUID | None:
    """The account a computer's key belongs to, or None (unknown, revoked, or not a key); a match notes when the
    computer last synced, and with which version of the engine."""
    if not KEY.fullmatch(key or ""):
        return None
    row = conn.execute("update computers set last_seen_at = now(), last_version = coalesce(%s, last_version) "
                       "where key_hash = %s returning user_id", ((version or "")[:20] or None, _hash(key))).fetchone()
    return row[0] if row else None
