"""An agent's plan laid out as a skeleton draft: `./harmonicfitness skeleton <draft> --plan <plan.json>`.

The agent picks the session (each movement from today's menu, its dose, its load, the rest after it, the rounds);
code lays out the clock, which a writer got wrong often enough to be refused and asked again (seconds that don't add
up, a movement off the menu, a rest folded into a set). It prints the skeleton: the `movements:` line, then a segment
for the opening, each set (its go, its reps or its story's place, the other side for a one-sided movement, its rest
cue), each rest on its own (where the stories go), and the close, its seconds settled to the request.

The plan, as JSON: {"parts": [{"name": "Circuit", "rounds": 3, "rest_after": 60, "transition": 0, "items":
[{"movement": "<id>", "seconds": 45 | null, "reps": 12 | null, "load": "light band", "rest": 15}]}]}. A timed item
gives `seconds` (a side, for a one-sided movement), a counted one `reps` (a side).
"""
import json
import math
import os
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


class Set:
    """One item as it's laid out: a movement, counted or timed, on both sides, or on the one the menu allows."""

    def __init__(self, m, item, side, pace):
        self.m, self.side = m, side
        self.sides = 2 if m.sided and not side else 1
        timed = m.measure == "time" or not item.get("reps")
        if timed and item.get("reps") and not item.get("seconds"):   # a timed movement given reps: their seconds
            self.seconds = max(math.ceil(int(item["reps"]) * max(m.seconds_per_rep, TIMED_REP) / STEP) * STEP, 20)
        else:
            self.seconds = int(item.get("seconds") or m.hold_seconds or 30)
        self.reps = None if timed else int(item["reps"])
        self.dose = (self.reps * max(m.seconds_per_rep, 1) * pace if self.reps else self.seconds) * self.sides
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


def _segments(plan, menu, cat, pace, in_work=0):
    """[(kind, seconds, label, body, work seconds)] as planned, before settling: kind is talk, easy (a warm-up's or
    cool-down's item), work or rest. A steady timed work set of STORY_LEAST seconds or more gets a story's place;
    under `in_work` places (the content plan's In the work), the longest of the shorter timed sets get one too."""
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
    rows = [["talk", OPENING, "Welcome", None]]
    for p in parts:
        name = str(p.get("name") or "Work").strip()
        # a warm-up's or cool-down's items are easy; a part named for mobility or stretching is the session's work,
        # whose holds carry its stories (a stretch laid out as easy had none in its holds, 2026-12-16)
        easy = any(w in name.lower() for w in ("warm", "cool"))
        rounds = max(int(p.get("rounds") or 1), 1)
        items = p.get("items") or []
        if p.get("transition"):
            rows.append(["talk", int(p["transition"]), "Transition", None])
        for k in range(1, rounds + 1):
            for j, item in enumerate(items):
                m = _movement(cat, menu, item["movement"])
                one = Set(m, item, _menu_side(menu, m.id), pace)
                title = m.name[:1].upper() + m.name[1:]
                load = str(item.get("load") or "").strip()
                if easy:
                    label = f"{name}: {title}, {one.label_dose()}"
                else:
                    label = (f"{title} set {k}, " if rounds > 1 else f"{title}, ") + one.label_dose() \
                        + (f", {load}" if load and load.lower() != "bodyweight" else "")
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
    steady = [i for i in timed if rows[i][3].story_seconds() >= STORY_LEAST]
    done, nth = {}, {}
    for i, r in enumerate(rows):
        if r[0] == "work":
            done[r[3].m.id] = nth[i] = done.get(r[3].m.id, 0) + 1
    ranked = []
    for n in sorted({nth[i] for i in steady}, reverse=True):
        same = [i for i in steady if nth[i] == n]
        ranked += same[::2] + same[1::2]   # spread within a round: every other set first
    places = set(ranked[:-(-len(steady) // 2)])
    for i in ranked[len(places):] + sorted(set(timed) - set(steady), key=lambda i: -rows[i][3].story_seconds()):
        if len(places) >= in_work or rows[i][3].story_seconds() < STORY_FLOOR:
            break
        places.add(i)
    return [(k, s, label, one.body(i in places) if one else "", one.dose if one else 0)
            for i, (k, s, label, one) in enumerate(rows)]


def _least(seg):
    """The fewest seconds settling may leave a segment: the opening its safety words, a rest a breath, a set its
    dose and cues."""
    kind, secs, label, _, work = seg
    if kind == "talk":
        return OPENING_LEAST if label == "Welcome" else CLOSE_LEAST
    return LEAST_REST if kind == "rest" else work + CUES


def _settle(segs, want):
    """The segments' seconds moved to add up to `want`: talk first, then a warm-up's or cool-down's items, then the
    rests, then a set's set-up time, each by its share at most, in steps of five. Refused past what they can take,
    but for a few seconds over (draft.over_ok)."""
    secs = [seg[1] for seg in segs]
    diff = want - sum(secs)
    for kind, share in STRETCH:
        if not diff:
            break
        idx = [i for i, seg in enumerate(segs) if seg[0] == kind]
        room = [math.floor(secs[i] * share / STEP) * STEP for i in idx]
        if diff < 0:   # never a rest the plan set: a sprint's ratio and a method's fixed rest are the dose
            room = [0 if kind == "rest" else max(min(r, secs[i] - _least(segs[i])), 0) for i, r in zip(idx, room)]
        total = sum(room)
        if not total:
            continue
        take, moved, sign = min(abs(diff), total), 0, 1 if diff > 0 else -1
        given = {}
        for i, r in zip(idx, room):
            given[i] = min(r, round(take * r / total / STEP) * STEP, take - moved)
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
            "work (code settles the rest) and plan again.")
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


def main(argv=None):
    ap = cli.ArgumentParser(prog="harmonicfitness skeleton", allow_abbrev=False,
                            description="Lay out a plan (JSON) as a skeleton draft, from today's menu.")
    ap.add_argument("draft", help="the draft the brief was saved for (me/workouts/<stem>/<stem>.draft.txt)")
    ap.add_argument("--plan", required=True, help="the plan, a JSON file")
    ap.add_argument("--in-work", type=cli.non_negative_int, default=None,
                    help="at least this many story places during timed sets (default: the content plan's In the work "
                         "for the request's length)")
    ap.add_argument("--write", action="store_true", help="write the skeleton to the draft, as well as print it")
    ap.add_argument("--json", action="store_true", help="print the same facts as one object")
    args = ap.parse_args(argv)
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
    text = lay_out(plan, menu, catalog.default(), seconds, in_work)
    if args.write:
        fileio.atomic_write(args.draft, text)
    if args.json:
        segs = draft.parse(text)
        print(json.dumps({"draft": text, "segments": len(segs), "seconds": sum(x["seconds"] for x in segs),
                          "story_places": text.count("[story] [/story]"), "written": bool(args.write)}))
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(main))
