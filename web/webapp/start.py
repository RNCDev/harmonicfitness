"""What the first screen's sentence is filled in with: `GET /api/start`.

    "Hey [coach], give me [25 minutes] of [strength] at [home]. Go easy on my [left knee]."

`gather` writes the listener's files to a temporary folder and runs two read-only engine commands there
(`coaches list --json`, `coverage --json`), side by side, each in its own process, so HARMONICFITNESS_HOME is
never set in this one. `shape` turns the files and those two answers into the response; it is pure (no
database, no paths) and is what the tests exercise. Only the site's own coaches speak (hosted.coaches), each
ready, on the site's key.

The answer is kept a while per listener (`cached`, `remember`), under what it was made from: the files'
versions (`store.fingerprint`), the chosen coach and the day. Any change to one of those
makes a fresh answer, so a page load usually skips the files and the engine altogether.
"""
import json
import os
import re
import tempfile
import threading
import time
import tomllib
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from . import engine, enginelib, folder, hosted

MINUTES_DEFAULT, MINUTES_MIN, MINUTES_MAX = 25, 10, 60
FIRST_MINUTES = 10   # the setup skill's quick start ends with a ten-minute workout
READ_TIMEOUT = 60   # seconds per engine command; a cold start on the server is slower than a laptop's
KEEP_SECONDS = 3600   # how long an answer is kept for a listener whose files don't change
KEEP_USERS = 256      # answers kept at once; the least recently asked goes first

_kept: OrderedDict = OrderedDict()   # user id -> (what it was made from, when, the answer)
_kept_lock = threading.Lock()


def cached(user_id, made_from: tuple) -> dict | None:
    """The answer kept for this listener, if it was made from `made_from` within KEEP_SECONDS."""
    with _kept_lock:
        entry = _kept.get(user_id)
        if entry is None:
            return None
        if entry[0] != made_from or time.monotonic() - entry[1] > KEEP_SECONDS:
            del _kept[user_id]
            return None
        _kept.move_to_end(user_id)
        return entry[2]


def remember(user_id, made_from: tuple, answer: dict) -> None:
    with _kept_lock:
        _kept[user_id] = (made_from, time.monotonic(), answer)
        _kept.move_to_end(user_id)
        while len(_kept) > KEEP_USERS:
            _kept.popitem(last=False)


def forget(user_id) -> None:
    """Drop the listener's kept answer (signing out, deleting the account)."""
    with _kept_lock:
        _kept.pop(user_id, None)

# A preset's words for "...at [label]".
PRESET_LABELS = {"bodyweight": "the park", "hotel-room": "a hotel room", "hotel-gym": "a hotel gym",
                 "full-gym": "the gym"}

# Body parts a suggestion can name, in the order they're offered, and the movement patterns that train each
# (the catalog's patterns; mobility, breathing, balance, locomotion and skill name no body part).
REGIONS = (("legs", ("squat", "hinge", "lunge")), ("back", ("horizontal-pull", "vertical-pull")),
           ("chest", ("horizontal-push",)), ("shoulders", ("vertical-push",)),
           ("core", ("anti-extension", "anti-rotation", "rotation")))
REST_DAYS = 4   # with every body part trained lately, a gap this long still earns a suggestion

_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
          "sixteen seventeen eighteen nineteen").split()
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
         "ninety": 90}


def _number(text: str) -> int | None:
    """The first number in `text`, in digits or words ("25", "twenty-five", "an hour"); None without one."""
    t = text.lower()
    m = re.search(r"\d+", t)
    if m:
        return int(m.group())
    if re.search(r"\bhalf an hour\b", t):
        return 30
    if re.search(r"\b(an|one) hour\b", t):
        return 60
    m = re.search(r"\b(" + "|".join(_TENS) + r")(?:[\s-]+(" + "|".join(_UNITS[1:10]) + r"))?\b", t)
    if m:
        return _TENS[m.group(1)] + (_UNITS.index(m.group(2)) if m.group(2) else 0)
    m = re.search(r"\b(" + "|".join(_UNITS) + r")\b", t)
    return _UNITS.index(m.group(1)) if m else None


def _text(files: dict[str, bytes], path: str) -> str:
    body = files.get(path)
    return body.decode("utf-8", errors="replace") if body else ""


def _front(fm, text: str) -> tuple[dict, str]:
    """(settings, prose) of a context file; a damaged block reads as no settings, never an error."""
    try:
        return fm.front(text)
    except Exception:   # noqa: BLE001 - a hand-edited file the engine's check reports; here it just reads empty
        return {}, text


def _minutes(fm, prose: str) -> int:
    for _, line in fm.section(prose, "Default session"):
        label, _, value = line.lstrip("-* ").partition(":")
        if label.strip().lower() in ("usual length", "length") and value.strip():
            n = _number(value)
            if n is not None:
                return max(MINUTES_MIN, min(MINUTES_MAX, n))
    return MINUTES_DEFAULT


