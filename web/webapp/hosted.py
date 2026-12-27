"""The site's own account: its OpenRouter key writes every workout, its voice service speaks every one, and listeners
pay in minutes (webapp.minutes). The web app runs no other way since 0.88.0: listeners never add keys. What that
fixes is here: the writing service, the voice service and which coaches it speaks.

The coaches are the ten stock local ones, spoken in one of three ways (VOICES; config.Settings.voice says which): with
HARMONICFITNESS_SITE_VOICE=heygen, by HeyGen Voice, and by Qwen-Audio when HeyGen fails a recording (BACKUP); with
qwen, by Qwen-Audio on Alibaba Cloud alone, both through the site's own OpenRouter key; or by Phonon on the site's own
Fly machine (web/voiceservice, since 0.96.0). The pages name the one that speaks. A minute is
sold against that voice's cost, so no other voice records here (agent.tools._record refuses it), and with neither set
the site records nothing."""
from typing import NamedTuple

SERVICE = "openrouter"             # the one provider that writes
KEY_VAR = "OPENROUTER_API_KEY"     # how the engine is handed the site's key (never a listener's)
URL_VAR = "HARMONICFITNESS_VOICE_URL"      # how the engine is handed the voice service's address
TOKEN_VAR = "HARMONICFITNESS_VOICE_TOKEN"  # and its token (scrubbed from what the engine prints, as the key is)
SITE_VOICE_VAR = "HARMONICFITNESS_SITE_VOICE"   # how the engine is told which of ROUTED's voices the coaches speak with
VOICE_ROUTE = "voice-service"      # the route a build on the voice service prices and records under (tools/records.py)


class Voice(NamedTuple):
    """One way the site speaks: the service a build prices under (and the page's privacy note names), the model that
    build must name (None: the service has only the one), and the model's name and own page, as the pages show them."""
    service: str
    model: str | None
    name: str
    page: str


VOICES = {
    "phonon": Voice(VOICE_ROUTE, None, "Phonon", "https://huggingface.co/gradium/phonon-31m-en"),
    "heygen": Voice(SERVICE, "heygen/heygen-voice-1-turbo", "HeyGen Voice Turbo",
                    "https://openrouter.ai/heygen/heygen-voice-1-turbo"),
    "qwen": Voice(SERVICE, "qwen/qwen-audio-3.1-tts-flash", "Qwen-Audio 3.1 TTS Flash",
                  "https://openrouter.ai/qwen/qwen-audio-3.1-tts-flash"),
}
ROUTED = ("heygen", "qwen")        # the voices that speak through the site's OpenRouter key
# Who records a workout, whole, when the first voice failed it: never two voices in one workout (agent.tools._record).
# It costs less than the first, so a price the listener approved still holds
BACKUP = {"heygen": "qwen"}
DEFAULT = "coach-mike-local"       # the site's coach when a listener has chosen none, or chose one no longer here
CHARS_A_MINUTE = 650               # about what a minute of a workout speaks: a length, when no plan gives one

# what a listener reads when the site's own account is what failed: nothing they can fix, so no key talk
DOWN = "The service that writes and speaks your workouts isn't answering just now. Try again in a little while."
# what the model is told when the site has no voice service: no workout can be recorded, so none is written
UNAVAILABLE = ("Recording isn't available on this site just now: " + DOWN + " Tell the listener that in a line, and "
               "write no workout until it is.")


# The coaches the site spoke before the Phonon coaches (0.96.0), and the two retired since, each with its match among today's: the same
# gender, then the closest energy and tone (migration 028 moves a saved choice by this same table). A log or a coach
# used last that names one of these finds its match here, so the listener keeps the coach the site moved them to,
# rather than the default. The old local coaches' folders follow their new coach (their names are its aliases).
RETIRED = {
    "coach-cole-openrouter": "coach-russell-local",
    "coach-hank-openrouter": "coach-mike-local",
    "coach-dev-openrouter": "coach-danny-local",
    "coach-ben-openrouter": "coach-mike-local",
    "coach-drew-openrouter": "coach-chris-local",
    "coach-paul-openrouter": "coach-russell-local",
    "coach-ana-openrouter": "coach-zoey-local",
    "coach-zoe-openrouter": "coach-amy-local",
    "coach-ruth-openrouter": "coach-zoey-local",
    "coach-lena-openrouter": "coach-tina-local",
    "coach-elise-openrouter": "coach-harper-local",
    "coach-jo-openrouter": "coach-amy-local",
    "coach-maya-local": "coach-amy-local",
    "coach-kate-local": "coach-amy-local",
    "coach-helen-local": "coach-zoey-local",
    "coach-claire-local": "coach-tina-local",
    "coach-rosa-local": "coach-harper-local",
    "coach-theo-local": "coach-danny-local",
    "coach-marcus-local": "coach-danny-local",
    "coach-callum-local": "coach-chris-local",
    "coach-andy-local": "coach-mike-local",
    "coach-demo-local": "coach-mike-local",
    "coach-sam-local": "coach-russell-local",
    "coach-jess-local": "coach-amy-local",       # retired when the ten became eight (migration 034)
    "coach-jake-local": "coach-danny-local",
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


def priced_here(cost: dict, voiced: str) -> bool:
    """Whether a price (the engine's `get cost --json`) is for the voice the site speaks with: its service and, on a
    service that has other voices too, its very model."""
    v = VOICES.get(voiced)
    return v is not None and cost.get("service") == v.service and v.model in (None, cost.get("model"))


def speaks(coach: dict, voiced: str = "phonon") -> bool:
    """Whether a coach (a row of the engine's `coaches list --json`) records on the site: a stock local coach, while
    the site has a voice (`voiced`, a key of VOICES)."""
    return voiced in VOICES and bool(coach.get("shipped")) and coach.get("kind") == "local" and not coach.get("placeholder")


def coaches(listed: list, voiced: str = "phonon") -> list[dict]:
    """The site's coaches, of a listing's, the default (DEFAULT) first: each marked as speaking here (the site
    speaks them), whatever the listing said of this computer, by the voice it speaks with, named. None when the site
    has no voice. Every stock coach has a sample on the media bucket in Phonon's voice; in the others, once it's there."""
    v = VOICES.get(voiced)
    rows = [{**c, "speaks_here": True, "default": c.get("slug") == DEFAULT, "service": v.service,
             "service_name": v.name, "service_url": v.page,
             "sample": voiced == "phonon" or voiced in (c.get("site_samples") or [])}
            for c in listed if v and isinstance(c, dict) and speaks(c, voiced)]
    return sorted(rows, key=lambda c: not c["default"])


def default(rows: list[dict]) -> dict | None:
    """The site's default coach of its coaches (`coaches`), else the first, else None."""
    return next((c for c in rows if c.get("slug") == DEFAULT), rows[0] if rows else None)


def find(listed: list, name: str | None, voiced: str = "phonon") -> dict | None:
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
