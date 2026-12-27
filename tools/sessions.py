"""Session methods and dose rules (format 2): knowledge/sessions.toml.

A method is the shape of a session's main work: its goals, length, levels, how warm-up, cool-down
and an optional finisher share the time, the kind of work and the blocks of patterns that fill it.
The dose tables give each intensity's ranges by level. `load` reads the file, `problems` checks it
against the movement catalog, one plain sentence per fault, `ranked` orders the methods that fit today,
and `dose` gives an intensity's ranges for a level.
Library only; the command line lives elsewhere.
"""
import tomllib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

import catalog
import errors
import paths

FORMAT = 2
WORK = ("sets", "pairs", "rounds", "timed", "intervals", "holds")
OPTIONAL_DOSE_KEYS = ("bodyweight_reps", "timed_seconds")   # checked when present
# transition_seconds (strength): the switch between movements, where nothing but the change happens: between the
# stations of a timed loop or a circuit, and between the two halves of a pair
ALL_OUT_KEYS = ("most_seconds", "rest_ratio")   # [all_out]: what counts as a sprint, and how long it rests
DOSE_KEYS = {
    "strength": ("sets", "reps", "rest_seconds", "transition_seconds", "hard_sets_per_session", "bodyweight_reps",
                 "timed_seconds"),
    "conditioning": ("work_seconds", "rest_seconds", "rounds", "efforts_per_session"),
    "mobility": ("hold_seconds", "rounds"),
    "skill": ("drill_seconds", "rounds"),
}


@dataclass
class Method:
    name: str
    about: str
    goals: List[str]
    minutes: List[int]
    levels: List[str]
    warmup: dict
    cooldown: dict
    work: str
    finisher: Optional[dict] = None
    needs: List[str] = field(default_factory=list)
    rest_seconds: Optional[List[int]] = None   # rounds and timed: the rest between rounds, in place of the dose's
    loop_stations: Optional[List[int]] = None  # rounds and timed: the stations in a loop before its round's rest
    loop_rounds: Optional[int] = None          # rounds and timed: the most rounds of one loop; more work is another loop


@dataclass
class Sessions:
    format: int
    goals: List[str]
    methods: Dict[str, Method]
    dose: Dict[str, Dict[str, dict]]
    all_out: Dict[str, int] = field(default_factory=dict)   # most_seconds, rest_ratio: how sprints rest
    rep_pace: float = 1.0   # [timing]: what the brief multiplies each catalog seconds_per_rep by
    setup_seconds: Dict[str, dict] = field(default_factory=dict)   # by level: first [least, most], second, third
    moving: Dict[str, list] = field(default_factory=dict)   # levels, and the share of a session moving: heavy, circuit


def _method(name: str, raw: dict) -> Method:
    return Method(
        name=name, about=raw.get("about", ""), goals=list(raw.get("goals", [])),
        minutes=list(raw.get("minutes", [])), levels=list(raw.get("levels", [])),
        warmup=dict(raw.get("warmup", {})), cooldown=dict(raw.get("cooldown", {})),
        work=raw.get("work", ""),
        finisher=dict(raw["finisher"]) if "finisher" in raw else None,
        needs=list(raw.get("needs", [])),
        rest_seconds=list(raw["rest_seconds"]) if "rest_seconds" in raw else None,
        loop_stations=list(raw["loop_stations"]) if "loop_stations" in raw else None,
        loop_rounds=raw.get("loop_rounds"))