def _kits(ctx, profile: dict, training: dict, presets) -> list[dict]:
    settings = training if "kits" in training else profile
    names = list(ctx.kits(ctx.Profile(settings, "")))
    out = [{"id": n, "label": n, "preset": False} for n in names]
    order = list(PRESET_LABELS)
    for p in sorted(presets, key=lambda p: (order.index(p) if p in order else len(order), p)):
        if p not in names:
            out.append({"id": p, "label": PRESET_LABELS.get(p, p.replace("-", " ")), "preset": True})
    return out


def _limits(health: dict) -> list[dict]:
    rows = health.get("limits")
    rows = [rows] if isinstance(rows, dict) else rows if isinstance(rows, list) else []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        area, side, level = row.get("area"), row.get("side", "both"), row.get("level")
        if isinstance(area, str) and area.strip() and level in ("delicate", "off-limits") \
                and side in ("left", "right", "both"):
            out.append({"area": area.strip(), "side": side, "level": level})
    return out


def _first(name: str) -> str:
    return name[len("Coach "):].strip() if name.startswith("Coach ") and len(name) > 6 else name


def names(voice: str, coach: dict) -> bool:
    """Whether a logged session's coach (its name, folder or first name, any case) is this coach, or a retired one
    this coach took over from (hosted.successor)."""
    v = voice.strip().casefold()
    return v in (coach["name"].casefold(), coach["slug"].casefold(), _first(coach["name"]).casefold()) \
        or hosted.successor(voice) == coach["slug"]


def chosen_holds(coach: dict, day: str, used: list[tuple[str, str]]) -> bool:
    """A coach chosen on the web app on `day` stays the listener's coach until a workout logged on a later
    day used another."""
    return not any(d > day and not names(v, coach) for d, v in used)


def logged(engine_root: str, log_text: str) -> list[tuple[str, str]]:
    """log.md's sessions as (date, coach), oldest first; none when the engine can't read it."""
    try:
        return [(s.date, s.voice) for s in _modules(engine_root)[2].sessions(text=log_text, warn=False)]
    except Exception:   # noqa: BLE001 - a log the engine can't read: no coach used last
        return []


def _words(v) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def _coaches(listed: list, keyed, used: list[tuple[str, str]], services: list[str],
             chosen: tuple[str, str] | None = None) -> list[dict]:
    """The site's coaches (hosted.coaches: the stock local ones its voice service speaks), current first, then those whose service has a key, then the rest; within each, the
    listener's own first, then by service in services.toml's order (the order the engine takes stand-ins in).
    `used` is the logged sessions' (date, coach), oldest first; `chosen` the (slug, day) picked on the web app.
    Current: the chosen coach while it can speak and no session logged on a later day used another; else the
    newest logged session's coach, if it's one of these (passed over, as the engine does, for a coach of
    their own that can speak when that one was a stand-in); else the first ready; else the first."""
    web = [c for c in listed if isinstance(c, dict) and c.get("kind") in ("web", "local")
           and isinstance(c.get("name"), str) and isinstance(c.get("slug"), str)]
    rank = {s: n for n, s in enumerate(services)}
    web.sort(key=lambda c: (bool(c.get("shipped", True)), rank.get(c.get("service"), len(rank))))
    coaches = [{"slug": c["slug"], "name": c["name"], "first": _first(c["name"]), "service": c.get("service"),
                "service_name": c.get("service_name"), "ready": bool(c.get("speaks_here")) or c.get("service") in keyed,
                # own: one the listener made (a stand-in whose voice was made in their account, as Reed's, isn't)
                "own": not c.get("shipped", True) and not c.get("placeholder"), "current": False,
                "_stand_in": bool(c.get("placeholder")),
                # for the gallery: how the coach sounds and talks, a sample to play, the cost, made on first use
                "description": _words(c.get("description")), "tone": _words(c.get("tone")),
                "sample": bool(c.get("sample")),
                "usd_per_workout": c.get("usd_per_workout") if isinstance(c.get("usd_per_workout"), (int, float))
                and not isinstance(c.get("usd_per_workout"), bool) else None,
                "pending": bool(c.get("pending")), "powered_by": _words(c.get("powered_by")),
                # a stock voice's "f" or "m", for the Coaches page's Women and Men
                "gender": c.get("gender") if c.get("gender") in ("f", "m") else None}
               for c in web]
    if not coaches:
        return []

    def find(voice: str):
        return next((c for c in coaches if names(voice, c)), None)
    current = None
    if chosen is not None:
        slug, day = chosen
        pick = next((c for c in coaches if c["slug"] == slug and c["ready"]), None)
        if pick is not None and chosen_holds(pick, day, used):
            current = pick
    if current is None:
        current = next((c for c in map(find, (v for _, v in reversed(used))) if c is not None), None)
        if current is not None and current["_stand_in"]:
            current = next((c for c in coaches if c["own"] and c["ready"]), current)
    current = current or next((c for c in coaches if c["ready"]), coaches[0])
    current["current"] = True
    ordered = [current] + [c for c in coaches if c is not current and c["ready"]] \
        + [c for c in coaches if c is not current and not c["ready"]]
    for c in ordered:
        del c["_stand_in"]
    return ordered


