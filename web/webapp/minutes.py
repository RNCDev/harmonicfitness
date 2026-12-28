"""Minutes: what a listener pays for a recording with (0.85.0).

The balance is users.minutes, never below zero; every change is a row in minute_ledger written in the same
transaction, and (user, kind, ref) is unique, so each thing happens once however often it's asked for: a Stripe
webhook delivered twice credits once, a hold released twice hands back once.

A recording costs its planned length, rounded up to a whole minute, held when Record is pressed (the hold is the
charge). The hold is kept when the recording's MP3 is stored, and handed back when the turn ends without one. The
first time a script is recorded again (a fix after hearing it) costs nothing; after that each recording is charged.
A recording stored after its hold was handed back (its turn reaped while it still ran) is held again then.

Every change locks the listener's users row first, so two of them on one listener never interleave.

Nothing here commits: the caller owns the transaction."""
import hashlib
import hmac
import math
from dataclasses import dataclass

from .clock import over_ok

WELCOME = 20            # minutes a new account starts with, once
FREE_AGAIN = 1          # recordings of an already-paid script that cost nothing
STALE_MINUTES = 10      # a hold younger than this is never swept: its turn may be about to start
DAILY_TURNS = 40        # turns a listener may start in 24 hours (the site pays for each)


@dataclass(frozen=True)
class Pack:
    id: str             # the Stripe price's lookup key
    minutes: int
    cents: int

    @property
    def label(self) -> str:
        return f"{self.minutes} minutes"


# A recorded minute costs the site mostly its writing, about 1.1 to 1.4 cents and rising in 2027; the voice is about
# 1.3 cents for a whole 40-minute workout on the site's own voice service (0.96.0). Stripe takes 30 cents and 2.9
# percent. Since 0.88.0 the packs sell at half their first price, about 4 cents a minute. The lookup keys are the
# packs' first ones, kept so a checkout opened before a change, a refund and the books still find their pack; the
# minutes are the pack's. webapp.stripe_setup makes the same three in Stripe.
PACKS = (Pack("hf_minutes_60", 120, 500), Pack("hf_minutes_140", 280, 1000), Pack("hf_minutes_320", 640, 2000))


def pack(pack_id: str) -> Pack | None:
    return next((p for p in PACKS if p.id == pack_id), None)


def needed(seconds, asked: int | None = None) -> int:
    """The minutes a recording of `seconds` costs: its length rounded up, never less than one. With
    `asked`, the request's seconds, the few a plan may run over them (clock.over_ok) are never a minute more."""
    try:
        if asked and over_ok(float(seconds), asked):
            seconds = asked
        return max(1, math.ceil(float(seconds) / 60))
    except (TypeError, ValueError, OverflowError):
        return 1


def for_offer(offer: dict) -> int:
    """The minutes a priced recording costs: its planned length, rounded up."""
    return int(offer.get("minutes") or 0) or needed((offer.get("plan") or {}).get("seconds"))


def offer_tag(uk, offer: dict) -> str | None:
    """The ledger's tag for an offer's script: its workout folder, digested (see tag)."""
    parts = str(offer.get("draft") or "").replace("\\", "/").split("/")
    return tag(uk, parts[-2] if len(parts) >= 2 else None)


