#!/usr/bin/env python3
"""Today's brief: the ingredients a session is designed and written from.

The workout skill designs the session itself (method, movements, order, doses, timing) and writes it;
this gathers what that needs, in one Markdown page: the listener, how today fits the week, today's
limits with the clinician's rules and the catalog's limit cues, the safe menu (every movement the kit,
level and limits allow, with its coaching notes), the programming guide for the goal and level, and
the kit's equipment notes. It plans nothing.

    ./harmonicfitness brief --goal strength --minutes 30 --kit home
    ./harmonicfitness brief --goal general --minutes 25 --preset hotel-gym --limit knee=delicate:left \\
        --save me/workouts/2026-10-22-general-25/2026-10-22-general-25.draft.txt

With --save <draft path> it also writes the brief (`<stem>.brief.md`) and the menu (`<stem>.menu.json`)
beside the draft; `./harmonicfitness build` checks the draft's movements against that menu and won't build
without it. The safety screen (tools/screen.py) applies the limits, clinician Avoid: lines, dislikes
and level, and refuses when a [[limits]] row can't be read.
"""
import datetime
import hashlib
import os
import sys
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import cli  # noqa: E402
import errors  # noqa: E402
import context  # noqa: E402
import sessionlog  # noqa: E402
import health  # noqa: E402
import frontmatter  # noqa: E402
import coverage  # noqa: E402
import draft  # noqa: E402
import menu  # noqa: E402
import fileio  # noqa: E402
import paths  # noqa: E402
import playbook  # noqa: E402
import repeats  # noqa: E402
import screen  # noqa: E402
import sessions  # noqa: E402
import skeleton  # noqa: E402
import syncrules  # noqa: E402
import voices  # noqa: E402

KNOWLEDGE = os.path.join(paths.ROOT, "knowledge")
PROGRAMMING = os.path.join(KNOWLEDGE, "programming.md")
KITS = os.path.join(KNOWLEDGE, "kits.md")

# kits.md's sections, by the equipment or preset they describe
KIT_SECTIONS = {"dumbbells": "Dumbbells", "kettlebell": "Kettlebell", "bike": "Stationary bike",
                "air-bike": "Stationary bike", "stick-and-ball": "Stick and dryland ball",
                "rower": "Rowing machine", "treadmill": "Treadmill", "band": "Resistance bands",
                "bench": "Bench", "mat": "Mat and mobility", "foam-roller": "Mat and mobility",
                "strap": "Mat and mobility", "mini-band": "Resistance bands",
                "pull-up-bar": "Pull-up bar and dip station", "dip-station": "Pull-up bar and dip station",
                "suspension-trainer": "Suspension trainer", "medicine-ball": "Medicine ball and slam ball",
                "slam-ball": "Medicine ball and slam ball", "box": "Box", "sliders": "Sliders",
                "stability-ball": "Stability ball", "ab-wheel": "Ab wheel", "battle-ropes": "Battle ropes",
                "landmine": "Landmine and trap bar", "trap-bar": "Landmine and trap bar", "jump-rope": "Jump rope",
                "outdoors": "Outdoors", "stairs": "Stairs", "ankle-weights": "Ankle weights and weight vest",
                "weight-vest": "Ankle weights and weight vest", "balance-pad": "Balance pad",
                "push-up-handles": "Push-up handles", "smith-machine": "Smith machine"}
PRESET_SECTIONS = {"hotel-room": "Hotel room (no gym)", "hotel-gym": "Hotel gym (assume basic)",
                   "full-gym": "Full gym", "bodyweight": "No equipment"}
BODY_ONLY = {"chair", "towel", "mat", "foam-roller", "strap", "sliders", "balance-pad", "push-up-handles", "stairs",
             "outdoors"}   # a kit of these alone is "no equipment"
PROFILE_SECTIONS = ("Default session",)   # the profile prose the brief quotes
DOSE_WORDS = {"sets": "sets", "reps": "reps", "bodyweight_reps": "reps with no load",
              "rest_seconds": "rest (s)", "hard_sets_per_session": "hard sets a session",
              "work_seconds": "work (s)", "rounds": "rounds", "efforts_per_session": "hard efforts a session",
              "hold_seconds": "hold (s)", "drill_seconds": "drill (s)", "timed_seconds": "a timed set (s)",
              "transition_seconds": "switch between movements (s)"}
GOAL_DOSES = {"strength": ("strength", "conditioning"), "general": ("strength", "conditioning"),
              "targeted": ("strength", "conditioning"), "conditioning": ("conditioning", "strength"),
              "mobility": ("mobility",), "skill": ("skill", "strength"),
              "balance": ("strength", "mobility")}


# said once above the menu, for every movement marked LIGHT ONLY (one that loads a limited area)
LIGHT_ONLY = ("LIGHT ONLY today marks a movement that loads a limited area: twelve to fifteen reps with three or "
              "more in reserve, and never \"heavy\" (the build refuses it).")


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _sections(text: str) -> Dict[str, str]:
    """{heading: body} for each `## heading` of a Markdown file, bodies stripped."""
    out: Dict[str, List[str]] = {}
    current = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            out[current] = []
        elif current is not None:
            out[current].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _range(v) -> str:
    return f"{v[0]:g}" if v[0] == v[1] else f"{v[0]:g} to {v[1]:g}"


def _needs(m: catalog.Movement) -> str:
    return ", ".join(" or ".join(n.split("|")) for n in m.needs) or "bodyweight"


def rep_seconds(m: catalog.Movement, pace: float = 1.0) -> float:
    """A rep's seconds as the writer plans them: the catalog's controlled count times sessions.toml's
    rep_pace, to the nearest quarter second (never under one)."""
    return max(round(m.seconds_per_rep * pace * 4) / 4, 1.0)


def _timing(m: catalog.Movement, pace: float = 1.0, first: Optional[int] = None) -> str:
    each = (f"{rep_seconds(m, pace):g} s a rep" if m.measure == "reps" else f"timed, {m.hold_seconds} s a hold")
    if first is not None:
        return f"{each}, {first} s before its first set's go"
    return f"{each}, {m.transition_seconds} s to set up"


def _kind(m: catalog.Movement) -> str:
    return f"{m.intensity}, {m.effort} effort" if m.effort else m.intensity


