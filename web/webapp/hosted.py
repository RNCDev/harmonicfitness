"""The site's own account: its OpenRouter key writes every workout, its voice service speaks every one, and listeners
pay in minutes (webapp.minutes). The web app runs no other way since 0.88.0: listeners never add keys. What that
fixes is here: the writing service, the voice service and which coaches it speaks.

Since 0.96.0 the voice is the site's own: the ten stock local coaches, spoken by Phonon on a private Fly machine
(web/voiceservice) that runs only while a recording needs it. A minute is sold against that machine's time, so no
other voice records here (agent.tools._record refuses it), and with no voice service set the site records nothing."""

SERVICE = "openrouter"             # the one provider that writes
KEY_VAR = "OPENROUTER_API_KEY"     # how the engine is handed the site's key (never a listener's)
URL_VAR = "HARMONICFITNESS_VOICE_URL"      # how the engine is handed the voice service's address
TOKEN_VAR = "HARMONICFITNESS_VOICE_TOKEN"  # and its token (scrubbed from what the engine prints, as the key is)
VOICE_ROUTE = "voice-service"      # the route a build on the voice service prices and records under (tools/records.py)
VOICE_NAME = "Phonon"               # the voice the site's coaches speak with, as the pages name it
DEFAULT = "coach-mike-local"       # the site's coach when a listener has chosen none, or chose one no longer here
CHARS_A_MINUTE = 650               # about what a minute of a workout speaks: a length, when no plan gives one

# what a listener reads when the site's own account is what failed: nothing they can fix, so no key talk
DOWN = "The service that writes and speaks your workouts isn't answering just now. Try again in a little while."
# what the model is told when the site has no voice service: no workout can be recorded, so none is written
UNAVAILABLE = ("Recording isn't available on this site just now: " + DOWN + " Tell the listener that in a line, and "
               "write no workout until it is.")


def speaks(coach: dict, voiced: bool = True) -> bool:
    """Whether a coach (a row of the engine's `coaches list --json`) records on the site: a stock local coach, which
    the voice service speaks, while the site has one (`voiced`)."""
    return voiced and bool(coach.get("shipped")) and coach.get("kind") == "local" and not coach.get("placeholder")


def coaches(listed: list, voiced: bool = True) -> list[dict]:
    """The site's coaches, of a listing's, the default (DEFAULT) first: each marked as speaking here (the site
    speaks them), whatever the listing said of this computer, on the voice service, by Phonon. None when the site
    has no voice service."""
    rows = [{**c, "speaks_here": True, "default": c.get("slug") == DEFAULT, "service": VOICE_ROUTE,
             "service_name": VOICE_NAME}
            for c in listed if isinstance(c, dict) and speaks(c, voiced)]
    return sorted(rows, key=lambda c: not c["default"])


def default(rows: list[dict]) -> dict | None:
    """The site's default coach of its coaches (`coaches`), else the first, else None."""
    return next((c for c in rows if c.get("slug") == DEFAULT), rows[0] if rows else None)


def find(listed: list, name: str | None, voiced: bool = True) -> dict | None:
    """The hosted coach called `name` (its name, folder or first name, any case), or None."""
    want = (name or "").strip().casefold()
    if not want:
        return None
    for c in coaches(listed, voiced):
        full = str(c.get("name") or "")
        first = full.removeprefix("Coach ").split(" ")[0] if full else ""
        if want in (full.casefold(), str(c.get("slug") or "").casefold(), first.casefold(),
                    f"coach {first}".casefold()):
            return c
    return None
