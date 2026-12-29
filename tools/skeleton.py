"""An agent's plan laid out as a skeleton draft: `./harmonicfitness skeleton <draft> --plan <plan.json>`.

The agent picks the session (each movement from today's menu, its dose, its load, the rest after it, the rounds);
code lays out the clock, which a writer got wrong often enough to be refused and asked again (seconds that don't add
up, a movement off the menu, a rest folded into a set). It prints the skeleton: the `movements:` line, then a segment
for the opening, each set (its go, its reps or its story's place, the other side for a one-sided movement, its rest
cue), each rest on its own (where the stories go), and the close, its seconds settled to the request.

The skeleton is a block draft (lay_out_blocks, docs/script-clock-design.md) unless HARMONICFITNESS_BLOCKS=0:
the welcome, each rest (which leads into a set, and is at least as long as that set's setup takes this listener), each
set's work, the change between its sides, and the close, every block a fixed length. Settling then moves talk and
lengthens rests, never work. A part with `"fixed": true` has rests that are its method's dose, kept as planned, so
each of them between two of its sets has to be written, CHANGE seconds or more.

The plan, as JSON: {"parts": [{"name": "Circuit", "rounds": 3, "rest_after": 60, "transition": 0, "items":
[{"movement": "<id>", "seconds": 45 | null, "reps": 12 | null, "load": "light band", "rest": 15}]}]}. A timed item
gives `seconds` (a side, for a one-sided movement), a counted one `reps` (a side).
"""
import functools
import json
import math
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import cli  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402
import fileio  # noqa: E402
import sessions  # noqa: E402

OPENING = 60        # the welcome: the AI line, today's limits, the plan in a breath
OPENING_LEAST = 45  # and never less, whatever the settling needs
CLOSE_LEAST = 30
CLOSE = 60          # the close, after any cool-down
BRISK = (45, 40)    # both, for a listener who knows the moves (sessions.toml's [moving] levels): the time is for the sets
CUES = 5            # the go and the rest cue said around a set's work
STORY_LEAST = 40    # a steady timed set this long carries a story's place during the work
STORY_FLOOR = 30    # and one this long, when the content plan wants more places than the longer sets give
SETUP = 10          # a movement's set-up when the catalog gives none
TIMED_REP = 5       # the seconds a rep of a timed movement (an inchworm) takes, when it's given in reps
# a rest this long is a segment of its own, where a story can go; a shorter one is the set's changeover, its seconds
# the set's (a five-second "Rest" segment is a few words the host must find, and a listener hears no rest in it)
REST_SEGMENT = 20
# how far the settling may move each kind of segment, as a share of its seconds, in this order
STRETCH = (("talk", 0.5), ("easy", 0.25), ("rest", 0.2), ("work", 0.15))
LEAST_REST = 10
STEP = 5
# a block draft (lay_out_blocks)
BLOCK_STRETCH = (("talk", 0.5), ("rest", 0.5))   # work, a change and a method's own rest ("dose") are in neither
# a plan that's short gives a little to the rests first, where the stories go, then to the talk, then the rests again: talk
# first gave two listeners a ninety-second welcome and goodbye (2026-12-27)
BLOCK_GROW = (("rest", 0.2), ("talk", 0.5), ("rest", 0.2))
BRISK_GROW = (("rest", 0.1), ("talk", 0.25))   # past this a plan for someone experienced needs more work, not more rest
EASED_LEAST = 30    # a warm-up or cool-down movement code shortens keeps this many seconds
CHANGE = 5          # seconds from "switch" to "go", unless the item's `change` asks for more; a method's least rest
TAUGHT_IN = 15      # a method's rest this long teaches the next move in it, a little longer the first time round: stopping
#                     to teach a whole loop first took 160 of one listener's 1,200 seconds (2026-12-27)
BLOCK_STORY = 30    # timed work this long can carry a story
REST_STORY = 20     # and so can a rest with this much beyond its setup
# no movement in more than this many working sets (a warm-up's or cool-down's rehearsal of it aside): listeners
# want variety more than a fourth round of the same squat (the maintainer, 2026-12-16), and three, as sessions.toml's
# loop_rounds and the strength doses allow, is the planner's to use (2026-12-17: two refused a plain three-round
# circuit and cost a paid plan again, both of the real folder's 30-minute runs)
MOST_SETS = 3   # the listener's max_sets may lower it: the brief saves it in the menu's request (2026-12-19)


