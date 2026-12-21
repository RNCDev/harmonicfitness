"""The worker's upkeep (0.111.2, out of worker.py): stale jobs reaped on every pass, and once a minute expired
MP3s, unused clips, minutes held by dead turns and finished jobs swept, with OpenRouter's count of the site key's
spend read every ten minutes. Run by one lane only (worker.lanes gives it to the quick one)."""
import time

from . import clipcache, config, costs, jobs, log, media, minutes, retention
from .jobctx import _quietly_rollback

SWEEP_EVERY = 60   # seconds between the main lane's sweeps of expired media, unused clips and finished jobs
SPEND_EVERY = 600  # seconds between readings of OpenRouter's own count of the site key's spend
_last_spend = [float("-inf")]
_last_sweep = [float("-inf")]


def due() -> bool:
    """Whether the sweeps are due (at most once a SWEEP_EVERY, not on every five-second poll), marking them done."""
    now = time.monotonic()
    if now - _last_sweep[0] < SWEEP_EVERY:
        return False
    _last_sweep[0] = now
    return True


def run(conn, settings: config.Settings) -> None:
    """Reap stale jobs and, when they're due, run the sweeps; each sweep commits its own."""
    jobs.reap(conn)
    if not due():
        return
    media.sweep(conn)
    clipcache.prune(conn)
    if minutes.sweep(conn):   # holds a dead turn left: handed back
        conn.commit()
    if time.monotonic() - _last_spend[0] >= SPEND_EVERY:
        _last_spend[0] = time.monotonic()
        try:
            if costs.read_spend(conn, settings.openrouter_key) is not None:
                conn.commit()
        except Exception as e:  # noqa: BLE001 - the books miss a reading; the next one comes
            _quietly_rollback(conn)
            log.failure("reading OpenRouter's spend failed", e)
    gone = retention.sweep(conn)
    if any(gone.values()):
        log.event("worker: swept " + ", ".join(f"{n} {t}" for t, n in gone.items() if n))