def _limited(m: catalog.Movement, limits: List[catalog.Limit], side: str = "") -> str:
    """Its load on today's limited areas, as "neck 1, knee 1 (resting side 1)", or "". Offered on the healthy
    `side` only, the working side carries no limit of a one-sided limit's area: only its resting side counts."""
    parts = []
    for a in dict.fromkeys(lim.area for lim in limits):
        rests_only = side and all(lim.side == screen.OTHER_SIDE.get(side) for lim in limits if lim.area == a)
        load, rest = (0 if rests_only else m.loads.get(a, 0)), (m.support.get(a, 0) if m.sided else 0)
        if load or rest:
            parts.append(f"{a} {load}" + (f" (resting side {rest})" if rest else ""))
    return ", ".join(parts)


RECENT = 4   # sessions the menu's freshness looks back over (programming.md, Variety)


def recent_uses(cat: catalog.Catalog, log, n: int = RECENT) -> Dict[str, int]:
    """How many of the last `n` logged sessions used each movement, by id."""
    counts: Dict[str, int] = {}
    for e in log[-n:] if log else []:
        for i in screen.ids(cat, e.movements):
            counts[i] = counts.get(i, 0) + 1
    return counts


def _day_order(today: Optional[datetime.date], mid: str) -> str:
    """A stable order that changes each day, so the same movement doesn't head its group every session."""
    return hashlib.sha256(f"{today.isoformat() if today else ''}:{mid}".encode("utf-8")).hexdigest()


def _use_tag(mid: str, last_ids, uses: Dict[str, int]) -> str:
    k = uses.get(mid, 0)
    if mid in last_ids:
        return "in the last session" + (f", and {k} of the last {RECENT}" if k > 1 else "")
    return f"in {k} of the last {RECENT} sessions" if k else ""


def menu_lines(cat: catalog.Catalog, scr, sides: Dict[str, str], likes, last_ids, compact=False,
               pace: float = 1.0, uses: Optional[Dict[str, int]] = None,
               today: Optional[datetime.date] = None) -> List[str]:
    """The safe menu: every allowed movement under its primary pattern, then the healthy-side-only
    ones, each with its facts and the catalog's coaching notes. `compact` keeps the facts and the easier and
    harder versions (what designing needs) and leaves the coaching notes to `./harmonicfitness movements --about`,
    except for a movement that loads one of today's limited areas or works one side only: its notes stay.
    Within each group, the movements the recent sessions (`uses`) didn't touch come first, in an order that
    changes each day: a writer leans on what's listed first, and a fixed order made every session alike."""
    uses = uses or {}

    def entry(m, side=None):
        where = f"{side} side only" if side else ("one side at a time" if m.sided else "")
        first = None
        if skeleton.blocks_on():   # what the skeleton lays out before this movement's first go, at least
            first = skeleton.setup_seconds(m, scr.level, 1, skeleton.limited(m, {x.area for x in scr.limits}, side))
        facts = [m.position + (f", {where}" if where else ""), _needs(m), _timing(m, pace, first),
                 f"{_kind(m)}, {m.level}", ", ".join(m.muscles)]
        if m.flags:
            facts.append("flags: " + ", ".join(m.flags))
        load = _limited(m, scr.limits, side or "")
        if load:
            facts.append(f"load on today's limits: {load}")
            facts.append("LIGHT ONLY today")
        tags = [t for t in ("liked" if m.id in likes else "", _use_tag(m.id, last_ids, uses)) if t]
        head = f"- **{m.name}** (`{m.id}`{', ' + ', '.join(tags) if tags else ''}): " + "; ".join(facts) + "."
        notes = ["  " + line.strip() for line in catalog.about(cat, m, allowed=on_menu)[1:]]
        if compact:   # the coaching notes come with `movements --about` for the movements chosen
            notes = [n for n in notes if n.strip().startswith(("Easier:", "Harder:"))]
        return [head] + notes

    out = []
    on_menu = {m.id for m in scr.sel.allowed + scr.sel.healthy_side_only}
    for p in cat.patterns:
        group = sorted((m for m in scr.sel.allowed if m.patterns and m.patterns[0] == p),
                       key=lambda m: (uses.get(m.id, 0) + (m.id in last_ids), _day_order(today, m.id)))
        if group:
            out += ["", f"### {p}"]
            for m in group:
                out += entry(m)
    if scr.sel.healthy_side_only:
        out += ["", "### Healthy side only",
                "Only the named side works; say in the audio why the other side rests, and that training "
                "the healthy side still helps the injured one a little (programming.md, One-sided training)."]
        for m in scr.sel.healthy_side_only:
            out += entry(m, sides.get(m.id, "healthy"))
    return out


def _week_lines(cat: catalog.Catalog, log, today: datetime.date, feedback: List[str]) -> List[str]:
    if not log:
        return ["- No sessions logged yet: this is the first one, so welcome them to it."]
    last = log[-1]
    since = coverage.days_ago(last.date, today)
    seven = sum(1 for e in log if (d := coverage.days_ago(e.date, today)) is not None and 0 <= d < 7)
    hit, _ = coverage.coverage(last.movements, cat)
    trained = [p for p in cat.patterns if hit.get(p)]
    out = [f"- Last session: {last.date}" + (f", {since} day{'s' if since != 1 else ''} ago" if since is not None else "")
           + f", {last.minutes} min, {last.kit}, format {last.format or 'not logged'}: "
           + ", ".join(last.movements) + (f" (patterns: {', '.join(trained)})" if trained else "") + ".",
           f"- Sessions in the last seven days: {seven}."]
    if since == 0:
        out.append("- **A second session today.** Say so in the welcome (\"second one today\"), and program around "
                   "the first: favour what it didn't train, and keep what it trained (" + (", ".join(trained) or "see above")
                   + ") light and short. A whole-body request still covers every pattern, the trained ones lightly. "
                   "Never call a same-day repeat progress, and tell nothing the first session told (the content plan "
                   "lists it).")
    week = coverage.week(log, today, cat=cat)
    none = [p for p in cat.patterns if not week.get(p) and p != "skill"]
    once = [p for p in cat.patterns if week.get(p) == 1]
    if none:
        out.append("- Not trained in the last seven days: " + ", ".join(none) + ".")
    if once:
        out.append("- Trained once in the last seven days: " + ", ".join(once) + ".")
    uses = recent_uses(cat, log)
    often = sorted(((k, i) for i, k in uses.items() if k > 1 and i in cat.movements),
                   key=lambda ki: (-ki[0], cat.movements[ki[1]].name))
    if often:
        n = min(len(log), RECENT)
        out.append(f"- Variety: the last {n} sessions used {len(uses)} different movements, and kept coming back to "
                   + ", ".join(f"{cat.movements[i].name} ({k} of {n})" for k, i in often[:10])
                   + ". Keep one or two main movements from the last two sessions, to progress them, but rest any the "
                   "last four used twice or more; the rest of "
                   "today, warm-up and cool-down included, comes from movements the menu shows untagged (listed first "
                   "in each group), unless the listener asked for one again or the menu has no other suitable choice. "
                   "A harder version of one done before counts as new. Say what's new today.")
    loads = coverage.last_loads(log, cat=cat)
    if loads:
        out.append("- Last loads (keep one or two of these as main movements, each a step up from here unless they're low today, so "
                   "they can feel it build; a new one starts from the nearest "
                   "movement here, a step lighter, and is never chosen just because it has a load): " + "; ".join(
            f"{mv}: {load} ({date})" for mv, (date, load) in sorted(loads.items(), key=lambda kv: kv[1][0], reverse=True)) + ".")
    if feedback:
        out.append(f"- Latest feedback (honour it, and say so): {feedback[-1]}")
    return out


