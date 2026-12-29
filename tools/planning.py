"""A session planned the same way on the web app and on a computer: `./harmonicfitness plan <draft>`.

Whoever plans (the web app's small model, or the assistant on a computer) reads one page, made here: the day's menu
sorted by what each movement trains, with a few of each pattern dealt at random (deal), since a planner shown the whole
library picks the same best-known lifts every time. Then code holds the plan to its rules (refused, alike, thin) and
lays it on the clock (skeleton.py). The web's planner (web/webapp/agent/planner.py) calls these same functions.

    ./harmonicfitness plan <draft> --asked "<what they asked for, in their words>"     # the page to plan from
    ./harmonicfitness plan <draft> --check <plan.json>                                 # the plan checked and laid out

The hand is kept beside the draft (<stem>.hand.json), so a plan is checked against the page it was made from. It's never
the safety gate: that's the day's menu, which the build checks."""
import json
import os
import random
import re
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagetext  # noqa: E402

NEAR = 0.95    # of the level's moving time is near enough
MAIN = 5 / 6   # of that time, what the main sets hold: a plan met it with 320 s of warm-up and stretches, and 11 of 25 minutes of work (2026-12-27)
STALE = 2      # a main movement used in this many of the recent sessions rests today, where another trains the same
KEPT = 2       # main movements kept from those sessions, at most
HAND = 2       # movements of each pattern a full-body plan chooses from (deal), in the main work and the smaller; three times that for another
HAND_EASY = 8  # and of its warm-up and cool-down
LEVELS = ("novice", "experienced", "advanced")
GROUPS = (("main", "Main work: big movements, where the main sets come from"),
          ("small", "Smaller work: arms, trunk and single joints, to pair with a main one or finish on"),
          ("easy", "Warm-up, mobility and breathing"))
# what a full-body session trains, each by any of these patterns
LEGS, TRUNK = {"squat", "lunge"}, {"anti-extension", "anti-rotation", "rotation"}
WHOLE_BODY = {"squat or lunge": LEGS, "hinge": {"hinge"}, "push": {"horizontal-push", "vertical-push"},
              "pull": {"horizontal-pull", "vertical-pull"},
              "trunk work": TRUNK}   # a carry alone left twists out of 28 plans in 30


def group(entry: dict, request: dict) -> str:
    """Which of GROUPS a movement on the saved menu is in, by its labels: a main one where the catalog says so, for strength
    only with a weight or at the listener's own level."""
    if entry.get("easy"):
        return "easy"
    conditioning = request.get("goal") == "conditioning"
    if ("conditioning" if conditioning else "strength") not in entry.get("main", ()):
        return "small"
    own, theirs = (LEVELS.index(x) if x in LEVELS else 0 for x in (entry.get("level"), request.get("level")))
    return "main" if conditioning or entry.get("loaded") or own >= theirs else "small"


def deal(brief: str, menu: dict, asked: str, rng=random) -> set[str]:
    """The movements on the menu this plan is not offered, drawn afresh for each plan: a few of each pattern stay, since
    a model shown two hundred picked the same four best-known lifts in 20 of 30 separate plans (2026-12-29). What they
    asked for by name or marked as liked stays, and so do two main movements of the last sessions, to progress; in the main work the
    weights they named come first. A mobility session is offered everything."""
    request = menu.get("request", {})
    if request.get("goal") == "mobility":
        return set()
    size = HAND if request.get("goal") == "general" and not request.get("target") else HAND * 3
    gear = [k.rstrip("s") for k in menu.get("weights") or {} if k != "unit" and k.rstrip("s") in asked.lower()]
    needs = {m.group(1): m.group(0) for m in re.finditer(r"^- \*\*.+?\*\* \(`([a-z0-9-]+)`.*$", brief, re.MULTILINE)}
    entries = [e for e in menu.get("movements", []) if e.get("patterns")]
    rng.shuffle(entries)
    named = {e["id"] for e in entries if asked_for(e, asked) or re.match(r"[^)]*, liked\b", needs.get(e["id"], "").partition("(")[2])}
    going_on = [e["id"] for e in entries if 0 < e.get("used", 0) < STALE and group(e, request) == "main"][:KEPT]
    keep, dealt = named | set(going_on), {}
    entries.sort(key=lambda e: (e.get("used", 0), group(e, request) == "main" and bool(gear)
                                and e["patterns"][0] != "lunge"   # listed with no kit, and done holding the weights
                                and not any(g in needs.get(e["id"], "").lower() for g in gear)))
    for e in entries:
        kind, own = group(e, request), e["patterns"][0]
        place = kind, own
        if size == HAND and own in LEGS:   # one hand for the legs, or a squat always won
            place = kind, "legs"
        elif size == HAND and own in TRUNK:
            place = "", "trunk"
        if dealt.get(place, 0) < (HAND_EASY if kind == "easy" else size + (place[1] == "trunk")):
            dealt[place] = dealt.get(place, 0) + 1
            keep.add(e["id"])
    return {e["id"] for e in entries} - keep


