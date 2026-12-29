"""A block draft's plan, made as the brief is saved by a small model held up by code (writers.BLOCK_MODELS): what they
asked for as a checklist, a plan from a menu code has sorted, code's measurements of it, a fresh read of it against the
checklist, and the plan again where something is missed. What each request is told is knowledge/planner.md. The agent
plans it itself (plan_workout) only when this gives none.

On five invented listeners (2026-12-27) a small model given the whole brief in one go missed plain requests (the
weight they named, intervals); this way its plans were as good a workout as Claude Sonnet's, for about a cent."""
import asyncio
import random
import re
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from . import blockwriter, tools, writers

READS = 2      # the times a plan is read against what they asked for
TRIES = 9      # and the most requests for a plan, code's refusals counted
PUSHES = 2     # times a plan is sent back for moving them too little
NEAR = 0.95    # of the level's moving time is near enough
STALE = 2      # a main movement used in this many of the recent sessions rests today, where another trains the same
KEPT = 2       # main movements kept from those sessions, at most
HAND = 2       # movements of each pattern a full-body plan chooses from (deal), in the main work and the smaller; three times that for another
HAND_EASY = 8  # and of its warm-up and cool-down
VARIED = 2     # times a plan is sent back for repeating them, or for a full body with a part left out
MAIN = 5 / 6   # of that time, what the main sets hold: a plan met it with 320 s of warm-up and stretches, and 11 of 25 minutes of work (2026-12-27)


class Ask(BaseModel):
    want: str = Field(description="one thing they want of this session, in a short plain sentence")
    test: str = Field(description="what in a plan would show it was done, concretely enough to check: which sets, loads, "
                                  "seconds, order or rests")
    about: Literal["plan", "talk"] = Field(description="plan: the training itself; talk: what's said or told")


class Asks(BaseModel):
    asks: list[Ask]


class Plan(BaseModel):
    thinking: str = Field(description="two or three sentences: the shape of the session and how each request is met")
    format: str = Field(description="its format, by its name in the programming guide's list")
    parts: list[tools.PlanPart]


class Miss(BaseModel):
    want: str
    why: str = Field(description="what in the plan misses it, naming the set")
    change: str = Field(description="the exact change: which movement, load, seconds, rest or part")


class Misses(BaseModel):
    misses: list[Miss] = Field(description="empty when the plan does all of it")


ASKER, PLANNER, CHECKER = (Agent(output_type=kind, retries=3) for kind in (Asks, Plan, Misses))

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
    """The brief as the planner reads it (blockwriter.for_planner), its movements sorted into GROUPS by the saved menu's
    labels: from two hundred movements by pattern a small model built sprints out of seated arm drills."""
    slim = blockwriter.for_planner(brief)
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


def before(deps) -> str:
    """The session this conversation already has, as it runs, for a request to change it: planned from nothing, "swap
    the squats" came back as another workout. "" with none. Read before the new skeleton can take its place."""
    full, _ = tools._mine(deps, deps.earlier) if deps.earlier else (None, "")
    try:
        text = writers._read(full) if full else ""
    except OSError:
        return ""
    if not re.search(r"^clock: blocks", text, re.MULTILINE):
        return ""
    return ("# The session they already have\nIf they're asking to change it, change only what they asked, and what that needs, and keep "
            f"every other movement, set, weight and order. If they want another session, leave it.\n{measured(text)[0]}\n\n")


def _brief(deps, path: str) -> str:
    full, _ = tools._mine(deps, path)
    return writers._read(full[:-len(".draft.txt")] + ".brief.md")


async def _asked(deps, who: str, agent: Agent, model, prompt: str, usage, history=None):
    """One request, sent again once when the service fails."""
    for again in (False, True):
        try:
            return await writers._ask(deps, "plan", agent, model, prompt, usage, "MEDIUM", history=history, label=who, guide=who)
        except Exception as e:  # noqa: BLE001 - narrowed below
            if again or not writers.transient(e):
                raise
            await asyncio.sleep(writers.PAUSE)


async def asks(deps, model, usage, path: str) -> list[Ask]:
    """What they want of this session, from their words today and their feedback on the last; none when that failed."""
    brief = _brief(deps, path)
    said = deps.asked
    try:
        got = await _asked(deps, "asks", ASKER, writers.block_model(deps, "plan", model), usage=usage, prompt=(
            f"What they typed today: \"{said}\"\n\n{before(deps)}{last_time(brief)}\n\nTheir limits:\n{blockwriter.limits_of(brief) or 'None today.'}"))
        return got.output.asks
    except Exception as e:  # noqa: BLE001 - narrowed below
        if not writers.stands_in(e, writers.block_model(deps, "plan", model), model):
            raise
        return []