def _suggest(coverage: dict | None, goals) -> dict | None:
    """A body part not trained this week (or left out last time), else a gap since the last session;
    None with no log or nothing to say."""
    if not isinstance(coverage, dict) or not coverage.get("sessions"):
        return None
    week = coverage.get("week") if isinstance(coverage.get("week"), dict) else {}
    last = coverage.get("covered") if isinstance(coverage.get("covered"), dict) else {}
    if "strength" in goals:
        for part, patterns in REGIONS:
            if all(not week.get(p) for p in patterns):
                return {"goal": "strength", "target": part, "reason": f"{part}: not trained this week"}
        for part, patterns in REGIONS:
            if all(not last.get(p) for p in patterns):
                return {"goal": "strength", "target": part, "reason": f"{part}: left out last time"}
    since = coverage.get("days_since")
    if isinstance(since, int) and since >= REST_DAYS and "general" in goals:
        return {"goal": "general", "target": None, "reason": f"{since} days since your last session"}
    return None


_mods: dict[str, list] = {}


def _modules(engine_root: str) -> list:
    """The engine's frontmatter, context and sessionlog modules, imported (under enginelib's guard) once."""
    if engine_root not in _mods:
        _mods[engine_root] = enginelib.modules(engine_root, "frontmatter", "context", "sessionlog")
    return _mods[engine_root]


def shape(files: dict[str, bytes], coaches: list, coverage: dict | None, *, engine_root: str,
          presets, goals, services: list[str], chosen: tuple[str, str] | None = None, voiced: bool = True) -> dict:
    """The response, from the listener's files (path -> bytes), `coaches list --json`'s coaches and
    `coverage --json` (None when it didn't run); `presets`, `goals` and `services` are the engine's lists
    (enginelib.lists, enginelib.services); `chosen` is the coach picked on the web app, as (slug, day), or None.
    Only the site's own coaches speak (hosted.coaches), every one ready, and a workout costs minutes, so no coach
    carries a price."""
    fm, ctx, _ = _modules(engine_root)
    keyed = {hosted.SERVICE}
    coaches = [{**c, "usd_per_workout": None} for c in hosted.coaches(coaches, voiced)]
    profile, _ = _front(fm, _text(files, "profile.md"))
    training, training_prose = _front(fm, _text(files, "training.md"))
    health, _ = _front(fm, _text(files, "health.md"))
    try:
        settings = tomllib.loads(_text(files, "settings.toml"))
    except tomllib.TOMLDecodeError:
        settings = {}
    # "quick" only while the line says so: finishing setup removes it (the setup skill), and no line is a full setup,
    # as the engine's check reads it (tools/check.py, setup_stage)
    setup = str(settings.get("setup", profile.get("setup", ""))).strip().lower()
    used = logged(engine_root, _text(files, "log.md"))
    if "default session" not in training_prose.lower():   # a folder from before the profile's split
        training_prose = _front(fm, _text(files, "profile.md"))[1]
    return {
        "coaches": _coaches(coaches, frozenset(keyed), used, list(services), chosen),
        "kits": _kits(ctx, profile, training, presets),
        # a new listener (no level yet) is offered the quick start's ten-minute first workout
        "minutes": _minutes(fm, training_prose) if profile.get("experience") else FIRST_MINUTES,
        "limits": _limits(health),
        "suggest": _suggest(coverage, goals),
        "setup_quick": setup == "quick",
        # no level yet: the first screen asks the quick start's first questions with the request
        "new": not profile.get("experience"),
    }


def _json(r: engine.Result) -> dict | None:
    if r.code != 0:
        return None
    try:
        out = json.loads(r.stdout)
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


def gather(engine_root: str, files: dict[str, bytes], chosen: tuple[str, str] | None = None,
           voiced: bool = True) -> dict:
    """Blocking: the listener's files (over the starter template, so the engine always sees a whole folder)
    in a temporary folder, the two engine reads (side by side: both only read), then `shape`. Neither
    command's output leaves here."""
    goals, presets = enginelib.lists(engine_root)
    with tempfile.TemporaryDirectory(prefix="wt-start-") as tmp:
        home = os.path.join(tmp, "me")
        os.mkdir(home)
        folder.materialize(hosted.engine_files({**folder.seed(engine_root), **files}), home)
        with ThreadPoolExecutor(2) as pool:
            reads = [pool.submit(engine.run, engine_root, home, argv, timeout=READ_TIMEOUT)
                     for argv in (["coaches", "list", "--json"], ["coverage", "--json"])]
            listed, coverage = (_json(r.result()) for r in reads)
    coaches = listed.get("coaches") if listed else None
    return shape(files, coaches if isinstance(coaches, list) else [], coverage,
                 engine_root=engine_root, presets=presets, goals=goals,
                 services=list(enginelib.services(engine_root)), chosen=chosen, voiced=voiced)