def sorted_menu(brief: str, menu: dict, without: set[str] = frozenset()) -> str:
    """The brief as the planner reads it (for_planner), its movements sorted into GROUPS by the saved menu's
    labels: from two hundred movements by pattern a small model built sprints out of seated arm drills."""
    slim = for_planner(brief)
    head, mark, rest = slim.partition("\n## Safe menu")
    listed, guide, after = rest.partition("\n## Programming guide")
    if not (mark and guide):
        return slim
    short = {m.group(1): m.group(0) for m in re.finditer(r"^- `([a-z0-9-]+)`.*$", listed, re.MULTILINE)}
    lines: dict[str, list[str]] = {name: [] for name, _ in GROUPS}
    known, under = {entry["id"]: entry for entry in menu.get("movements", [])}, {}
    for mid, line in short.items():   # in the brief's own order: what recent sessions didn't use first, another each day
        if mid in without:
            continue
        entry = known.get(mid)
        name = group(entry, menu.get("request", {})) if entry else "small"   # one the saved menu doesn't hold stays on the page
        pattern = (entry.get("patterns") or [""])[0] if entry else ""
        if pattern and under.get(name) != pattern:
            under[name] = pattern
            lines[name].append(f"#### {pattern}")
        lines[name].append(line)
    # and so does all that isn't a movement: the weights on hand, what LIGHT ONLY and the healthy side mean
    said = [line.replace("### Healthy side only", "Healthy side only:") for line in listed.split("\n") if line.strip()
            and not re.match(r"- `[a-z0-9-]+`|### (?!Healthy side only)|Every movement in the script|- Would open up", line)]
    return (head + mark + "\nEvery movement in the plan comes from here, by id. Sorted by code from what each one trains.\n"
            + "\n".join(said) + "\n\n"
            + "\n\n".join(f"### {title}\n" + "\n".join(lines[name]) for name, title in GROUPS if lines[name]) + "\n" + guide + after)

BLOCK = re.compile(r"^@@ (\d+) \| (\w+)[^|]*\| ?(.*)$", re.MULTILINE)


def measured(skeleton: str) -> tuple[str, int, int]:
    """(the plan as it runs, a line a block, with what code measured of it; the seconds they're moving; those of them in
    the main sets)."""
    rows, t, moving, main, sets, end, rests = [], 0, 0, 0, 0, 0, [0]
    for m in BLOCK.finditer(skeleton):
        seconds, kind, label = int(m.group(1)), m.group(2), m.group(3)
        rows.append(f"{t // 60}:{t % 60:02d} {kind} {seconds} s" + (f" | {label}" if label else ""))
        t += seconds
        if kind == "work":
            moving += seconds
            if not label.startswith(("Warm-up", "Cool-down")):
                sets, end, main = sets + 1, t, main + seconds
        elif kind == "rest":
            rests.append(seconds)
    return ("\n".join(rows) + f"\n\nMeasured by code: {t} s in all; moving for {moving} s ({100 * moving // max(t, 1)} %), {main} s of it main work; {sets} main "
            f"sets, the last ending at {end // 60}:{end % 60:02d}; longest rest {max(rests)} s, half of the rests "
            f"{sorted(rests)[len(rests) // 2]} s or less."), moving, main

OFFERED = 6    # movements named to choose from


def asked_for(entry: dict, asked: str) -> bool:
    """Whether what they typed names this movement, or its family by its last word ("squats")."""
    names = {n.lower() for n in (entry["name"], *entry.get("aliases", []), entry["name"].split()[-1]) if len(n) > 2}
    return any(re.search(rf"\b{re.escape(w)}(?:e?s)?\b", asked.lower()) for w in names)


