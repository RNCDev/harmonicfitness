"""How far over the request a workout may run and still be the length asked for: the engine's rule
(tools/draft.py's over_ok, which test_minutes holds this to), for the site's own modules, which don't import it."""
OVER = 15           # seconds
OVER_SHARE = 0.01   # of the request, at most


def over_ok(total: float, want: float) -> bool:
    """Whether `total` seconds is `want`, or over it by no more than a listener would mind; never short."""
    return 0 <= total - want <= min(OVER, want * OVER_SHARE)