async def plan(deps, model, usage, path: str, wanted: list[Ask]) -> tuple[str, Plan] | None:
    """(the skeleton, its plan), or None when no plan could be laid out and the agent plans instead."""
    own, model, brief = model, writers.block_model(deps, "plan", model), _brief(deps, path)
    menu = blockwriter.saved_menu(tools._mine(deps, path)[0])
    changing, varied = bool(before(deps)), 0   # a session they're changing keeps what they didn't ask to change
    out = set() if changing else deal(brief, menu, " ".join([deps.asked, *re.findall(r"^- Latest feedback.*$", brief, re.MULTILINE)]))
    page, limits = sorted_menu(brief, menu, out), blockwriter.limits_of(brief) or "None today."
    todo = "\n".join(f"- {a.want} (done when: {a.test})" for a in wanted if a.about == "plan")
    said = f"# What they typed\n\"{deps.asked}\"\n\n# What they asked for\n{todo or '- What they typed.'}\n\n"
    aim = re.search(r"they're moving for (\d+) to", brief)
    prompt, history, best, reads, pushes = said + before(deps) + page + "\n\nPlan the session.", None, None, 0, 0
    try:
        for _ in range(TRIES):
            got = await _asked(deps, "plan", PLANNER, model, prompt, usage, history)
            history, made = got.all_messages(), got.output
            odd, own = unowned(menu, made.parts)
            if odd:
                writers.logline(deps, "plan refused: a weight not on hand")
                prompt = (f"They don't own a {' or a '.join(odd)}. On hand: {own}. Plan again, changing only that; at the heaviest, make a "
                          "set harder with a slower lowering, a pause or more seconds.")
                continue
            undealt = sorted({i.movement for p in made.parts for i in p.items} & out)
            if undealt:   # the engine would lay it out: it's on the day's menu, only not in this plan's hand
                writers.logline(deps, "plan refused: a movement not offered")
                prompt = f"{', '.join(undealt)}: not on the menu above. Plan again with one from it in each one's place, and keep the rest."
                continue
            same = samey(menu, made.parts, deps.asked, page) if varied < VARIED and not changing else []
            if same:
                varied += 1
                writers.logline(deps, f"plan sent back: {len(same)} to vary")
                prompt = ("It's too like their last few sessions, or leaves part of a full body out:\n" + "\n".join(f"- {x}" for x in same)
                          + "\nPlan again with these changes, the new movements at a load that suits them, and keep the clock as it was. "
                          "Leave one only where it would break what they asked for.")
                continue
            laid = await asyncio.to_thread(tools.plan_skeleton, deps, path, [p.model_dump() for p in made.parts])
            if laid.code != 0 or laid.refused:
                prompt = f"Code couldn't lay that out: {laid.error or laid.output}\nPlan again, changing only what that needs."
                continue
            facts, moving, main = measured(laid.output)
            best = laid.output, made
            least = int(aim.group(1)) if aim else 0
            if pushes < PUSHES and (moving < least * NEAR or 0 < main < least * MAIN * NEAR):   # one with no main sets is a mobility day
                pushes += 1
                writers.logline(deps, f"plan sent back: moving {moving} s of {least}, {main} s of it main work")
                short = max(least - moving, round(least * MAIN) - main)
                prompt = (f"It fits the clock, but they're moving for {moving} s, {main} s of it in the main sets, and came for at least "
                          f"{least}, {round(least * MAIN)} of it in the main sets. Put {short} s more into the main sets: sets of up to sixty "
                          "seconds first, then one more pair of different movements. Take it from the rests, and from a warm-up or cool-down over "
                          f"its seconds. If they said they're tired or sore today, keep the plan as it was. As it ran:\n{facts}\n\nPlan again.")
                continue
            if reads == READS:
                break
            reads += 1
            choices = writers._section(page, "Safe menu")
            misses = (await _asked(deps, "check-plan", CHECKER, model, usage=usage, prompt=(
                f"{said}# Last time\n{last_time(brief)}\n\n# Their limits\n{limits}\n\n{choices}\n\n# The plan as it runs\n{facts}"))).output.misses
            writers.logline(deps, f"plan read: {len(misses)} missed")
            if not misses:
                break
            prompt = ("The plan was laid out and read against what they asked for:\n"
                      + "\n".join(f"- {m.want}: {m.why} Change: {m.change}" for m in misses[:4]) + f"\n\nAs it ran:\n{facts}\n\nPlan again. "
                      "Make each change that holds up against the menu and the clock, and keep the rest as it was.")
    except Exception as e:  # noqa: BLE001 - a plan already laid out is used; with none, the agent plans
        if not writers.stands_in(e, model, own):
            raise
        writers.logline(deps, f"planning stopped ({type(e).__name__})")
    return best


def log_fields(brief: str, made: Plan) -> tools.LogFields:
    """The session's log, as the agent would have given it."""
    known = re.findall(r"^- ([a-z-]+): [A-Z]", writers._section(brief, "Programming guide").partition("Formats that suit")[2], re.MULTILINE)
    names = blockwriter._names(writers._section(brief, "Safe menu"))
    loads = {}
    for part in made.parts:
        if not re.match(r"warm|cool", part.name, re.IGNORECASE):
            for i in part.items:
                dose = f"{i.reps} reps" if i.reps else f"{i.seconds} s"
                loads.setdefault(names.get(i.movement, i.movement), ", ".join(x for x in (i.load.replace(";", ",").replace("=", " "), dose) if x))
    return tools.LogFields(format=made.format if made.format in known or not known else known[0], topics=blockwriter.UNTOLD,
                           loads="; ".join(f"{name} = {load}" for name, load in loads.items()))