def tag(uk, stem: str | None) -> str | None:
    """A workout's folder name as the ledger holds it: a digest keyed with the listener's own key, so the ledger
    can tell two recordings of one script apart from two scripts without holding a name."""
    if not stem:
        return None
    return hmac.new(uk.key, f"minutes:{stem}".encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def forget(conn, uk, stem: str) -> None:
    """A workout was deleted: its folder's name is free for another script, so what was recorded under it no longer
    earns a free re-recording. The rows stay, without their tag."""
    conn.execute("update minute_ledger set tag = null where user_id = %s and kind = 'record' and tag = %s",
                 (uk.user_id, tag(uk, stem)))


def _lock(conn, user_id) -> None:
    """The listener's users row, locked as `update users set minutes` locks it: never stronger, so a row that
    references users (a media row just stored, the turn's job) written earlier in the transaction can't deadlock."""
    conn.execute("select 1 from users where id = %s for no key update", (user_id,))


def balance(conn, user_id) -> int:
    row = conn.execute("select minutes from users where id = %s", (user_id,)).fetchone()
    return row[0] if row else 0


def _credit(conn, user_id, kind: str, minutes: int, ref: str, note: str | None = None) -> bool:
    """Add `minutes` once for (kind, ref); whether this call was the one that added them."""
    row = conn.execute(
        "insert into minute_ledger (user_id, kind, minutes, ref, note) values (%s, %s, %s, %s, %s) "
        "on conflict (user_id, kind, ref) do nothing returning id", (user_id, kind, minutes, ref, note)).fetchone()
    if row is None:
        return False
    conn.execute("update users set minutes = minutes + %s where id = %s", (minutes, user_id))
    return True


def grant(conn, user_id, minutes: int, ref: str, note: str | None = None) -> bool:
    """Minutes given, once per `ref` (an admin's gift names its own)."""
    return minutes > 0 and _credit(conn, user_id, "grant", minutes, ref, note)


def who(master_key: bytes, email: str) -> bytes:
    """A verified email address as the `welcomed` table holds it: a digest keyed with the site's master key."""
    return hmac.new(master_key, f"welcomed:{email.strip().lower()}".encode("utf-8"), hashlib.sha256).digest()


def welcome(conn, user_id, who: bytes | None = None) -> bool:
    """The minutes an account starts with, once per account and, with `who` (see who), once per person: an
    account deleted and made again starts with none."""
    if conn.execute("select 1 from minute_ledger where user_id = %s and kind = 'grant' and ref = 'welcome'",
                    (user_id,)).fetchone():
        return False
    if who is not None and conn.execute("insert into welcomed (who) values (%s) on conflict do nothing returning 1",
                                        (who,)).fetchone() is None:
        return False
    return grant(conn, user_id, WELCOME, "welcome")


def purchase(conn, user_id, minutes: int, ref: str, note: str | None = None) -> bool:
    """A paid pack's minutes, once per Checkout session; none for one refunded already (Stripe's events can come
    out of order: the refund first)."""
    if minutes <= 0:
        return False
    _lock(conn, user_id)
    if conn.execute("select 1 from minute_ledger where user_id = %s and kind = 'refund' and ref = %s",
                    (user_id, ref)).fetchone():
        return False
    return _credit(conn, user_id, "purchase", minutes, ref, note)


def sold(conn, user_id, p: Pack, ref: str, cents: int | None = None) -> None:
    """The sale behind a purchase, for the books: the pack and what was paid (`cents`, after any promotion code;
    the pack's price when not given), once per ref (0.87.0)."""
    conn.execute("insert into sales (ref, user_id, pack, minutes, cents) values (%s, %s, %s, %s, %s) "
                 "on conflict (ref) do nothing", (ref, user_id, p.id, p.minutes, p.cents if cents is None else cents))
    # refunded before Stripe's word that it was paid: the sale is a refunded one
    conn.execute("update sales s set refunded_at = l.at from minute_ledger l where s.ref = %s "
                 "and s.refunded_at is null and l.kind = 'refund' and l.ref = s.ref and l.user_id = s.user_id", (ref,))


def refunded(conn, ref: str) -> None:
    """A sale refunded in full, for the books, once: its money is taken back whatever minutes were left to take."""
    conn.execute("update sales set refunded_at = now() where ref = %s and refunded_at is null", (ref,))


def refund(conn, user_id, ref: str) -> int:
    """Take back a refunded purchase's minutes, once, as far as the balance goes; the minutes taken. What's short
    is taken from the holds open now as they're handed back (release). A refund before its purchase is still
    written, for nothing, so the purchase is never credited."""
    _lock(conn, user_id)
    bought = conn.execute("select minutes from minute_ledger where user_id = %s and kind = 'purchase' and ref = %s",
                          (user_id, ref)).fetchone()
    taken = 0 if bought is None else min(bought[0], balance(conn, user_id))
    row = conn.execute(
        "insert into minute_ledger (user_id, kind, minutes, ref) values (%s, 'refund', %s, %s) "
        "on conflict (user_id, kind, ref) do nothing returning id", (user_id, -taken, ref)).fetchone()
    if row is None:
        return 0
    conn.execute("update users set minutes = minutes - %s where id = %s", (taken, user_id))
    return taken


def owed(conn, user_id, script: str | None, minutes: int) -> int:
    """What recording `minutes` of the script tagged `script` (see tag) costs now: nothing the first time an
    already-paid script is recorded again, else all of it."""
    if not script:
        return minutes
    paid, again = conn.execute(
        "select count(*) filter (where minutes < 0), count(*) filter (where minutes = 0) from minute_ledger "
        "where user_id = %s and kind = 'record' and kept and tag = %s", (user_id, script)).fetchone()
    return 0 if paid and again < FREE_AGAIN else minutes


def _released(conn, user_id, ref: str) -> bool:
    return conn.execute("select 1 from minute_ledger where user_id = %s and kind = 'release' and ref = %s",
                        (user_id, ref)).fetchone() is not None


def hold(conn, user_id, ref, minutes: int, script: str | None = None) -> bool:
    """Take a recording's minutes from the balance, as the hold `ref` (the turn's job id); False, with nothing
    changed, when the balance doesn't cover it. Asked again for the same `ref` (a turn that records on its own
    re-prices a script whose build failed), the open hold becomes the new price: the difference taken, or handed
    back. A hold already kept stays as it is; one handed back holds nothing more."""
    ref = str(ref)
    _lock(conn, user_id)
    charge = owed(conn, user_id, script, max(1, int(minutes)))
    row = conn.execute("select id, minutes, kept from minute_ledger where user_id = %s and kind = 'record' "
                       "and ref = %s", (user_id, ref)).fetchone()
    if row is not None:
        held_id, held, kept = row
        if kept:
            return True
        if _released(conn, user_id, ref):
            return False
        more = charge + held   # held is negative
        if conn.execute("update users set minutes = minutes - %s where id = %s and minutes >= %s",
                        (more, user_id, more)).rowcount != 1:
            return False
        conn.execute("update minute_ledger set minutes = %s, tag = %s where id = %s", (-charge, script, held_id))
        return True
    if conn.execute("update users set minutes = minutes - %s where id = %s and minutes >= %s",
                    (charge, user_id, charge)).rowcount != 1:
        return False
    conn.execute("insert into minute_ledger (user_id, kind, minutes, ref, tag) values (%s, 'record', %s, %s, %s)",
                 (user_id, -charge, ref, script))
    return True


def keep(conn, user_id, ref) -> bool:
    """The hold's recording was made and stored: it's never handed back. A hold handed back already (its turn
    reaped while it still ran, then swept) is held again, as a kept row of its own (ref `<ref>:kept`, the same
    minutes and tag). False when the balance no longer covers that: the recording is the listener's anyway,
    unpaid, and never counts as paid (owed). With no hold, nothing changes."""
    ref = str(ref)
    _lock(conn, user_id)
    row = conn.execute("select minutes, kept, tag from minute_ledger where user_id = %s and kind = 'record' "
                       "and ref = %s", (user_id, ref)).fetchone()
    if row is None or row[1]:
        return True
    held, _, script = row
    if not _released(conn, user_id, ref):
        conn.execute("update minute_ledger set kept = true where user_id = %s and kind = 'record' and ref = %s",
                     (user_id, ref))
        return True
    again = f"{ref}:kept"
    if conn.execute("select 1 from minute_ledger where user_id = %s and kind = 'record' and ref = %s",
                    (user_id, again)).fetchone():
        return True
    if conn.execute("update users set minutes = minutes + %s where id = %s and minutes + %s >= 0",
                    (held, user_id, held)).rowcount != 1:
        return False
    conn.execute("insert into minute_ledger (user_id, kind, minutes, ref, tag, kept) "
                 "values (%s, 'record', %s, %s, %s, true)", (user_id, held, again, script))
    return True


def release(conn, user_id, ref) -> int:
    """Hand back a hold whose recording was never kept, once; the minutes handed back. A refund made while the
    hold was open, which found too few minutes to take, takes what it was short from these first: its row grows
    by them, so the ledger's sum is still the balance."""
    ref = str(ref)
    _lock(conn, user_id)
    row = conn.execute("select id, minutes from minute_ledger where user_id = %s and kind = 'record' and ref = %s "
                       "and not kept", (user_id, ref)).fetchone()
    if row is None:
        return 0
    held_id, back = row[0], -row[1]
    if not _credit(conn, user_id, "release", back, ref):
        return 0
    # closed for the sweep (0.111.0): the release row above stays what hold and keep go by
    conn.execute("update minute_ledger set released = true where id = %s", (held_id,))
    left = back
    refunds = conn.execute(
        "select r.id, coalesce(p.minutes, 0) + r.minutes from minute_ledger r left join minute_ledger p "
        "on p.user_id = r.user_id and p.kind = 'purchase' and p.ref = r.ref "
        "where r.user_id = %s and r.kind = 'refund' and r.id > %s order by r.id", (user_id, held_id)).fetchall()
    for refund_id, short in refunds:
        take = min(short, left)
        if take <= 0:
            continue
        conn.execute("update minute_ledger set minutes = minutes - %s where id = %s", (take, refund_id))
        conn.execute("update users set minutes = minutes - %s where id = %s", (take, user_id))
        left -= take
    return left


def apply_stripe_event(conn, event) -> None:
    """Stripe's word (a billing.Event, signature already checked) applied to the ledger and the books: a pack paid
    for is credited and sold, a refund taken back and marked; each once however often Stripe sends it (the ledger's
    unique refs). An account deleted since it paid has nothing left to credit, but the books still keep the money.
    No commit."""
    if conn.execute("select 1 from users where id = %s for update", (event.user_id,)).fetchone() is None:
        if event.kind == "paid":
            sold(conn, None, event.pack, event.ref, event.cents)
        else:   # a refund before Stripe's word that it was paid: the sale is written now, refunded, so the
            if event.pack is not None:   # paid event that follows finds it and adds no unrefunded sale
                sold(conn, None, event.pack, event.ref)
            refunded(conn, event.ref)
        return
    if event.kind == "paid":
        purchase(conn, event.user_id, event.pack.minutes, event.ref, event.pack.label)
        sold(conn, event.user_id, event.pack, event.ref, event.cents)
    else:
        refund(conn, event.user_id, event.ref)
        refunded(conn, event.ref)


def sweep(conn) -> int:
    """Hand back every hold left by a turn that never finished (a worker that died, a job reaped): one that's
    neither kept nor released, whose job is no longer queued or running. The holds handed back."""
    rows = conn.execute(
        "select h.user_id, h.ref from minute_ledger h where h.kind = 'record' and not h.kept and not h.released "
        "and h.at < now() - make_interval(mins => %s) "
        # still asked: a worker on 0.110.0, running during the deploy, releases without setting `released`
        "and not exists (select 1 from minute_ledger r where r.user_id = h.user_id and r.kind = 'release' "
        "                and r.ref = h.ref) "
        # a hold's ref is its turn's job id; a `<ref>:kept` row is never open, so never asked about here
        "and not exists (select 1 from jobs j where j.id = (case when h.ref ~ '^[0-9]{1,18}$' then h.ref::bigint end) "
        "                and j.user_id = h.user_id and j.state in ('queued', 'running'))", (STALE_MINUTES,)).fetchall()
    for user_id, ref in rows:
        release(conn, user_id, ref)
    return len(rows)


def turns_today(conn, user_id) -> int:
    """Turns this listener started in the last 24 hours."""
    return conn.execute("select count(*) from jobs where user_id = %s and kind = 'turn' "
                        "and created_at > now() - interval '24 hours'", (user_id,)).fetchone()[0]


WORDS = {"grant": "Minutes to start with", "purchase": "Minutes bought", "record": "A recording",
         "release": "Handed back: no recording was made", "refund": "A refunded purchase"}


def history(conn, user_id, limit: int = 30) -> list[dict]:
    """The newest ledger rows, as the page shows them (a hold that cost nothing and one handed back are left out
    with their release, so the list reads as what was bought and what was recorded)."""
    rows = conn.execute(
        "select l.at, l.kind, l.minutes, l.note from minute_ledger l where l.user_id = %s "
        "and l.kind <> 'release' and not (l.kind = 'record' and not l.kept) order by l.at desc, l.id desc limit %s",
        (user_id, limit)).fetchall()
    return [{"at": at.isoformat(), "kind": kind, "minutes": n, "what": note or WORDS[kind]}
            for at, kind, n, note in rows]
