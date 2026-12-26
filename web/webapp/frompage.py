"""A workout for later asked for with the first screen's own button (0.117.0, docs/schedule-from-page-design.md): the
page has filled in every blank, so where nothing's left to ask the server plans it from the picks at once, with no job
and no model. The picks are data, never read back out of the sentence. Whatever isn't plain (a pick the page doesn't
offer, health notes that don't read cleanly, pain in recent feedback, a listener who is new) goes to the agent, as
every typed message does.

No limit is decided here: the plan's line says the day's marks, never lighter than health.md's, and the turn that
writes the workout reads health.md fresh and screens it as ever."""
import datetime
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, StringConstraints, ValidationError

from . import later as scheduling, turns

# the page's workouts (client/src/lib/request.ts, TYPES)
TYPES = ("full-body workout", "strength workout", "cardio workout", "mobility session", "leg workout",
         "upper-body workout", "core workout")
MINUTES_MOST = 60
PLACES = {"hotel-room": "in a hotel room", "hotel-gym": "in a hotel gym", "full-gym": "at the gym",
          "bodyweight": "with no equipment"}
SIDED = frozenset({"foot", "ankle", "calf", "knee", "hamstring", "hip", "groin", "rib", "shoulder", "elbow", "wrist"})
AREAS = SIDED | {"neck", "low back"}
RANK = {"easy": 1, "off": 2}

FEEDBACK_DAYS = 14   # how long a mention of pain sends the listener's requests to the agent, who asks about it
# broad on purpose: a false match only costs the wait for the agent
PAIN = re.compile(r"\b(pain\w*|sore\w*|hurt\w*|(head|back|stomach)?ach(e|es|ed|ing|y)|twing\w*|sharp\w*|tweak\w*|pulled|strain\w*|"
                  r"sprain\w*|swell\w*|swollen|numb\w*|tingl\w*|injur\w*|stiff\w*|cramp\w*|pinch\w*|throb\w*|dizz\w*|"
                  r"faint\w*|light-?\s?headed\w*)\b", re.IGNORECASE)
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def hurting(feedback: list[str], today: datetime.date) -> bool:
    """Whether feedback from the last FEEDBACK_DAYS mentions pain; a line with no day it can read counts as recent."""
    since = (today - datetime.timedelta(days=FEEDBACK_DAYS)).isoformat()
    for line in feedback:
        day = DAY.match(line)
        if (day is None or day.group() >= since) and PAIN.search(line):
            return True
    return False


Word = Annotated[StrictStr, StringConstraints(min_length=1, max_length=120)]


class Picks(BaseModel):
    model_config = ConfigDict(extra="forbid")
    coach: Word                                             # the coach's slug
    minutes: Annotated[StrictInt, Field(ge=5, le=MINUTES_MOST)]
    type: Word
    kit: Word                                               # a kit's id, or a preset's
    preset: StrictBool
    body: Annotated[dict[Word, Literal["easy", "off"]], Field(max_length=2 * len(AREAS))]


def _side(key: str) -> tuple[str, str]:
    """("left", "knee") from "left knee"; ("", "low back") without a side."""
    side, _, area = key.partition(" ")
    return (side, area) if side in ("left", "right") else ("", key)


def _said(key: str) -> str:
    side, area = _side(key)
    return f"{area} (both sides)" if not side and area in SIDED else key


def _list(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def marks(body: dict[str, str], limits: list[dict]) -> dict[str, str]:
    """The day's marks: the listener's picks, with each of health.md's limits (as `start` gives them) added where a pick
    is lighter or missing, so none is ever said lighter than it stands."""
    out = dict(body)
    for row in limits:
        level = "off" if row["level"] == "off-limits" else "easy"
        area = row["area"].replace("-", " ")
        keys = [f"{row['side']} {area}"] if row["side"] in ("left", "right") else [area]
        if keys == [area] and any(f"{s} {area}" in out for s in ("left", "right")):
            keys = [f"left {area}", f"right {area}"]   # the page splits a limit on both sides once one is tapped
        for key in keys:
            now = max(RANK.get(out.get(key), 0), RANK.get(out.get(_side(key)[1]), 0))
            if now < RANK[level]:
                out[key] = level
    return out


def plan(picks: object, answer: dict, later: dict) -> tuple[dict, str] | None:
    """(the conversation's `later` with its plan and estimate, the line that says it), or None when the agent should
    take the request. `answer` is the first screen's own (start.gather); `later` the time, as the route read it."""
    if answer.get("nothing_to_ask") is not True:
        return None
    try:
        p = Picks.model_validate(picks)
    except ValidationError:
        return None
    coach = next((c for c in answer["coaches"] if c["slug"] == p.coach and c["ready"]), None)
    kit = next((k for k in answer["kits"] if k["id"] == p.kit and k["preset"] is p.preset), None)
    if coach is None or kit is None or p.type not in TYPES or any(_side(k)[1] not in AREAS for k in p.body):
        return None
    if p.preset and p.kit not in PLACES:
        return None
    where = PLACES[p.kit] if p.preset else "at home" if p.kit.lower() == "home" else f"with your {kit['label']} kit"
    today = marks(p.body, answer["limits"])
    easy = [_said(k) for k, v in today.items() if v == "easy"]
    off = [_said(k) for k, v in today.items() if v == "off"]
    care = " and ".join(([f"go easy on your {_list(easy)}"] if easy else []) + ([f"keep off your {_list(off)}"] if off else []))
    said = (f"{'An' if p.minutes in (8, 11, 18) else 'A'} {p.minutes}-minute {p.type} {where}, "
            + (f"and I'll {care}." if care else "with no physical limitations.")
            + f"\n\n{turns.press_schedule(later['local'])}")
    # `picked`: no agent has read this request yet, so the first turn that does is given it (handlers/turn.py)
    return dict(later, **scheduling.estimate(p.minutes, coach["name"]), picked=True), said