def samey(menu: dict, parts: list, asked: str, page: str = "") -> list[str]:
    """What makes a plan too like the last few, or leaves a part of a full body out, each with what to choose instead:
    the saved menu's labels and counts decide, and only where the menu has another choice, offered in the order of the
    `page` the planner reads. A movement they asked for is theirs to repeat."""
    known, request = {e["id"]: e for e in menu.get("movements", [])}, menu.get("request", {})
    chosen = [known[i] for i in dict.fromkeys(i.movement for p in parts if not re.match(r"warm|cool", p.name, re.IGNORECASE)
                                              for i in p.items) if i in known]
    planned = {i.movement for p in parts for i in p.items}

    def instead(patterns, big: bool) -> list[str]:
        found = [e for e in known.values() if not e.get("easy") and not e.get("used") and e["id"] not in planned
                 and (e.get("patterns") or [""])[0] in patterns and (not page or f"`{e['id']}`" in page)]
        main = [e for e in found if group(e, request) == "main"]
        turn, ranked = {}, []   # one of each pattern in turn, or six planks would be offered before a twist
        for e in sorted(main if big else main or found, key=lambda e: page.find(f"`{e['id']}`")):
            turn[e["patterns"][0]] = turn.get(e["patterns"][0], 0) + 1
            ranked.append((turn[e["patterns"][0]], len(ranked), e["id"]))
        return [i for _, _, i in sorted(ranked)][:OFFERED]
    out, kept = [], 0
    for e in sorted(chosen, key=lambda e: e.get("used", 0)):
        if not e.get("used") or asked_for(e, asked):
            continue
        own = (e.get("patterns") or [""])[0]   # a squat's place can go to a lunge
        others = instead(next((ps for ps in WHOLE_BODY.values() if own in ps), {own}), group(e, request) == "main")
        if others and (e["used"] >= STALE or kept >= KEPT):
            out.append(f"{e['id']} was in {e['used']} of the last sessions: swap it for one of {', '.join(others)}.")
        else:
            kept += 1
    if request.get("goal") == "general" and not request.get("target"):
        done = {p for e in chosen for p in e.get("patterns", ())}
        for name, patterns in WHOLE_BODY.items():
            others = [] if done & patterns else instead(patterns, False)
            if others:
                out.append(f"A full body with no {name} in the main sets: add one of {', '.join(others)}.")
    return out


def unowned(menu: dict, parts: list) -> tuple[list[str], str]:
    """(the weights a plan names that aren't on hand, those that are), in the unit the kit lists them in."""
    kit = {k: v for k, v in (menu.get("weights") or {}).items() if k != "unit"}
    own = {float(w) for ws in kit.values() for w in ws}
    named = {float(w) for p in parts for i in p.items for w in re.findall(r"(\d+(?:\.\d+)?) ?(?:lb|kg)\b", i.load)}
    listed = "; ".join(f"{k} {', '.join(f'{w:g}' for w in ws)} {menu['weights']['unit']}" for k, ws in kit.items())
    return ([f"{w:g}" for w in sorted(named - own)] if own else []), listed


def last_time(brief: str) -> str:
    return "\n".join(re.findall(r"^- (?:Latest feedback|Last session|Last loads).*$", brief, re.MULTILINE))