def _profile_lines(profile) -> List[str]:
    out = []
    for heading in PROFILE_SECTIONS:
        for _, line in frontmatter.section(profile.body, heading):
            item = line.strip()
            key, _, value = item[2:].partition(":") if item.startswith("- ") else ("", "", "")
            if key and value.strip() and not frontmatter.placeholder(value.strip()):
                out.append(f"- {key.strip()}: {value.strip()}")
    return out


def _limit_lines(cat: catalog.Catalog, scr, h, request: dict, today: datetime.date) -> List[str]:
    pb = playbook.shipped()
    asked = list(request.get("limits") or [])
    own = [lim for lim in scr.limits if lim not in asked]
    # a check-in limit the same as a health.md row (area, level, side) is that row, already listed with its note:
    # printed twice, the writers read it as two limits and said its reminder twice (2026-11-22)
    held = {(lim.area, lim.level, lim.side) for lim in own}
    asked = [lim for lim in asked if (lim.area, lim.level, lim.side) not in held]
    out = []
    for lim in own + asked:
        side = f", {lim.side} side" if lim.side in ("left", "right") else ""
        when = " (today only, from the check-in)" if lim in asked and lim not in own else ""
        note = f" Note: {lim.note}" if lim.note and lim.note != catalog.meaning(lim.area, lim.level, lim.side) else ""
        out.append(f"- **{lim.area} {lim.level}{side}**{when}: {catalog.meaning(lim.area, lim.level, lim.side)}.{note}")
        out += playbook.session_lines(pb, lim.area, lim.level, lim.side)
    for what in health.unlisted_injuries(h):
        out.append(f"- **Unlisted: {what.rstrip('.')}**: outside the catalog's areas, so no limit row and no researched "
                   f"guidance. {pb.unlisted_session}")
    if not out:
        out.append("- No limits today.")
    limited = {lim.area for lim in scr.limits}
    for lim, day in health.cleared_rows(h, cat.areas, cat.flags):
        carried = None if lim.area in limited else playbook.after_clearing(pb, lim.area, day, today)
        if carried:
            plan, until, say = carried
            side = f"{lim.side} " if lim.side in ("left", "right") else ""
            out.append(f"- **{side}{lim.area}, cleared {day.isoformat()}**: no limit now, so it adds nothing to the "
                       f"opening's rules and the work is at normal effort. Until {until.isoformat()}: {plan}")
            if say:
                out.append(f"  - Say once, at the first set that works it: \"{say}\"")
    rules = [r for r in health.clinician_lines(h, cat.areas, cat.flags)[len(health.limits(h, cat.areas, cat.flags)):]
             if not r.lower().startswith(health.AVOID)]   # an Avoid: line is the menu's, not words to quote
    if rules:
        out += ["", "Clinician rules (say them in the clinician's words, attributed to the clinician; follow "
                "them literally, and where one is stricter than the general stop rule, such as no pushing "
                "through pain, it wins for that area every time it comes up; the menu applies only Avoid: lines, so leave "
                "out yourself what a rule forbids, such as a movement flagged overhead under no overhead work):"] \
            + [f"- {r}" for r in rules]
    if any(catalog.AREA_POSITIONS.get((lim.area, lim.level)) for lim in scr.limits):
        out += ["", "Nothing standing today includes fetching the kit: have everything the session uses set out "
                "within reach before the work starts, and script no walk to a rack or across the room."]
    avoided = sorted(a for a in scr.avoid)
    if avoided:
        out += ["", "Also left out of the menu today (by Avoid: lines, the request or the limits; not words to "
                "quote): " + ", ".join(avoided) + "."]
    cues = screen.cue_lines(cat, scr.limits)
    if cues:
        out += ["", "Limit cues (what to draw on for the one short reminder, in the coach's words, at the first set "
                "where a movement or a transition touches the limit; not lines to recite):"] + [line.replace("    ", "  - ", 1) if line.startswith("    ") else "- " + line.strip()
                                          for line in cues]
    out += [""] + playbook.flag_lines(pb, [lim.area for lim in scr.limits])
    return out


def _method_shape(m) -> str:
    """What the method's rules say beyond its about: how its work is counted, and where it rests (knowledge/
    programming.md, Rest and pairing): a loop or a pair only switches between its movements, and rests after it."""
    parts = [f"work: {m.work}"]
    if m.work in ("timed", "rounds"):
        loop = f"a loop of {m.loop_stations[0]} to {m.loop_stations[1]} stations, never one pair repeated; " \
            if m.loop_stations else ""
        if m.loop_rounds:
            loop += f"at most {m.loop_rounds} rounds of a loop, and more work is another loop of different movements; "
        parts.append(f"{loop}between stations only the switch (the dose's switch between movements), which carries "
                     "the next station's setup (the first round's lesson may run longer)")
    if m.work == "pairs":
        parts.append("the dose's switch between the two halves of a pair, its rest after the pair")
    if m.rest_seconds:
        parts.append(f"rest {m.rest_seconds[0]} to {m.rest_seconds[1]} s between rounds")
    return "; ".join(parts)


def _timed_set_seconds(sess: sessions.Sessions, level: str, m) -> int:
    """About how long a 45-second timed set takes with what follows it: the dose's switch, and its share of the
    round's rest across a loop (the middle of each range; a method with no loop rests as a straight set does)."""
    mid = lambda r: (r[0] + r[1]) / 2  # noqa: E731
    dose = sessions.dose(sess, "strength", level)
    switch = mid(dose.get("transition_seconds") or [15, 15])
    if m.rest_seconds and m.loop_stations:
        return round(45 + switch + mid(m.rest_seconds) / mid(m.loop_stations))
    return round(45 + mid(dose.get("rest_seconds") or [60, 60]))