class Refused(errors.HarmonicFitnessError):
    """A plan code won't lay out. Its class is the reason the site logs (cli's `kind:` line), so each reason the
    planner can cause has its own; the message, which may name movements, is for the planner alone."""


class OffMenu(Refused):
    """A movement that isn't on today's menu."""


class TooManySets(Refused):
    """A movement in more working sets than today's most."""


class ShortRest(Refused):
    """A method's own rest too short to name the next movement in, between two sets of a fixed part of a block
    draft."""


class TooShort(Refused):
    """The plan's seconds fall short of the request by more than settling can add."""


class TooLong(Refused):
    """The plan's seconds run over the request by more than settling can take away."""


def _menu_ids(menu):
    return {e["id"] for e in menu.get("movements", [])}


def _menu_side(menu, mid):
    """The one side today's menu allows a movement on ("right"), or None for both."""
    return next((e.get("side") for e in menu.get("movements", []) if e["id"] == mid), None)


def _movement(cat, menu, word):
    m = catalog.resolve(cat, str(word).strip())
    return m if m is not None and m.id in _menu_ids(menu) else None


AIM = re.compile(r"\b(aim for|target of) (\d+|[a-z]+(?:-[a-z]+)?)\b"
                 r"(?![ -]*(?:lbs?|pounds?|kgs?|kilos?|percent|%|sec\w*|s|min\w*)\b)", re.IGNORECASE)   # reps, never a weight or a time
LOWERED = re.compile(r"\b(\d+|[a-z]+)[- ]seconds? (?:lowering|down|negative|eccentric)", re.IGNORECASE)


def _count(word):
    """A whole number to a hundred, in figures or words, or None."""
    import mend
    return int(word) if word.isdigit() else next((n for n in range(1, 100) if mend.number(n) == word.lower()), None)


def _rep(m, load, pace):
    """A rep's seconds at today's load: the catalog's, and what a slower lowering adds past the second it holds."""
    slow = LOWERED.search(load)
    return max(m.seconds_per_rep, 1) * pace + max((slow and _count(slow.group(1)) or 1) - 1, 0)


FULL = 0.8     # of a timed set, what its reps to aim for should fill at least
RAISED = 4 / 3   # and the most a plan's own number is raised to get there: past that the load was meant to be heavy


def _reachable(load, seconds, rep, fill=False):
    """`load` with its reps to aim for no more than its set has time for: twelve slow presses in forty seconds sent a
    lifter past the clock (2026-12-27). With `fill`, no fewer than keep them working through it either: twelve squats
    were done in twenty-seven of forty-five seconds. Changed here, never sent back to be planned again."""
    def said(hit):
        import mend
        want, fits = _count(hit.group(2)), max(int(seconds / rep), 1)
        if not want:
            return hit.group(0)
        least = min(math.ceil(FULL * seconds / rep), round(want * RAISED)) if fill else 0
        reps = min(max(want, least), fits)
        return f"{hit.group(1)} {mend.number(reps)}" if reps != want else hit.group(0)
    return AIM.sub(said, load)


class Set:
    """One item as it's laid out: a movement, counted or timed, on both sides, or on the one the menu allows."""

    def __init__(self, m, item, side, pace, fill=False):
        self.m, self.side = m, side
        self.sides = 2 if m.sided and not side else 1
        timed = m.measure == "time" or not item.get("reps")
        if timed and item.get("reps") and not item.get("seconds"):   # a timed movement given reps: their seconds
            self.seconds = max(math.ceil(int(item["reps"]) * max(m.seconds_per_rep, TIMED_REP) / STEP) * STEP, 20)
        else:
            self.seconds = int(item.get("seconds") or m.hold_seconds or 30)
        self.reps = None if timed else int(item["reps"])
        self.load = str(item.get("load") or "").strip()
        rep = _rep(m, self.load, pace)
        if not self.reps and m.measure != "time":
            self.load = _reachable(self.load, self.seconds, rep, fill)
        self.dose = (self.reps * rep if self.reps else self.seconds) * self.sides
        self.dose = math.ceil(self.dose)

    def label_dose(self):
        each = " a side" if self.sides == 2 else ""
        only = f", {self.side} side only" if self.side else ""
        return (f"{self.reps} reps{each}" if self.reps else f"{self.seconds} seconds{each}") + only

    def work_seconds(self):
        return self.dose + (self.m.transition_seconds or SETUP) + CUES

    def story_seconds(self):
        """Its steady timed work, in seconds (0 for a counted set): what a story's place needs."""
        return 0 if self.reps else self.dose

    def body(self, story):
        if self.reps:
            if self.sides == 2:
                return f"[count 3 go] [reps {self.reps}]\n\n[cue switch] [reps {self.reps}]\n\n[cue rest]"
            return f"[count 3 go] [reps {self.reps}]\n\n[cue rest]"
        place = "\n[story] [/story]" if story else ""
        if self.sides == 2:
            return f"[count 3 go]{place}\n\n[cue switch]\n\n[count 3 rest]"
        return f"[count 3 go]{place}\n\n[count 3 rest]"