def saved_menu(full: str) -> dict:
    """The menu saved beside a draft (tools/menu.py's record), or {} with none to read."""
    try:
        with open(full[:-len(".draft.txt")] + ".menu.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

FACTS = re.compile(r"^- \*\*.+?\*\* \((.+?)\): [^;,]+(?:, ([^;]+))?; (.*?); [a-z][a-z, ]*(?=; flags: |; load on |\.$)", re.MULTILINE)


def for_planner(brief: str) -> str:
    """The brief as the planner is handed it. The saved file keeps everything, for the writers; a planner picks
    movements and doses by id, so it's spared the muscles, positions and easier and harder names, and how to write a
    script. Never a side, a flag or a limit's load: those are the plan's safety and its arithmetic."""
    head, mark, menu = brief.partition("\n## Safe menu")
    menu, guide, rest = menu.partition("\n## Programming guide")
    menu = FACTS.sub(lambda m: f"- {m[1]}: " + (f"{m[2]}; " if m[2] else "") + m[3], menu)
    menu = re.sub(r"(\d+) s before its first set's go", r"setup \1 s", menu)   # the guide says what a setup is
    menu = re.sub(r"^  (?:Easier|Harder): .*\n|^Coaching notes: .*\n", "", menu, flags=re.MULTILINE)
    return head + mark + menu + guide + rest.partition("\n## Writing it")[0]


# --- what's said back to a plan that doesn't hold up

def refused(menu: dict, parts: list, out: set[str]) -> str:
    """What a plan may never have, and what to do about it: a weight they don't own, or a movement its page didn't offer
    (`out`; the skeleton would lay it out, since it's on the day's menu). "" for neither."""
    odd, own = unowned(menu, parts)
    if odd:
        return (f"They don't own a {' or a '.join(odd)}. On hand: {own}. Plan again, changing only that; at the heaviest, make a "
                "set harder with a slower lowering, a pause or more seconds.")
    undealt = sorted({i.movement for p in parts for i in p.items} & set(out))
    return (f"{', '.join(undealt)}: not on the menu above. Plan again with one from it in each one's place, and keep the rest."
            if undealt else "")


def alike(menu: dict, parts: list, asked: str, page: str) -> str:
    """What's said to a plan too like their last few sessions, or short of a full body (samey); "" for a plan that isn't."""
    same = samey(menu, parts, asked, page)
    return ("It's too like their last few sessions, or leaves part of a full body out:\n" + "\n".join(f"- {x}" for x in same)
            + "\nPlan again with these changes, the new movements at a load that suits them, and keep the clock as it was. "
            "Leave one only where it would break what they asked for.") if same else ""


def least_moving(brief: str) -> int:
    """The fewest seconds this listener should be moving, as the brief's Moving time gives it; 0 with none."""
    aim = re.search(r"they're moving for (\d+) to", brief)
    return int(aim.group(1)) if aim else 0


def thin(skeleton: str, brief: str) -> str:
    """What's said to a plan that moves them too little, or too little of it in the main sets; "" for enough."""
    facts, moving, main = measured(skeleton)
    least = least_moving(brief)
    if not (moving < least * NEAR or 0 < main < least * MAIN * NEAR):   # one with no main sets is a mobility day
        return ""
    short = max(least - moving, round(least * MAIN) - main)
    return (f"It fits the clock, but they're moving for {moving} s, {main} s of it in the main sets, and came for at least "
            f"{least}, {round(least * MAIN)} of it in the main sets. Put {short} s more into the main sets: sets of up to sixty "
            "seconds first, then one more pair of different movements. Take it from the rests, and from a warm-up or cool-down over "
            f"its seconds. If they said they're tired or sore today, keep the plan as it was. As it ran:\n{facts}\n\nPlan again.")


def wants(brief: str, asked: str) -> str:
    """Their words, today's and their last feedback, for a movement named in them."""
    return " ".join([asked, *re.findall(r"^- Latest feedback.*$", brief, re.MULTILINE)])


def already(text: str) -> str:
    """The session they already have (a block draft's text), as it runs, for a request to change it: planned from nothing,
    "swap the squats" came back as another workout. "" for anything else."""
    if not re.search(r"^clock: blocks", text, re.MULTILINE):
        return ""
    return ("# The session they already have\nIf they're asking to change it, change only what they asked, and what that needs, and keep "
            f"every other movement, set, weight and order. If they want another session, leave it.\n{measured(text)[0]}\n\n")


# --- the command

KEEP = "\n(--keep takes it as it is: for someone tired or sore, or where a change would break what they asked for.)"

SHAPE = """# The plan's file

JSON, saved beside the draft as `<stem>.plan.json`, then checked and laid out by `./harmonicfitness plan <draft> --check <that file>`:

{"format": "<a format's name from the guide>", "parts": [{"name": "Warm-up", "rounds": 1, "rest_after": 0, "transition": 0, "fixed": false,
  "items": [{"movement": "<id>", "seconds": 45, "reps": null, "load": "35 lb pair", "rest": 15}]}]}

`seconds` for a timed set (a side, for a one-sided movement) or `reps` for a counted one, never both; `rest` is the seconds after it;
`rest_after` the rest after each round but the last, in place of the last item's own; `transition` the seconds before the part to change
kit or place; `fixed` true only when the rests are the method's own dose, each then written, 5 s or more."""


def parts_of(plan: dict) -> list:
    """A plan file's parts, with the attributes the checks read. A file of another shape is refused by what's wrong."""
    import errors
    try:
        return [types.SimpleNamespace(name=str(p.get("name") or ""), items=[
            types.SimpleNamespace(movement=str(i["movement"]), load=str(i.get("load") or "")) for i in p["items"]]) for p in plan["parts"]]
    except (KeyError, TypeError, AttributeError) as e:
        raise errors.UsageError(f"the plan isn't in the shape the page gives (parts, each with items naming a movement): {e!r}") from None


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def beside(draft_path: str) -> tuple[str, dict]:
    """(the brief, the menu) saved beside a draft."""
    import draft
    import errors
    if not draft_path.endswith(draft.DRAFT_SUFFIX):
        raise errors.UsageError("give the draft's path, as the brief's --save named it: me/workouts/<stem>/<stem>.draft.txt")
    menu = saved_menu(draft_path)
    try:
        brief = _read(draft_path[:-len(draft.DRAFT_SUFFIX)] + ".brief.md")
    except OSError:
        brief = ""
    if not (brief and menu):
        raise errors.HarmonicFitnessError("no brief and menu beside this draft: run brief with --save for it first")
    return brief, menu


def guide(name: str) -> str:
    """A section of knowledge/planner.md."""
    import paths
    return pagetext.sections(_read(os.path.join(paths.ROOT, "knowledge", "planner.md")))[name]


def hand_path(draft_path: str) -> str:
    return draft_path[:-len(".draft.txt")] + ".hand.json"


def page(draft_path: str, asked: str, changing: bool = False) -> str:
    """What to plan from, with the hand it was dealt written beside the draft."""
    import errors
    import fileio
    brief, menu = beside(draft_path)
    now = already(_read(draft_path)) if changing and os.path.exists(draft_path) else ""
    if changing and not now:
        raise errors.HarmonicFitnessError("there's no session at that draft to change: leave --changing out")
    out = set() if changing else deal(brief, menu, wants(brief, asked))
    listed = sorted_menu(brief, menu, out)
    fileio.atomic_write(hand_path(draft_path), json.dumps({"asked": asked, "changing": changing, "out": sorted(out), "page": listed}))
    return "\n\n".join(filter(None, (
        "# How to plan\n" + guide("Plan"), "# First, list what they want\n" + guide("Asks"),
        f"# What they typed\n\"{asked}\"" if asked else "", now.strip(), listed, SHAPE)))


def check(draft_path: str, plan: dict, keep: bool = False) -> str:
    """The plan held to the rules, laid out as the draft's skeleton, and measured; `keep` for one kept as it is where a
    change would break what they asked for (never past a weight they don't own or a movement not offered)."""
    import catalog
    import fileio
    import skeleton
    brief, menu = beside(draft_path)
    try:
        hand = fileio.read_json(hand_path(draft_path), dict)
    except (OSError, ValueError):
        raise skeleton.Refused("no page to check this plan against: run plan with --asked first") from None
    parts = parts_of(plan)
    said = refused(menu, parts, set(hand.get("out") or []))
    if not said and not keep and not hand.get("changing"):
        said = alike(menu, parts, str(hand.get("asked") or ""), str(hand.get("page") or ""))
        said += KEEP if said else ""
    if said:
        raise skeleton.Refused(said)
    text = skeleton.lay_out_blocks(plan, menu, catalog.default(), int(menu.get("seconds") or 0))
    said = "" if keep else thin(text, brief)
    if said:
        raise skeleton.Refused(said + KEEP)
    fileio.atomic_write(draft_path, text)
    return ("Laid out, and written to the draft. As it runs:\n" + measured(text)[0] + "\n\n# Read it once against what they asked for\n" + guide("Check")
            + "\n\nWhere something is missed, change the plan's file and check it again. Then `./harmonicfitness host <draft> --coach \"<coach>\"`.")


def main(argv=None):
    import cli
    import errors
    import fileio
    ap = cli.ArgumentParser(prog="harmonicfitness plan", allow_abbrev=False,
                            description="The page to plan a session from, then the plan checked and laid out on the clock.")
    ap.add_argument("draft", help="the draft the brief was saved for (me/workouts/<stem>/<stem>.draft.txt)")
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--asked", metavar="WORDS", help="print the page to plan from, for what they asked for in their own words")
    what.add_argument("--check", metavar="PLAN", help="check a plan (a JSON file) made from that page, and write its skeleton to the draft")
    ap.add_argument("--changing", action="store_true", help="with --asked: they're changing the session at this draft, not asking for a new one")
    ap.add_argument("--keep", action="store_true", help="with --check: keep a plan sent back for being like the last ones or moving them too "
                                                        "little, where a change would break what they asked for")
    args = ap.parse_args(argv)
    if args.asked is not None:
        if args.keep:
            ap.error("--keep goes with --check")
        print(page(args.draft, args.asked.strip(), args.changing))
        return 0
    if args.changing:
        ap.error("--changing goes with --asked")
    try:
        plan = fileio.read_json(args.check, dict)
    except (OSError, ValueError) as e:
        raise errors.UsageError(f"the plan couldn't be read as JSON: {e}") from None
    print(check(args.draft, plan, args.keep))
    return 0


if __name__ == "__main__":
    import cli
    sys.exit(cli.run(main))