def load(path: Optional[str] = None) -> Sessions:
    """Read the session rules at `path` (default: the shipped file)."""
    path = path or paths.SESSIONS
    with open(path, "rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:   # the file's fault (exit 1), never the command's
            raise errors.ContextError(f"{paths.show(path)} isn't valid TOML: {e}") from e
    return Sessions(
        format=data.get("format", 0), goals=list(data.get("goals", [])),
        methods={name: _method(name, raw) for name, raw in data.get("methods", {}).items()},
        dose={k: {lv: dict(t) for lv, t in v.items()} for k, v in data.get("dose", {}).items()},
        all_out=dict(data.get("all_out", {})),
        rep_pace=data.get("timing", {}).get("rep_pace", 1.0),
        setup_seconds={lv: dict(t) for lv, t in data.get("setup_seconds", {}).items()},
        moving=dict(data.get("moving", {})))


MOVING = {"strength": "heavy", "targeted": "heavy", "general": "circuit", "conditioning": "circuit"}


def moving(s: Sessions, goal: str, level: str) -> Optional[List[float]]:
    """The [least, most] share of a session of `goal` a listener at `level` spends moving, or None where none is set."""
    return s.moving.get(MOVING.get(goal, "")) if level in s.moving.get("levels", []) else None


def _range_fault(value) -> Optional[str]:
    """What is wrong with a [least, most] pair, or None."""
    if not (isinstance(value, list) and len(value) == 2 and all(isinstance(x, (int, float)) for x in value)):
        return "is not a pair of numbers"
    if value[0] > value[1]:
        return "is inverted"
    return None


def problems(s: Sessions, cat: catalog.Catalog) -> List[str]:
    out: List[str] = []
    if s.format != FORMAT:
        out.append(f"The session file has format {s.format}; this version reads format {FORMAT}.")
    for name, m in s.methods.items():
        fault = catalog.spoken_fault(m.about)
        if not m.about:
            out.append(f"Method {name} has no about.")
        elif fault:
            out.append(f"The about of method {name} has {fault} in it: \"{m.about}\".")
        for g in m.goals:
            if g not in s.goals:
                out.append(f"Method {name} has the unknown goal \"{g}\".")
        for lv in m.levels:
            if lv not in catalog.LEVELS:
                out.append(f"Method {name} has the unknown level \"{lv}\".")
        if not m.goals or not m.levels:
            out.append(f"Method {name} needs at least one goal and one level.")
        fault = _range_fault(m.minutes)
        if fault:
            out.append(f"The minutes of method {name} {fault}: {m.minutes}.")
        for label, part in (("warmup", m.warmup), ("cooldown", m.cooldown), ("finisher", m.finisher)):
            if part is None:
                continue
            fault = _range_fault(part.get("seconds"))
            if fault:
                out.append(f"The {label} seconds of method {name} {fault}: {part.get('seconds')}.")
            if not 0 <= part.get("share", -1) <= 1:
                out.append(f"The {label} share of method {name} is not between zero and one.")
        if m.work not in WORK:
            out.append(f"Method {name} has the unknown work \"{m.work}\" (choose from: {', '.join(WORK)}).")
        for need in m.needs:
            for alt in need.split("|"):
                if alt not in cat.equipment:
                    out.append(f"Method {name} needs the unknown equipment \"{alt}\".")
        if m.rest_seconds is not None:
            fault = _range_fault(m.rest_seconds)
            if fault:
                out.append(f"The rest_seconds of method {name} {fault}: {m.rest_seconds}.")
            elif m.work not in ("rounds", "timed"):
                out.append(f"Method {name} has rest_seconds, which only a rounds or timed method uses.")
        if m.loop_stations is not None:
            fault = _range_fault(m.loop_stations)
            if fault:
                out.append(f"The loop_stations of method {name} {fault}: {m.loop_stations}.")
            elif m.work not in ("rounds", "timed"):
                out.append(f"Method {name} has loop_stations, which only a rounds or timed method uses.")
        if m.loop_rounds is not None:
            if not isinstance(m.loop_rounds, int) or isinstance(m.loop_rounds, bool) or m.loop_rounds < 1:
                out.append(f"The loop_rounds of method {name} is {m.loop_rounds}; it needs a whole number above zero.")
            elif m.work not in ("rounds", "timed"):
                out.append(f"Method {name} has loop_rounds, which only a rounds or timed method uses.")
    pace = s.rep_pace
    if not isinstance(pace, (int, float)) or isinstance(pace, bool) or not 0.3 <= pace <= 2:
        out.append(f"The timing rep_pace is {pace}; it needs a number from 0.3 to 2.")
    for key in ALL_OUT_KEYS:
        value = s.all_out.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            out.append(f"The all_out {key} is {value}; it needs a whole number above zero.")
    for key in ("heavy", "circuit"):
        fault = _range_fault(s.moving.get(key))
        if fault:
            out.append(f"The moving share {key} {fault}: {s.moving.get(key)}.")
    for lv in catalog.LEVELS:
        table = s.setup_seconds.get(lv, {})
        fault = _range_fault(table.get("first"))
        if fault:
            out.append(f"The setup_seconds for {lv} first {fault}: {table.get('first')}.")
        for key in ("second", "third"):
            value = table.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                out.append(f"The setup_seconds for {lv} {key} is {value}; it needs a whole number above zero.")
    for intensity, keys in DOSE_KEYS.items():
        table = s.dose.get(intensity, {})
        for lv in catalog.LEVELS:
            if lv not in table:
                out.append(f"The {intensity} dose has no {lv} level.")
                continue
            for key in keys:
                if key in OPTIONAL_DOSE_KEYS and key not in table[lv]:
                    continue
                fault = _range_fault(table[lv].get(key))
                if fault:
                    out.append(f"The {intensity} dose for {lv} {key} {fault}: {table[lv].get(key)}.")
    return out


def fitting(s: Sessions, goal: str, minutes: float, level: str, equipment: Set[str]) -> List[Method]:
    """Every method, in file order, that suits the goal, length, level and kit."""
    return [m for m in s.methods.values()
            if goal in m.goals and m.minutes[0] <= minutes <= m.minutes[1] and level in m.levels
            and all(any(alt in equipment for alt in need.split("|")) for need in m.needs)]


def ranked(s: Sessions, goal: str, minutes: float, level: str, equipment: Set[str],
           last_format: Optional[str] = None) -> List[Method]:
    """The fitting methods, best first: by where the goal sits in each method's goals (first goal
    first), then file order; within that, the last session's method moves to the back."""
    fits = sorted(fitting(s, goal, minutes, level, equipment), key=lambda m: m.goals.index(goal))
    return [m for m in fits if m.name != last_format] + [m for m in fits if m.name == last_format]


def dose(s: Sessions, intensity: str, level: str) -> dict:
    """An intensity's ranges for a level, each [least, most]."""
    return s.dose[intensity][level]