def most_sets(menu) -> int:
    """The most working sets of one movement today: the menu's max_sets (the listener's, as the brief read it) under
    MOST_SETS, else MOST_SETS."""
    v = (menu.get("request") or {}).get("max_sets") if isinstance(menu, dict) else None
    return min(v, MOST_SETS) if type(v) is int and v >= 1 else MOST_SETS


def _checked(plan, menu, cat):
    """The plan's parts, refused when there are none, a movement is off today's menu or one has too many sets."""
    parts = plan.get("parts") if isinstance(plan, dict) else None
    if not isinstance(parts, list) or not parts:
        raise Refused("the plan has no parts: give at least one, each with its items")
    off = [str(i.get("movement")) for p in parts for i in (p.get("items") or [])
           if _movement(cat, menu, i.get("movement", "")) is None]
    if off:
        raise OffMenu("not on today's menu: " + ", ".join(dict.fromkeys(off))
                      + ". Pick each movement from the brief's menu, by its id.")
    counted = {}
    for p in parts:
        if not any(w in str(p.get("name") or "").lower() for w in ("warm", "cool", "mobility", "stretch")):
            for i in p.get("items") or []:
                m = _movement(cat, menu, i["movement"])
                counted[m.id] = counted.get(m.id, 0) + max(int(p.get("rounds") or 1), 1)
    most = most_sets(menu)
    many = [f"{cat.movements[mid].name} ({n} sets)" for mid, n in counted.items() if n > most]
    if many:
        raise TooManySets((f"no movement in more than {most} working set{'s' if most > 1 else ''} (the listener's choice): "
                           if most < MOST_SETS else f"no movement in more than {most} working sets: ") + ", ".join(many)
                      + ". Give the other sets to other movements from the menu, for variety.")
    return parts


def _easy(name):
    return any(w in name.lower() for w in ("warm", "cool"))


def _label(part, one, k, rounds):
    """A set's label: its movement first, its round or its warm-up's name, its dose and its load."""
    title = one.m.name[:1].upper() + one.m.name[1:]
    load = one.load
    if _easy(part):
        return f"{part}: {title}, {one.label_dose()}"
    return (f"{title} set {k}, " if rounds > 1 else f"{title}, ") + one.label_dose() \
        + (f", {load}" if load and load.lower() != "bodyweight" else "")


