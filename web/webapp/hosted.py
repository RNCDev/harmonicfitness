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
# the model's own page, which the pages' "voiced by Phonon" opens: the repo the engine pins (tools/voices.PHONON_REPO)
VOICE_PAGE = "https://huggingface.co/gradium/phonon-31m-en"
DEFAULT = "coach-mike-local"       # the site's coach when a listener has chosen none, or chose one no longer here
CHARS_A_MINUTE = 650               # about what a minute of a workout speaks: a length, when no plan gives one

# what a listener reads when the site's own account is what failed: nothing they can fix, so no key talk
DOWN = "The service that writes and speaks your workouts isn't answering just now. Try again in a little while."
# what the model is told when the site has no voice service: no workout can be recorded, so none is written
UNAVAILABLE = ("Recording isn't available on this site just now: " + DOWN + " Tell the listener that in a line, and "
               "write no workout until it is.")


# The coaches the site spoke before the ten Phonon coaches (0.96.0), each with its match among the ten: the same
# gender, then the closest energy and tone (migration 028 moves a saved choice by this same table). A log or a coach
# used last that names one of these finds its match here, so the listener keeps the coach the site moved them to,
# rather than the default. The old local coaches' folders follow their new coach (their names are its aliases).
RETIRED = {
    "coach-cole-openrouter": "coach-russell-local",
    "coach-hank-openrouter": "coach-mike-local",
    "coach-dev-openrouter": "coach-jake-local",
    "coach-ben-openrouter": "coach-mike-local",
    "coach-drew-openrouter": "coach-chris-local",
    "coach-paul-openrouter": "coach-russell-local",
    "coach-ana-openrouter": "coach-zoey-local",
    "coach-zoe-openrouter": "coach-jess-local",
    "coach-ruth-openrouter": "coach-zoey-local",
    "coach-lena-openrouter": "coach-tina-local",
    "coach-elise-openrouter": "coach-harper-local",
    "coach-jo-openrouter": "coach-amy-local",
    "coach-maya-local": "coach-jess-local",
    "coach-kate-local": "coach-amy-local",
    "coach-helen-local": "coach-zoey-local",
    "coach-claire-local": "coach-tina-local",
    "coach-rosa-local": "coach-harper-local",
    "coach-theo-local": "coach-jake-local",
    "coach-marcus-local": "coach-danny-local",
    "coach-callum-local": "coach-chris-local",
    "coach-andy-local": "coach-mike-local",
    "coach-demo-local": "coach-mike-local",
    "coach-sam-local": "coach-russell-local",
}


def successor(name: str | None) -> str | None:
    """The folder name of the hosted coach that took over from retired coach `name` (its folder, name or first name,
    any case, as a log names it), or None when `name` isn't one of RETIRED."""
    want = (name or "").strip().casefold()
    if not want:
        return None
    if want in RETIRED:
        return RETIRED[want]
    for old, new in RETIRED.items():
        first = old.split("-")[1]
        if want in (first, f"coach {first}"):
            return new
    return None


def engine_files(files: dict) -> dict:
    """A listener's files as the engine sees them on the site: without their own coaches' folders (coaches/<slug>/...,
    copied up from a computer by `sync`). None of those can record here, and an own coach named as a stock one
    would hide that stock coach from the site's list (personas.shadowed). They stay in the listener's files: what
    isn't written to the engine's folder is never read back, so nothing deletes them."""
    return {p: b for p, b in files.items() if not (p.startswith("coaches/") and p.count("/") >= 2)}


def speaks(coach: dict, voiced: bool = True) -> bool:
    """Whether a coach (a row of the engine's `coaches list --json`) records on the site: a stock local coach, which
    the voice service speaks, while the site has one (`voiced`)."""
    return voiced and bool(coach.get("shipped")) and coach.get("kind") == "local" and not coach.get("placeholder")


def coaches(listed: list, voiced: bool = True) -> list[dict]:
    """The site's coaches, of a listing's, the default (DEFAULT) first: each marked as speaking here (the site
    speaks them), whatever the listing said of this computer, on the voice service, by Phonon. None when the site
    has no voice service."""
    rows = [{**c, "speaks_here": True, "default": c.get("slug") == DEFAULT, "service": VOICE_ROUTE,
             "service_name": VOICE_NAME, "service_url": VOICE_PAGE, "sample": True}   # every stock coach's sample is on the media bucket
            for c in listed if isinstance(c, dict) and speaks(c, voiced)]
    return sorted(rows, key=lambda c: not c["default"])


def default(rows: list[dict]) -> dict | None:
    """The site's default coach of its coaches (`coaches`), else the first, else None."""
    return next((c for c in rows if c.get("slug") == DEFAULT), rows[0] if rows else None)


def find(listed: list, name: str | None, voiced: bool = True) -> dict | None:
    """The hosted coach called `name` (its name, folder or first name, any case), else the one that took over from
    retired coach `name` (successor), or None."""
    want = (name or "").strip().casefold()
    if not want:
        return None
    rows = coaches(listed, voiced)
    for c in rows:
        full = str(c.get("name") or "")
        first = full.removeprefix("Coach ").split(" ")[0] if full else ""
        if want in (full.casefold(), str(c.get("slug") or "").casefold(), first.casefold(),
                    f"coach {first}".casefold()):
            return c
    after = successor(name)
    return next((c for c in rows if c.get("slug") == after), None) if after else None