def _sets_words(most_sets: int) -> str:
    """What the planner is told of sets per movement, from the listener's max_sets."""
    if most_sets == 1:
        return "one set of each movement (the listener's choice: no movement repeated), so more movements."
    if most_sets == 2:
        return ("two sets of each main movement (the listener's choice: never a third), and more movements for the "
                "time that leaves.")
    return ("three sets of each main movement when the time holds them, never two, and no more movements than leaves "
            "room for that.")


def _loops_line(ranked, n_timed: int, most_sets: int = context.MOST_SETS) -> str:
    """How today's timed sets split into loops, for a format with a cap on a loop's rounds (sessions.toml loop_rounds,
    and the listener's max_sets under it): variety comes from more loops of different movements, never more rounds."""
    capped = next((x for x in ranked if x.loop_rounds and x.loop_stations), None)
    if capped is None:
        return ""
    cap, most = min(capped.loop_rounds, most_sets), capped.loop_stations[1]
    if cap == 1:
        moves = n_timed
        loops = -(-moves // most)
        return (f" Each movement once: the listener wants no movement repeated, so {n_timed} timed sets are about "
                f"{moves} different movements, in {loops} loop{'s' if loops > 1 else ''} of one round each. If the "
                "menu holds too few movements for that, one may come back, but only ever from the menu.")
    moves = max(round(n_timed / cap), 1)
    loops = -(-moves // most)
    split = "one loop" if loops == 1 else f"{loops} loops of different movements, each whole-body on its own"
    return (f" In a loop, {cap} rounds at most: {n_timed} timed sets are about {moves} different movements, so {split}, "
            f"and no loop runs a round past {cap}. If the menu holds too few movements for that, a loop may come back, "
            f"but only ever with movements from the menu.")


def _lean() -> Optional[str]:
    """"harder" or "easier" when the listener's recent feedback leans that way (interests.py), else None."""
    import interests
    try:
        return interests.lean(interests.learned(context.profile()))
    except (OSError, ValueError, errors.HarmonicFitnessError):
        return None


PAIRED = 78   # seconds a paired or looped 45-second set takes with its rests, at the levels that have a moving time


def _programming_lines(sess: sessions.Sessions, request: dict, scr, log, most_sets: int = context.MOST_SETS) -> List[str]:
    goal, minutes = request["goal"], request["minutes"]
    total = minutes * 60
    share = sessions.moving(sess, goal, scr.level) if skeleton.blocks_on() else None
    heavy = share and sessions.MOVING[goal] == "heavy"
    out = ["Guidance, not a plan: choose a shape inside it that suits this listener today. Where a dose "
           "range and a rule below disagree, the range is the level's and the rule says where in it to land.", "",
           f"Doses at the {scr.level} level (knowledge/sessions.toml):"]
    for intensity in GOAL_DOSES.get(goal, ("strength",)):
        table = sessions.dose(sess, intensity, scr.level)
        parts = [f"{DOSE_WORDS.get(k, k)} {_range(v)}" + (" for a lift done alone, 45 to 60 after a pair" if heavy and k == "rest"
                                                          else "") for k, v in table.items()]
        out.append(f"- {intensity.capitalize()}: " + "; ".join(parts) + ".")
    if goal in ("conditioning", "general", "strength", "targeted"):
        ao = sess.all_out
        out.append(f"- All-out sprints (an effort run flat out, {ao.get('most_seconds')} s or less) rest at least "
                   f"{ao.get('rest_ratio')} times their work, and stay few. The conditioning doses and a Tabata "
                   "block's twenty seconds are hard, not flat out: they keep their own rests.")
    if goal == "conditioning":
        out.append("- On a conditioning day the work intervals run at the effort above, even when the profile says "
                   "it likes moderate sessions: that preference sets the warm-up, the steady work and the easy spells. "
                   "Only a low-readiness check-in, or a limit, keeps the intervals easier.")
    if goal in ("general", "strength") and not request.get("target"):
        on_menu = scr.sel.allowed + scr.sel.healthy_side_only
        gone = [name for name, pats in repeats.WHOLE_BODY if not any(p in m.patterns for m in on_menu for p in pats)]
        out.append("- A whole-body session (general, or strength with no target) covers a push, a pull, a squat or "
                   "lunge, and a hinge, plus core when there's room; the patterns the week hasn't trained come first."
                   + (f" Today's limits and kit leave no {' and no '.join(gone)} on the menu: the session goes "
                      "without, and the plan's line on what's left out says why." if gone else ""))
    way = _lean()
    if way:
        out.append(f"- Recent feedback says sessions have felt too {'easy' if way == 'harder' else 'hard'} (learned, "
                   "fading unless they say it again): land "
                   + ("at the top of these ranges and offer the harder option first." if way == "harder" else
                      "in the lower half of these ranges and offer the easier option first.")
                   + " A check-in today wins over it.")
    last_format = log[-1].format if log else None
    ranked = sessions.ranked(sess, goal, minutes, scr.level, scr.equipment, last_format)
    if ranked:
        m = ranked[0]
        shares = [f"warm-up about {screen.clamp(m.warmup, total)} s", f"cool-down about {screen.clamp(m.cooldown, total)} s"]
        if m.finisher and minutes >= m.finisher.get("from_minutes", 0):
            shares.append(f"a finisher of about {screen.clamp(m.finisher, total)} s, if you want one")
        out += ["", f"Time ({total} s in all, house defaults): " + ", ".join(shares) + "; the work gets the rest."]
        if goal in ("general", "strength"):
            work = total - screen.clamp(m.warmup, total) - screen.clamp(m.cooldown, total)
            sets = max(round(work / 120), 1)
            timed = _timed_set_seconds(sess, scr.level, m)
            n_timed = max(round(work / timed), 1)
            if share:
                n_timed = sets = max(round(work / PAIRED), 1)
            each = (f"a set of forty-five seconds, with the switch and its half of the rest after the pair, is about {PAIRED} s; ten "
                    "quick reps are half that work, so slow the lowering, add reps or time the set" if share else
                    "a counted set with its rest is about two minutes; a timed set of forty-five seconds with its switch and its "
                    f"share of the round's rest about {timed} s, so about {n_timed} of those")
            out.append(f"- This session's work: about {sets} hard sets in its {work} s ({each}): " + _sets_words(most_sets)
                       + _loops_line(ranked, n_timed, most_sets)
                       + " Make most of them timed, "
                       "each carrying a piece, and keep counted sets for the heaviest lifts: a counted set carries cues "
                       "only, and about half the session's words are the stories. Rests and timed sets are the dose's, never longer to "
                       "fit a story, and the welcome stays under a minute: a story fits its moment, not the moment the "
                       "story.")
        out += ["", f"Formats that suit a {minutes} minute {goal} session at this level with this kit "
                "(any of them, or a mix, as long as the doses fit):"]
        out += [f"- {x.name}: {x.about} ({_method_shape(x)})" for x in ranked]
    else:
        out += ["", f"No format in knowledge/sessions.toml lists a {minutes} minute {goal} session at this level; "
                "shape one from the doses above, or suggest a different length."]
    if last_format:
        out.append(f"- The last session was {last_format}; a different format today keeps it fresh "
                   "(log today's as `format: <name>`).")
    if request.get("target"):
        out += ["", f"Focus today: {', '.join(request['target'])}. Give it at least half the work, and keep the "
                "rest of the body ticking over."]
    out += ["", "Timing: one set takes its reps times the seconds a rep (the menu's, already at the pace listeners "
            "really move: ten reps at two and a quarter seconds is under half a minute; both sides for one-sided work, plus "
            "about five seconds to switch), plus its setup the first time. "
            + ("" if share else "A set with its rest takes about two minutes, about a minute and a quarter when paired (the "
               "switch between the halves, the rest after the pair). ")
            + "Plan from the lint's spoken column, not from the word guess."]
    if skeleton.blocks_on():
        later = sess.setup_seconds[scr.level]
        out += ["", "Blocks: code lays each rest, set and side as its own block of fixed length and never moves a "
                "set's work, so count the setups in the plan. Each movement's first set has at least the seconds the "
                f"menu gives before its go, its second {later['second']} s, a third or later {later['third']} s; a "
                "longer rest you plan is kept. Where a part's rests are the method's dose (a Tabata, a sprint's "
                "ratio), give the part `\"fixed\": true`: they are kept as planned, and code "
                "teaches every movement in one go before the loop when they are under 15 s. An ordinary circuit isn't "
                "fixed: its first round's rests stretch to teach each movement just before its go. Write each item's `rest` in "
                f"such a part, {skeleton.CHANGE} s or more: none is filled in for you.",
                "The main work comes first in the time: a warm-up movement costs its setup as well as its work, so two or "
                "three fill the warm-up's seconds above, and one stretch and the breathing fill the cool-down's. Keep both "
                "to those seconds, setups counted, and give everything else to the main sets."]
    if share:
        least, most = (round(total * x / 10) * 10 for x in share)
        out += ["", f"Moving time: at this level they came to work, so they're moving for {least} to {most} s "
                f"of the {total}, the warm-up and cool-down counted (add up every set's seconds, both sides, before you send the plan; "
                "a counted set is its reps times the seconds a rep). "
                + ("Pair lifts for opposing muscles (a press with a row or a pull-up), 10 to 15 s between the two and 45 to 60 s after "
                   "the pair: each muscle still rests for over 90 s. "
                   if heavy else
                   "Rests between efforts are no longer than the effort, most of them half of it, and a round's rest 45 s at most. ")
                + "Fill the time with more pairs or loops of different movements, never a set with nothing to do or a longer rest. Tired or "
                "sore today: leave this aside, and Readiness decides."]
    out += ["", "What a good session looks like (the rules in knowledge/programming.md that bear on today):"]
    wanted = RULES_FOR.get(goal, RULES_FOR["strength"]) | ({"One-sided training"} if scr.sel.healthy_side_only else set())
    for heading, body in _sections(_read(PROGRAMMING)).items():
        if heading not in wanted:
            continue
        for para in body.split("\n\n"):
            para = " ".join(para.split())
            if para.startswith("Rule:"):
                out.append(f"- {heading}: {para[len('Rule:'):].strip()}")
            elif para.startswith(("What a session holds", "The order of steps")):
                out.append(f"- {para}")
    return out


# The programming rules a session of each goal needs: the rest are true but don't bear on today, and every rule
# the writer reads that doesn't apply is one more it has to weigh.
_COMMON = {"Effort", "Readiness and adjusting on the day", "Effort they ask for", "Warm-up, finisher and cool-down"}
RULES_FOR = {
    "strength": _COMMON | {"Load range", "Rest and pairing", "Exercise order", "Tempo", "Progression", "Variety"},
    "general": _COMMON | {"Load range", "Rest and pairing", "Exercise order", "Tempo", "Progression", "Variety",
                          "Rest between intervals", "Effort by ear"},
    "conditioning": _COMMON | {"Rest between intervals", "Effort by ear"},
    "mobility": _COMMON | {"Stretching dose"},
    "balance": _COMMON | {"Balance training", "Progression", "Variety", "One-sided training"},
}


def _equipment_lines(request: dict, equipment, used=None) -> List[str]:
    """kits.md's notes for the preset and each piece of the kit; with `used` (the equipment today's menu can put
    to work), only for those: a full gym's notes on a jump rope a knee limit rules out are words to skip."""
    kits = _sections(_read(KITS))
    wanted = []
    if request.get("preset"):
        wanted.append(PRESET_SECTIONS.get(request["preset"]))
    if not set(equipment) - BODY_ONLY:
        wanted.append("No equipment")
    wanted += [KIT_SECTIONS[e] for e in sorted(equipment) if e in KIT_SECTIONS and (used is None or e in used or e in BODY_ONLY)]
    out = []
    for heading in dict.fromkeys(w for w in wanted if w):
        if heading in kits:
            out += [f"**{heading}.** {' '.join(kits[heading].split())}", ""]
    return out[:-1] if out else ["- Nothing to add for this kit."]


def _kit_words(request: dict, equipment) -> str:
    if request.get("kit"):
        return f"the {request['kit']} kit"
    if request.get("preset"):
        return f"the {request['preset']} preset"
    return "equipment: " + (", ".join(sorted(equipment)) or "none")


def _coach(name):
    import coachpick
    try:
        return coachpick.coach(name)
    except errors.PROBLEMS:
        return None


def talk_rate(voice_name: str):
    """(words a minute, measured?) for a coach speaking the smoke test's coaching on the route a build
    would take here, or None for an unknown coach (or one with no route here). Each clip's trimmed edges and the
    breaks between paragraphs count, as the lint lays them, so the rate matches its guide column; holds, pauses
    and chimes take their own seconds."""
    import coachpick
    import personas
    try:
        voice = coachpick.resolve(voice_name, pending=True)
    except errors.PROBLEMS:   # no route works here (yet): the coach's local pace is still the best guess
        coach = _coach(voice_name)
        try:
            if coach is None:
                voice = None
            elif coach.is_web:   # no key yet: its pace is an estimate from its sample
                voice = personas.voice_for(coach, coach.service, pending=True)
            else:
                voice = personas.voice_for(coach, "local")
        except errors.PROBLEMS:
            voice = None
    if voice is None:
        return None
    import tts_build
    rate, exact = voices.pace(voice)
    return tts_build.sample_wpm(voice, rate), exact


def _coach_lines(name) -> List[str]:
    """Who's coaching and how they talk: the coach's [character] table, then its persona.md prose, as the
    profile's Narrator was."""
    coach = _coach(name)
    if coach is None:
        return []
    out = [f"- Coach: {coach.name}" + (f" ({coach.description})" if coach.description else "")]
    for key, value in coach.character.items():
        text = "; ".join(str(v).strip() for v in value if str(v).strip()) if isinstance(value, list) \
            else str(value).strip()
        if text and not frontmatter.placeholder(text):
            label = key.replace("_", " ").strip()
            out.append(f"- {label[:1].upper() + label[1:]}: {text}")
            if key == "encouragement":   # most coaches' examples praise what was seen; the coach sees nothing
                out.append("  In this coach's own words, but never as if they watched: praise turns on what the "
                           "listener can feel or the plan guarantees (\"if the last two felt clean, that's the "
                           "standard\", \"three sets in the bank\"). This voice is what makes the session theirs: "
                           "every coaching line should sound like this coach, not any trainer.")
    for line in coach.prose.splitlines():
        item = line.strip()
        key, _, value = item[2:].partition(":") if item.startswith("- ") else ("", "", "")
        if key and value.strip() and not frontmatter.placeholder(value.strip()):
            out.append(f"- {key.strip()}: {value.strip()}")
    return out


def _counts_line(voice_name: Optional[str]) -> List[str]:
    """How this coach counts down: [count] markers either way; recorded clips on the beat, or said in words."""
    import counts
    coach = _coach(voice_name)
    if coach is None:
        return []
    how = ("`[count 5]` (five down to one) or `[count 3 go]` (then the cue; the cues are go, rest, switch, "
           "switch sides, stop and hold), and a cue said alone as `[cue rest]`")
    if not coach.is_web and not paths.SITE_VOICE and coach.has_voice and counts.folder(coach.folder):
        return [f"- Counts: write a countdown as {how}. {coach.name} says a short count into a cue "
                "(`[count 3 go]`) in its own voice and plays a longer one recorded, a second apart; a countdown in "
                "words is refused (knowledge/tts-rules.md, Markers)."]
    return [f"- Counts: write a countdown as {how}. {coach.name} has no recorded counts, so the voice says it "
            "in words (\"Three, two, one, go.\"), quickly: one per segment."]


def _voice_line(voice_name: Optional[str]) -> List[str]:
    """How this coach's voice takes the text: a local one in short pieces (a sentence or a few), a web one a paragraph."""
    coach = _coach(voice_name)
    if coach is None:
        return []
    if coach.is_web or paths.SITE_VOICE:
        return [f"- Voice: {coach.name} is a web voice that reads a whole paragraph at once, so short cues sound "
                "fine."]
    return [f"- Voice: {coach.name} is a local voice that speaks in short pieces, each started fresh, so a run of "
            "two-word sentences sounds like a machine and can lose its last words. Write fuller sentences, joining short cues with commas and \"and\" "
            "(\"Lower slow, and push.\"), keeping each cue word clear (knowledge/tts-rules.md, Local and web voices)."]


def _budget_line(voice_name: Optional[str], minutes: Optional[int] = None) -> List[str]:
    coach = _coach(voice_name)
    found = talk_rate(coach.name) if coach else None
    if not found:
        return []
    wpm, exact = found
    voice_name = coach.name
    # A draft written by feel came in nine to twelve percent short every time (0.49.x), and one written to a total
    # word count still missed by fifteen percent either way: the budgets come from the skeleton, segment by segment.
    return [f"- Talk to time: {voice_name} speaks about {wpm:.0f} words a minute"
            f"{'' if exact else ' (estimated; not measured on this computer yet)'}, so twenty seconds of talk "
            f"is about {wpm / 3:.0f} words. Holds, pauses and chimes take their own seconds. Write the skeleton "
            "first (the `movements:` line and the `@@` lines with their counts, holds and `[reps N]` after each counted "
            "set's go, and an empty `[story] [/story]` after the go of each steady timed set that will carry a piece, "
            "no words yet): its build gives each segment's word budget, the reps' quiet left out, and every segment "
            "is written to its budget."]


def build(request: dict, cat: catalog.Catalog, sess: sessions.Sessions, profile, health, log,
          today: datetime.date, feedback: Optional[List[str]] = None, voice: Optional[str] = None,
          compact: bool = True, now: Optional[datetime.datetime] = None):
    """(the brief as Markdown lines, the menu record). ValueError names an unknown value; screen.Unfit
    says a [[limits]] row can't be read. `compact` (the default) prints the menu without each movement's
    coaching notes, which the writer reads with `movements --about` for the movements chosen (menu_lines)."""
    scr = screen.screen(request, cat, sess.goals, profile, health)
    sides = {m.id: screen.healthy_side(m, scr.limits) for m in scr.sel.healthy_side_only}
    last_ids = screen.ids(cat, log[-1].movements) if log else set()
    goal, minutes = request["goal"], request["minutes"]
    name = context.listener_name(profile)
    count = len(scr.sel.allowed) + len(scr.sel.healthy_side_only)
    reasons: Dict[str, int] = {}
    for why in scr.sel.left_out.values():
        for r in why:
            reasons[r] = reasons.get(r, 0) + 1
    left = ", ".join(f"{r} {n}" for r, n in sorted(reasons.items(), key=lambda kv: -kv[1]))

    out = [f"# Today's brief: {goal}, {minutes} minutes, {_kit_words(request, scr.equipment)}",
           f"{today.isoformat()}, {today.strftime('%A')}. Ingredients, not a plan: design the session from "
           "these (method, movements, order, doses, timing), post the plan, then write it.", ""]
    if now is not None:
        out += [f"Written at {now.strftime('%H:%M')}. The MP3 may be played later tonight or another day: say an event's "
                "day and time (\"tonight at seven thirty\"), never \"in half an hour\" or \"right now\", and an event that "
                "starts before the workout is likely played (a game already under way) is \"tonight's game\", not a "
                "preview (knowledge/script.md, Time-proof it).", ""]
    out += [f"Warning: {w}" for w in scr.warnings]
    out += ["## The listener", f"- Name: {name} (greet them by it; two to four times a session)." if name
            else "- No name in the profile: no name in the audio.",
            f"- Level: {scr.level}, in their words \"{catalog.LEVEL_SAID.get(scr.level, '')}\" How much to explain: "
            f"{catalog.LEVEL_EXPLAINING.get(scr.level, catalog.LEVEL_EXPLAINING['novice'])}; the safety lines, the limit "
            "cues and the self-check under a limit are said in full whatever the level."]
    liked = [cat.movements[i].name for i in sorted(scr.likes) if i in cat.movements]
    if liked:
        on = {m.id for m in scr.sel.allowed + scr.sel.healthy_side_only}
        out.append("- Likes (use them when they fit): " + ", ".join(
            n + ("" if i in on else " (not on today's menu)") for i, n in zip(sorted(scr.likes), liked)) + ".")
    disliked = [cat.movements[i].name for i in sorted(scr.dislikes) if i in cat.movements]
    if disliked:
        out.append("- Dislikes (left off the menu): " + ", ".join(disliked) + ".")
    out += _coach_lines(voice) + _profile_lines(profile)
    out += ["", "## Today in the week"] + _week_lines(cat, log, today, feedback or [])
    out += ["", "## Today's limits"] + _limit_lines(cat, scr, health, request, today)
    out += ["", "## Safe menu",
            f"Every movement in the script comes from this list, warm-up and cool-down included: {count} today "
            f"({len(scr.sel.left_out)} left out: {left or 'none'}). Nothing from memory. `./harmonicfitness build` "
            "checks the draft's `movements:` line and its text against it."]
    if any(_limited(m, scr.limits) for m in scr.sel.allowed) \
            or any(_limited(m, scr.limits, sides.get(m.id, "")) for m in scr.sel.healthy_side_only):
        out.append(LIGHT_ONLY)
    if compact:
        out.append("Coaching notes: after designing, run `./harmonicfitness movements --about <the ids you chose, comma "
                   "separated>` and coach from them.")
    if scr.sel.allowed or scr.sel.healthy_side_only:
        out += menu_lines(cat, scr, sides, scr.likes, last_ids, compact=compact, pace=sess.rep_pace,
                          uses=recent_uses(cat, log), today=today)
    weights = context.kit_weights(profile).get(request.get("kit") or "")
    loads = screen.loads_line(weights, scr.equipment) if weights else ""
    opens = screen.would_open(cat, scr.sel, scr.equipment, scr.level, scr.limits, scr.avoid, scr.dislikes)
    extra = []
    if loads:
        extra.append(f"- {loads}. Prescribe only these weights, by name, in the plan and at each loaded movement's "
                     "first set, never \"moderate\" or \"your dumbbells\" alone"
                     + ("; start each main movement at the heaviest of them that fits its reps with one to three "
                        "left (a lunge, split squat or step-up too, a pair at the sides or a bell at the chest, "
                        "unless a limit keeps that leg light), keeping the light ones for warm-up sets, small "
                        "muscles and a limited area."
                        if scr.level in ("experienced", "advanced") else "."))
    elif scr.equipment & {"dumbbells", "kettlebell", "barbell", "cable", "machines", "trap-bar"}:
        extra.append("- No weights are listed for this kit: name each load by effort (\"a weight you could lift "
                     "about twelve times\", \"one that leaves two in the tank\"), never by pounds from another kit.")
    if opens:
        extra.append("- Would open up more movements: " + ", ".join(f"{e} (+{n})" for e, n in opens)
                     + ". Ask once at the check-in if one is on hand; otherwise plan without it.")
    if extra:
        out += [""] + extra
    most_sets = context.max_sets(profile)
    out += ["", "## Programming guide"] + _programming_lines(sess, request, scr, log, most_sets)
    used = {e for m in list(scr.sel.allowed) + list(scr.sel.healthy_side_only)
            for need in m.needs for e in need.split("|")}
    out += ["", "## Equipment notes"] + _equipment_lines(request, scr.equipment, used)
    out += ["", "## Writing it",
            f"- First line of the draft: `movements: <every movement the script uses, by its name above, comma "
            f"separated>`. Then the `@@ <seconds> | <label>` segments, adding up to exactly {minutes * 60} s. "
            "You choose the segments: one can be a set, a pair, a whole round or the whole warm-up.",
            "- Coach each movement from its notes" + (" (`movements --about`)" if compact else " above")
            + " (setup, cues, what one rep is, where to feel it, the faults and their fixes): fully the first time "
            "it appears, then a short reminder, so the rests and the easy work have room for the listener's world."
            " Safety is the one hard rule (knowledge/script.md); beyond it, get the "
            "workout done and keep them engaged. What a voice can read: knowledge/tts-rules.md."]
    out += _budget_line(voice, request.get("minutes")) + _counts_line(voice) + _voice_line(voice)

    req = {k: v for k, v in (("goal", goal), ("minutes", minutes), ("kit", request.get("kit")),
                             ("preset", request.get("preset")),
                             ("equipment", sorted(request["equipment"]) if "equipment" in request else None),
                             ("add", sorted(request["add"]) if request.get("add") else None),
                             ("level", scr.level), ("target", request.get("target") or None),
                             ("limits", [f"{lim.area}={lim.level}:{lim.side}" for lim in scr.limits] or None),
                             ("avoid", sorted(scr.avoid) or None),
                             ("max_sets", most_sets if most_sets != context.MOST_SETS else None)) if v}
    record = menu.record(req, scr.sel, sides, minutes * 60, today.isoformat(),
                         health_sha256=menu.health_hash(getattr(health, "path", None) or paths.HEALTH),
                         light={m.id for m in scr.sel.allowed + scr.sel.healthy_side_only
                                if _limited(m, scr.limits, sides.get(m.id, ""))},
                         weights={"unit": weights[0], **{e: ws for e, ws in weights[1].items() if e in scr.equipment}}
                         if loads else None, uses=recent_uses(cat, log))
    return out, record


def main(argv=None):
    ap = cli.ArgumentParser(prog="harmonicfitness brief", description=(
        "Today's ingredients for designing and writing a session: the listener, the week, the limits, the "
        "safe menu with coaching notes, the programming guide and the equipment notes."))
    ap.add_argument("--goal", required=True, help="strength, general, targeted, conditioning, mobility or skill")
    ap.add_argument("--minutes", required=True, type=cli.positive_int, help="the session's length in minutes")
    kit = ap.add_mutually_exclusive_group(required=True)
    kit.add_argument("--kit", help="a kit named in the profile's [[kits]]")
    kit.add_argument("--preset", help="a kit preset from the catalog, such as hotel-room")
    kit.add_argument("--equipment", help="comma-separated equipment, as keys or aliases")
    ap.add_argument("--add", default="", help="comma-separated equipment on hand today, added to the kit's "
                                                "(say, a bench the brief said would open up more movements)")
    ap.add_argument("--level", help="novice, experienced or advanced (default: the profile's)")
    ap.add_argument("--target", help="comma-separated patterns or muscles to focus on")
    ap.add_argument("--limit", action="append", default=[], help="area=level[:side], added to health.md's limits")
    ap.add_argument("--avoid", default="", help="comma-separated movements, kinds of them (squats) or flags to rule out")
    ap.add_argument("--save", help="the draft's path (or its stem): write <stem>.brief.md and <stem>.menu.json")
    ap.add_argument("--full", action="store_true",
                    help="print every movement's coaching notes in the menu (by default only those that touch "
                         "today's limits or work one side; movements --about prints the rest)")
    ap.add_argument("--quiet", action="store_true", help="with --save: print only where it was saved, and what other equipment would open up "
                                                          "(./harmonicfitness plan prints the page a session is planned from)")
    ap.add_argument("--log", help="the log to read (default: the context folder's)")
    cli.today_arg(ap)
    ap.add_argument("--coach", dest="voice",
                    help="the coach the script is written for: how they talk, and their words a minute "
                         "(default: the one used last)")
    args = ap.parse_args(argv)
    if args.quiet and not args.save:
        ap.error("--quiet goes with --save")

    # The files first: a damaged catalog, session rules or profile is that file's problem (exit 1 through cli.run),
    # never "the command was wrong". Then every flag is checked (exit 64) before anything is computed.
    held = syncrules.open_health_conflict(paths.HOME)
    if held is not None:
        raise errors.ContextError(syncrules.HEALTH_WAITS.format(aside=held.get("aside") or "me/web/conflicts/"))
    cat = catalog.load()
    sess = sessions.load()
    profile = context.profile()
    save = _save_target(args.save)
    request = request_from(args, cat, sess, profile)
    today = args.today or datetime.date.today()
    lines, record = build(request, cat, sess, profile, health.health(), sessionlog.sessions(args.log), today,
                          context.feedback(args.log), voice=args.voice, compact=not args.full,
                          now=None if args.today else datetime.datetime.now())
    text = "\n".join(lines) + "\n"
    print("\n".join(x for x in lines if x.startswith("- Would open up")) + "\n" if args.quiet else text, end="")
    if save:
        brief, menu_file = draft.brief_path(save), draft.menu_path(save)
        fileio.atomic_write(brief, text)
        menu.write(menu_file, record)
        print(f"\nSaved the brief to {paths.show(os.path.abspath(brief))} and the menu to "
              f"{paths.show(os.path.abspath(menu_file))}; the draft goes to "
              f"{paths.show(os.path.abspath(draft.stem(save) + draft.DRAFT_SUFFIX))}.", file=sys.stderr)
    return cli.OK


def _usage(e):
    return cli.Usage(f"harmonicfitness brief: {e}")


# How a request names a goal (the web page's sentence says "full-body workout", "cardio workout"), as
# sessions.toml names it: a round trip saved each time a writer guesses the page's word.
GOAL_ALIASES = {"full-body": "general", "full_body": "general", "fullbody": "general", "cardio": "conditioning",
                "falls": "balance", "stability": "balance", "steadiness": "balance"}


def request_from(args, cat, sess, profile):
    """The request build() takes, from the command line, every value checked against the catalog, the session
    rules and the profile's kits first: an unknown goal, kit, preset, equipment, level, target, limit or avoid
    word raises cli.Usage (exit 64) naming the choices."""
    args.goal = GOAL_ALIASES.get(args.goal, args.goal)
    if args.goal not in sess.goals:
        raise _usage(f"unknown goal \"{args.goal}\" (choose from: {', '.join(sess.goals)})")
    if args.level is not None and args.level not in catalog.LEVELS:
        raise _usage(f"unknown level \"{args.level}\" (choose from: {', '.join(catalog.LEVELS)})")
    target = screen.words(args.target)
    for t in target:
        if t not in cat.patterns and t not in cat.muscles:
            raise _usage(f"unknown target \"{t}\" (patterns: {', '.join(cat.patterns)}; "
                         f"muscles: {', '.join(cat.muscles)})")
    try:
        request = {"goal": args.goal, "minutes": args.minutes, "level": args.level, "target": target,
                   "limits": [screen.parse_limit(x, cat) for x in args.limit],
                   "avoid": catalog.avoid_set(cat, screen.words(args.avoid))}
        if args.add:
            request["add"] = catalog.equipment_keys(cat, screen.words(args.add))
        if args.kit:
            kits = context.kits(profile)
            if args.kit not in kits:
                raise ValueError(f"unknown kit \"{args.kit}\" (kits in the profile: {', '.join(kits) or 'none'})")
            request["kit"] = args.kit
        elif args.preset:
            catalog.kit_equipment(cat, {"preset": args.preset})   # an unknown preset names the choices
            request["preset"] = args.preset
            # a preset's own avoid list (a hotel room: no jumping) joins the request's
            request["avoid"] = request["avoid"] | catalog.avoid_set(cat, cat.preset_avoid.get(args.preset, []))
        else:
            request["equipment"] = catalog.equipment_keys(cat, screen.words(args.equipment))
    except ValueError as e:   # only the flags' own values are read here
        raise _usage(e) from None
    return request


def _save_target(save):
    """--save's path, which must sit in the workouts folder (a workout's own folder, or checks/): the brief and
    menu are written nowhere else. Anything else is cli.Usage (exit 64)."""
    if not save:
        return None
    where = os.path.normcase(os.path.realpath(os.path.dirname(os.path.abspath(save))))
    root = os.path.normcase(os.path.realpath(paths.WORKOUTS))
    if where == root or where.startswith(root.rstrip(os.sep) + os.sep):
        return save
    raise _usage(f"--save must name a draft in {paths.show(paths.WORKOUTS)} (in its own folder, "
                 f"<stem>/<stem>.draft.txt), not {save}")


if __name__ == "__main__":
    sys.exit(cli.run(main))