def _places(timed, seconds, nth, least, in_work):
    """Which of the `timed` sets carry a story: half of those `least` seconds or longer, a movement's later sets
    before its first (`nth`, the lesson), and at least `in_work` where sets of STORY_FLOOR or longer allow."""
    steady = [i for i in timed if seconds[i] >= least]
    ranked = []
    for n in sorted({nth[i] for i in steady}, reverse=True):
        same = [i for i in steady if nth[i] == n]
        ranked += same[::2] + same[1::2]   # spread within a round: every other set first
    places = set(ranked[:-(-len(steady) // 2)])
    for i in ranked[len(places):] + sorted(set(timed) - set(steady), key=lambda i: -seconds[i]):
        if len(places) >= in_work or seconds[i] < STORY_FLOOR:
            break
        places.add(i)
    return places


def _segments(plan, menu, cat, pace, in_work=0):
    """[(kind, seconds, label, body, work seconds)] as planned, before settling: kind is talk, easy (a warm-up's or
    cool-down's item), work or rest. A steady timed work set of STORY_LEAST seconds or more gets a story's place;
    under `in_work` places (the content plan's In the work), the longest of the shorter timed sets get one too."""
    parts = _checked(plan, menu, cat)
    rows = [["talk", OPENING, "Welcome", None]]
    for p in parts:
        name = str(p.get("name") or "Work").strip()
        # a warm-up's or cool-down's items are easy; a part named for mobility or stretching is the session's work,
        # whose holds carry its stories (a stretch laid out as easy had none in its holds, 2026-12-16)
        easy = _easy(name)
        rounds = max(int(p.get("rounds") or 1), 1)
        items = p.get("items") or []
        if p.get("transition"):
            rows.append(["talk", int(p["transition"]), "Transition", None])
        for k in range(1, rounds + 1):
            for j, item in enumerate(items):
                m = _movement(cat, menu, item["movement"])
                one = Set(m, item, _menu_side(menu, m.id), pace)
                label = _label(name, one, k, rounds)
                rows.append(["easy" if easy else "work", one.work_seconds(), label, one])
                rest = int(item.get("rest") or 0)
                if j == len(items) - 1 and k < rounds and p.get("rest_after"):
                    rest = int(p["rest_after"])
                if rest >= REST_SEGMENT:
                    rows.append(["rest", rest, "Rest", None])
                elif rest > 0:   # the changeover to the next set: this set's seconds, named, so the writer
                    rows[-1][1] += rest   # coaches it after the rest cue and the build's quiet goes there
                    rows[-1][2] += f", then {rest} seconds' rest"
    rows.append(["talk", CLOSE, "Close", None])
    # half the steady sets carry a piece (the rests carry the rest), and at least In the work: the shorter timed
    # sets, longest first, when the longer ones run out. A movement's later sets come first and its first set last:
    # the first is the lesson, which a story squeezed, and a later set left without one was filled by teaching it
    # again (2026-12-19: goblet squat set 1 had one line before its go; bench press set 3 its whole lesson again)
    timed = [i for i, r in enumerate(rows) if r[0] == "work" and r[3].story_seconds()]
    done, nth = {}, {}
    for i, r in enumerate(rows):
        if r[0] == "work":
            done[r[3].m.id] = nth[i] = done.get(r[3].m.id, 0) + 1
    places = _places(timed, {i: rows[i][3].story_seconds() for i in timed}, nth, STORY_LEAST, in_work)
    return [(k, s, label, one.body(i in places) if one else "", one.dose if one else 0)
            for i, (k, s, label, one) in enumerate(rows)]


def _least(seg):
    """The fewest seconds settling may leave a segment: the opening its safety words, a rest a breath, a set its
    dose and cues."""
    kind, secs, label, _, work = seg
    if kind == "talk":
        return OPENING_LEAST if label == "Welcome" else CLOSE_LEAST
    return LEAST_REST if kind == "rest" else work + CUES


def _eased(segs):
    """Where a block plan too long should give way: its warm-up and cool-down as laid out, setups and all, since a planner
    told only that it was over cut the main sets (2026-12-27: half of twenty minutes went to one listener's warm-up
    and cool-down). "" for an ordinary draft, whose bodies are text."""
    took, waiting, last = {"warm": 0, "cool": 0}, 0, ""
    for kind, secs, label, facts, _ in segs:
        if not isinstance(facts, dict):
            return ""
        if kind in ("rest", "dose"):
            waiting = secs
        elif kind == "work" or label == "Switch sides":
            part = next((p for p in took if label.lower().startswith(p)), last if label == "Switch sides" else "")
            if part:
                took[part] += waiting + secs
            waiting, last = 0, part
        else:
            waiting = 0
    said = [f"the {name} {took[p]}" for p, name in (("warm", "warm-up"), ("cool", "cool-down")) if took[p]]
    return (f" With their setups, {' and '.join(said)} seconds of it: shorten those first, to the brief's times, and keep "
            "the main sets.") if said else ""


def _settle(segs, want, stretch=STRETCH, least=_least, step=STEP):
    """The segments' seconds moved to add up to `want`: talk first, then a warm-up's or cool-down's items, then the
    rests, then a set's set-up time, each by its share at most, in steps of five (a block draft's `stretch`, floors
    and step are its own). Refused past what they can take, but for a few seconds over (draft.over_ok)."""
    secs = [seg[1] for seg in segs]
    diff = want - sum(secs)
    for kind, share in stretch:
        if not diff:
            break
        idx = [i for i, seg in enumerate(segs) if seg[0] == kind]
        room = [math.floor(secs[i] * share / step) * step for i in idx]
        if diff < 0:   # never a rest the plan set: a sprint's ratio and a method's fixed rest are the dose
            room = [0 if kind == "rest" else max(min(r, secs[i] - least(segs[i])), 0) for i, r in zip(idx, room)]
        total = sum(room)
        if not total:
            continue
        take, moved, sign = min(abs(diff), total), 0, 1 if diff > 0 else -1
        given = {}
        for i, r in zip(idx, room):
            given[i] = min(r, round(take * r / total / step) * step, take - moved)
            moved += given[i]
        for i, r in zip(idx, room):   # what rounding left, where there's room
            more = min(take - moved, r - given[i])
            if more > 0:
                given[i] += more
                moved += more
        for i, g in given.items():
            secs[i] += sign * g
        diff -= sign * moved
    if not draft.over_ok(want - diff, want):
        planned = sum(seg[1] for seg in segs)
        short = want > planned
        raise (TooShort if short else TooLong)(
            f"the plan comes to {planned} seconds, {abs(want - planned)} "
            f"{'short of' if short else 'over'} the request's {want}: "
            f"{'add' if diff > 0 else 'take away'} between {abs(diff)} and {abs(want - planned)} seconds of "
            "work (code settles the rest) and plan again." + ("" if short else _eased(segs)))
    return [(k, s, label, body) for (k, _, label, body, _), s in zip(segs, secs)]


def lay_out(plan, menu, cat, seconds, in_work=0):
    """The skeleton draft's text for `plan`, laid out from today's `menu` and the catalog, `seconds` long, with at
    least `in_work` story places where the plan's timed sets allow."""
    pace = sessions.load().rep_pace
    segs = _settle(_segments(plan, menu, cat, pace, int(in_work or 0)), int(seconds))
    ids = list(dict.fromkeys(_movement(cat, menu, i["movement"]).id for p in plan["parts"] for i in p["items"]))
    lines = ["movements: " + ", ".join(ids), ""]
    for _, secs, label, body in segs:
        lines.append(f"@@ {secs} | {label}")
        if body:
            lines.append(body)
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


@functools.lru_cache(maxsize=None)
def _setup_rules():
    """([setup_seconds], the 10th and 90th percentiles of the catalog's words of setup and rep)."""
    words = [len(f"{m.setup} {m.rep}".split()) for m in catalog.default().movements.values() if not m.draft]
    cuts = statistics.quantiles(words, n=10, method="inclusive")
    return sessions.load().setup_seconds, cuts[0], cuts[-1]


def setup_seconds(m: catalog.Movement, level: str, nth: int, limited: bool) -> int:
    """The least seconds from "rest" to "go" that set up `m`'s set number `nth` for a listener at `level`. A first
    set sits in its range by how much the catalog has to say about the movement, and a `limited` one gets time for
    its one reminder."""
    table, few, many = _setup_rules()
    if nth > 1:
        return table[level]["second" if nth == 2 else "third"]
    least, most = table[level]["first"]
    words = len(f"{m.setup} {m.rep}".split())
    place = min(max((words - few) / max(many - few, 1), 0), 1)
    return round(least + place * (most - least)) + (5 if limited else 0)


def limited(m: catalog.Movement, areas, side) -> bool:
    """Whether today's limits touch `m` for this listener: the menu allows it on one `side` only, or it loads (or,
    resting on the other side, leans on) one of the limited `areas`."""
    return bool(side) or any(m.loads.get(a, 0) or (m.sided and m.support.get(a, 0)) for a in areas)


def _sets(part, menu, cat, pace, level, areas, done):
    """A part's sets in order, each with its movement's running set number (`done`), the seconds its setup takes and
    the rest the plan puts after it."""
    rounds = max(int(part.get("rounds") or 1), 1)
    items = part.get("items") or []
    out, before = [], set(done)   # what an earlier part, the warm-up say, has taught already
    for k in range(1, rounds + 1):
        for j, item in enumerate(items):
            m = _movement(cat, menu, item["movement"])
            side = _menu_side(menu, m.id)
            nth = done[m.id] = done.get(m.id, 0) + 1
            touched = limited(m, areas, side)
            rest = int(item.get("rest") or 0)
            if j == len(items) - 1 and k < rounds and part.get("rest_after"):
                rest = int(part["rest_after"])
            # never where a limit asks for lighter work, nor for a beginner, who paces the set by how it feels
            fill = level != "novice" and not touched and not _easy(str(part.get("name") or ""))
            out.append({"one": Set(m, item, side, pace, fill), "k": k, "rounds": rounds, "nth": nth, "item": item,
                        "setup": setup_seconds(m, level, nth, touched),
                        "lesson": setup_seconds(m, level, 2 if m.id in before else 1, touched), "rest": rest})
    return out


def _block(kind, secs, label, spec="", least=None, **facts):
    """A block as _settle reads it: (kind, seconds, label, its facts, the fewest seconds it may be left)."""
    return (kind, secs, label, dict(facts, spec=spec), secs if least is None else least)


def _talk(label, secs, least):
    return _block("talk", secs, label, "talk", max(least, secs - secs // 2))


def _rest(secs, s=None, dose=False):
    """A rest leading into set `s` (or into the close): its method's dose, or one settling may lengthen."""
    spec = f"rest {s['one'].m.id} {s['nth']}" if s else "rest"
    return _block("dose" if dose else "rest", secs, "Rest", spec, setup=s["setup"] if s else 0)


def _work(part, s):
    """A set's blocks: its work, or for two sides equal work each with the change between."""
    one, nth = s["one"], s["nth"]
    per = math.ceil(one.dose / one.sides)
    label = _label(part, one, s["k"], s["rounds"])
    reps = f" reps={one.reps}" if one.reps else ""
    facts = {"nth": nth, "story": not one.reps and not _easy(part)}   # a warm-up or cool-down carries none, as now

    def work(side, said="", first=True):
        spec = f"work {one.m.id} {nth}" + (f" {side}" if side else "") + reps
        return _block("work", per, label + said, spec, first=first, **facts)

    if one.sides == 1:
        return [work(one.side if one.side in ("left", "right") else "")]
    change = max(int(s["item"].get("change") or 0), CHANGE)
    return [work("first", ", first side"), _block("change", change, "Switch sides", f"change {one.m.id} {nth}"),
            work("second", ", second side", first=False)]


def _brisk(level):
    return level in sessions.load().moving.get("levels", [])


def _blocks(plan, menu, cat, level, pace):
    """The plan's blocks before settling. A rest leads into the set after it, so it lasts the longer of the rest the
    plan put after the set before and that set's setup. A fixed part's own rests are its method's dose, kept as
    planned; where one is under TAUGHT_IN seconds, the whole loop is taught before it starts, and a longer one grows only to set up what's next."""
    parts = _checked(plan, menu, cat)
    opening, close = BRISK if _brisk(level) else (OPENING, CLOSE)
    areas = {str(v).partition("=")[0] for v in (menu.get("request") or {}).get("limits") or []}
    out = [_talk("Welcome", opening, OPENING_LEAST)]
    done, owed, owed_dose = {}, 0, False   # the rest planned after the last set, and whether it's a method's
    for p in parts:
        sets = _sets(p, menu, cat, pace, level, areas, done)
        if not sets:
            continue
        name = str(p.get("name") or "Work").strip()
        fixed, transition = bool(p.get("fixed")), int(p.get("transition") or 0)
        short = next((s for s in sets[:-1] if fixed and s["rest"] < CHANGE), None)
        if short:   # raising it would change the dose, and without it one set's work runs straight into the next
            raise ShortRest(f"{name} is fixed, so each rest between its sets is kept as written, and the one after "
                            f"{short['one'].m.name} is {short['rest']} seconds. Give every item its `rest` (and "
                            f"`rest_after` where it ends a round), {CHANGE} seconds or more, or take `fixed` off.")
        lesson = fixed and any(a["rest"] < min(b["setup"], TAUGHT_IN) for a, b in zip(sets, sets[1:]))
        if lesson:
            teach = transition + sum({s["one"].m.id: s["lesson"] for s in sets}.values())
            secs = max(teach, owed)
            out.append(_talk("Learn the moves", secs, secs))
        elif transition:
            out.append(_talk("Transition", transition, 0))
        for i, s in enumerate(sets):
            if fixed and i:
                out.append(_rest(owed if lesson else max(owed, s["setup"]), s, dose=True))
            elif not lesson:
                out.append(_rest(max(owed, s["setup"]), s))
            out += _work(name, s)
            owed, owed_dose = s["rest"], fixed
    if owed:
        out.append(_rest(owed, dose=owed_dose))
    out.append(_talk("Close", close, CLOSE_LEAST))
    return out


def _nearer(plan, short):
    """The plan again with its warm-up and cool-down a little longer or shorter, a step further each time: a plan a
    minute off is code's to mend, where sending it back cost a paid request (three of five sessions, 2026-12-27). The
    main sets, their rests and a counted set's reps are never touched, nor a warm-up brought under two movements."""
    parts = [dict(p, items=[dict(i) for i in p.get("items") or []]) for p in plan["parts"]]
    ends = [p for p in parts if str(p.get("name") or "").strip().lower().startswith(("warm", "cool"))]
    for item in (i for p in ends for i in p["items"] if i.get("seconds") and not i.get("reps")):
        secs = int(item["seconds"])
        item["seconds"] = round(secs * 1.25 / STEP) * STEP if short else max(round(secs * 0.75 / STEP) * STEP, min(secs, EASED_LEAST))
    yield dict(plan, parts=parts)
    warm = next((p for p in ends if str(p["name"]).strip().lower().startswith("warm")), None)
    while not short and warm and len(warm["items"]) > 2:
        warm["items"].pop()
        yield dict(plan, parts=parts)


def _fitted(plan, menu, cat, level, seconds):
    """The plan's blocks settled to `seconds`: as planned, or nearer it (_nearer), or refused as it was planned."""
    pace, first = sessions.load().rep_pace, None

    def settled(p, stretch=None):
        rows = _blocks(p, menu, cat, level, pace)
        short = sum(row[1] for row in rows) < seconds
        stretch = stretch or (BRISK_GROW if _brisk(level) else BLOCK_GROW)
        return _settle(rows, seconds, stretch if short else BLOCK_STRETCH, lambda row: row[4], 1)
    try:
        return settled(plan)
    except (TooShort, TooLong) as e:
        first = e
    for p in _nearer(plan, isinstance(first, TooShort)):
        try:
            return settled(p, BLOCK_GROW)
        except (TooShort, TooLong):
            continue
    raise first


def lay_out_blocks(plan: dict, menu: dict, cat: catalog.Catalog, seconds: int, in_work: int = 0) -> str:
    """The block draft for `plan`: every block's length fixed, work never moved, `seconds` long in all."""
    level = (menu.get("request") or {}).get("level") or "novice"
    settled = _fitted(plan, menu, cat, level, int(seconds))
    # one side of a two-sided set carries its story: the first
    timed = [i for i, r in enumerate(settled) if r[0] == "work" and r[3]["story"] and r[3]["first"]]
    length = {i: settled[i][1] for i in timed}
    places = _places(timed, length, {i: settled[i][3]["nth"] for i in timed}, BLOCK_STORY, int(in_work or 0))
    places |= {i for i, r in enumerate(settled) if r[0] in ("rest", "dose") and r[1] - r[3]["setup"] >= REST_STORY}
    ids = dict.fromkeys(_movement(cat, menu, i["movement"]).id for p in plan["parts"] for i in p.get("items") or [])
    lines = ["movements: " + ", ".join(ids), "clock: blocks", ""]
    for i, (_, secs, label, facts) in enumerate(settled):
        lines.append(f"@@ {secs} | {facts['spec']} | {label}")
        if i in places:
            lines.append("[story] [/story]")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _listed(segs, words=None):
    """A block draft's segments as --json gives them, each with the `least` and `most` words to write for it and the
    most of a `closing` line over and above them, when `words` holds them (`words` is the most, as before), and
    how a set is worked (`work`: easy, steady, hard or breathing)."""
    import blocks
    rows = [{"n": n, "kind": s["kind"], "movement": s["movement"], "set": s["set"], "side": s["side"],
             "seconds": s["seconds"], "story": any("[story]" in line for _, line in s["lines"]),
             "work": blocks.work(s)}
            for n, s in enumerate(segs, 1)]
    return rows if words is None else [dict(row, words=most, least=least, most=most, closing=closing)
                                           for row, (least, most, closing) in zip(rows, words)]


def block_rows(text, coach):
    """A block draft's blocks, each with the words to write for it at `coach`'s pace (hosting.read_blocks)."""
    segs = draft.parse(text)
    return _listed(segs, _word_ranges(segs, coach))


def blocks_on() -> bool:
    """Whether a plan is laid out as blocks: always, but with HARMONICFITNESS_BLOCKS=0 (the site's way back to its older
    writers' room, which reads the older skeleton)."""
    return os.environ.get("HARMONICFITNESS_BLOCKS", "1") == "1"


def _word_ranges(segs, name):
    """Each block's (least, most, closing) words at coach `name`'s own pace. A made web coach's estimate, from its sample, counts as its
    pace, as in a build; one not made yet has none, and is refused as anywhere else. A local coach not measured yet
    is refused too (exit 3), since a limit from the other coaches' pace would be a guess."""
    import blocks
    import build
    import coachpick
    import context
    import personas
    import voices
    coach = personas.lookup(name)
    voice = personas.voice_for(coach, coachpick.pick(context.render_preferences(), coach, need_key=False))
    if not voices.pace(voice)[1] and not coach.is_web:
        raise errors.CoachError(f"{coach.name}'s speaking rate hasn't been measured yet, so how many words fit each "
                                "block would be a guess. Build the smoke test with them first, or leave --coach out.",
                                exit_code=errors.UNMEASURED)
    ranges = blocks.word_ranges(segs, voice, build.profile_bed())
    return [(*words, closing) for words, closing in zip(ranges, blocks.closings(segs, voice))]


def _read_back(ap, args):
    """`--json --coach` for a block draft that's laid out already: its blocks, and the words to write for each."""
    import blocks
    if not (args.json and args.coach) or args.write:
        ap.error("--plan is needed, except to read a block draft's words back with --json and --coach")
    try:
        with open(args.draft, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise errors.UsageError(f"the draft couldn't be read: {e}") from None
    if not blocks.is_blocks(text):
        raise errors.UsageError("only a block draft's words can be read back; lay this one out with --plan")
    segs = draft.parse(text)
    print(json.dumps({"segments": len(segs), "seconds": sum(x["seconds"] for x in segs),
                      "blocks": _listed(segs, _word_ranges(segs, args.coach))}))
    return 0


def main(argv=None):
    ap = cli.ArgumentParser(prog="harmonicfitness skeleton", allow_abbrev=False,
                            description="Lay out a plan (JSON) as a skeleton draft, from today's menu.")
    ap.add_argument("draft", help="the draft the brief was saved for (me/workouts/<stem>/<stem>.draft.txt)")
    ap.add_argument("--plan", help="the plan, a JSON file; without one, a block draft's own blocks are read as they "
                                   "stand, for --coach's words to write")
    ap.add_argument("--in-work", type=cli.non_negative_int, default=None,
                    help="at least this many story places during timed sets (default: the content plan's In the work "
                         "for the request's length)")
    ap.add_argument("--write", action="store_true", help="write the skeleton to the draft, as well as print it")
    ap.add_argument("--json", action="store_true", help="print the same facts as one object")
    ap.add_argument("--coach", help="give each block of a block draft the least and most words to write for it at this "
                                    "coach's pace: with --json as its `least` and `most` (and `words`, the most) "
                                    "and `closing`")
    args = ap.parse_args(argv)
    if args.plan is None:
        return _read_back(ap, args)
    try:
        menu = fileio.read_json(draft.menu_path(args.draft), dict)
    except (OSError, ValueError):
        raise Refused("no menu beside this draft: run brief with --save for it first") from None
    try:
        with open(args.plan, encoding="utf-8") as f:
            plan = json.load(f)
    except (OSError, ValueError) as e:
        raise errors.UsageError(f"the plan couldn't be read as JSON: {e}") from None
    seconds = int(menu.get("seconds") or 0)
    in_work = args.in_work
    if in_work is None:
        import content
        recipe = content.recipe()
        in_work = content.band(recipe, max(round(seconds / 60), 1)).in_work
    clocked = blocks_on()
    text = (lay_out_blocks if clocked else lay_out)(plan, menu, catalog.default(), seconds, in_work)
    wanted = clocked and args.coach is not None
    segs = draft.parse(text) if args.json or wanted else []
    words = _word_ranges(segs, args.coach) if wanted else None
    if args.write:
        fileio.atomic_write(args.draft, text)
    if args.json:
        said = {"draft": text, "segments": len(segs), "seconds": sum(x["seconds"] for x in segs),
                "story_places": text.count("[story] [/story]"), "written": bool(args.write)}
        if clocked:
            said["blocks"] = _listed(segs, words)
        print(json.dumps(said))
    else:
        print(text, end="")
        if words:
            print(f"\nWords to write for each block with {args.coach} (0 to 0: none needed):")
            for n, (seg, (least, most, closing)) in enumerate(zip(segs, words), 1):
                print(f"{n:>3} {least:>4} to {most:<4} {seg['label']}"
                      + (f"  (then a closing line of at most {closing})" if closing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(main))
