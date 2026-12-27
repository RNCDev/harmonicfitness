"""A block draft's plan, made as the brief is saved by a small model held up by code (writers.BLOCK_MODELS): what they
asked for as a checklist, a plan from a menu code has sorted, code's measurements of it, a fresh read of it against the
checklist, and the plan again where something is missed. What each request is told is knowledge/planner.md. The agent
plans it itself (plan_workout) only when this gives none.

On five invented listeners (2026-12-27) a small model given the whole brief in one go missed plain requests (the
weight they named, intervals); this way its plans were as good a workout as Claude Sonnet's, for about a cent."""
import asyncio
import re
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from . import blockwriter, tools, writers

READS = 2      # the times a plan is read against what they asked for
TRIES = 9      # and the most requests for a plan, code's refusals counted
PUSHES = 2     # times a plan is sent back for moving them too little
NEAR = 0.95    # of the level's moving time is near enough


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

LEVELS = {"novice": 0, "experienced": 1, "advanced": 2}
BIG = {"glutes", "quads", "hamstrings", "back", "chest"}
ENTRY = re.compile(r"^- \*\*.+?\*\* \(`([a-z0-9-]+)`[^)]*\): (.*)$", re.MULTILINE)
MUSCLES = re.compile(r"(?:novice|experienced|advanced); ([a-z ,]+?)(?:;|\.)")
LOADED = re.compile(r"dumbbell|kettlebell|barbell|band|bar\b")
GROUPS = (("main", "Main work: big movements, where the main sets come from"),
          ("small", "Smaller work: arms, trunk and single joints, to pair with a main one or finish on"),
          ("easy", "Warm-up, mobility and breathing"))


def group(movement: str, facts: str, level: int, conditioning: bool) -> str:
    """Which of GROUPS a movement on the menu is in, by the catalog's facts on its line: its muscles, position, kit and level."""
    found = MUSCLES.search(facts)
    muscles = {x.strip() for x in found.group(1).split(",")} if found else set()
    own = next((n for name, n in LEVELS.items() if f", {name};" in facts), 0)
    if re.search(r"\b(?:mobility|breathing|skill),", facts):
        return "easy"
    if not muscles & BIG or movement.startswith("wall-"):
        return "small"
    if conditioning:
        return "main" if len(muscles) >= 3 and not facts.startswith("seated") else "small"
    return "main" if len(muscles) >= 2 and (LOADED.search(facts.partition(";")[2].partition(";")[0]) or own >= level) else "small"


def sorted_menu(brief: str) -> str:
    """The brief as the planner reads it (blockwriter.for_planner), its menu sorted into GROUPS: from two hundred
    movements by pattern a small model built sprints out of seated arm drills."""
    slim = blockwriter.for_planner(brief)
    head, mark, rest = slim.partition("\n## Safe menu")
    menu, guide, after = rest.partition("\n## Programming guide")
    if not (mark and guide):
        return slim
    short = {m.group(1): m.group(0) for m in re.finditer(r"^- `([a-z0-9-]+)`.*$", menu, re.MULTILINE)}
    level = LEVELS.get(blockwriter.level_of(brief), 0)
    lines: dict[str, list[str]] = {name: [] for name, _ in GROUPS}
    for m in ENTRY.finditer(writers._section(brief, "Safe menu")):
        if m.group(1) in short:
            lines[group(m.group(1), m.group(2), level, brief.startswith("# Today's brief: conditioning"))].append(short.pop(m.group(1)))
    lines["small"] += short.values()   # a line it couldn't read stays on the menu
    # and so does all that isn't a movement: the weights on hand, what LIGHT ONLY and the healthy side mean
    said = [line.replace("### Healthy side only", "Healthy side only:") for line in menu.split("\n") if line.strip()
            and not re.match(r"- `[a-z0-9-]+`|### (?!Healthy side only)|Every movement in the script|- Would open up", line)]
    return (head + mark + "\nEvery movement in the plan comes from here, by id. Sorted by code from what each one trains.\n"
            + "\n".join(said) + "\n\n"
            + "\n\n".join(f"### {title}\n" + "\n".join(lines[name]) for name, title in GROUPS if lines[name]) + "\n" + guide + after)


BLOCK = re.compile(r"^@@ (\d+) \| (\w+)[^|]*\| ?(.*)$", re.MULTILINE)


def measured(skeleton: str) -> tuple[str, int]:
    """(the plan as it runs, a line a block, with what code measured of it; the seconds they're moving)."""
    rows, t, moving, sets, end, rests = [], 0, 0, 0, 0, [0]
    for m in BLOCK.finditer(skeleton):
        seconds, kind, label = int(m.group(1)), m.group(2), m.group(3)
        rows.append(f"{t // 60}:{t % 60:02d} {kind} {seconds} s" + (f" | {label}" if label else ""))
        t += seconds
        if kind == "work":
            moving += seconds
            if not label.startswith(("Warm-up", "Cool-down")):
                sets, end = sets + 1, t
        elif kind == "rest":
            rests.append(seconds)
    return ("\n".join(rows) + f"\n\nMeasured by code: {t} s in all; moving for {moving} s ({100 * moving // max(t, 1)} %); {sets} main "
            f"sets, the last ending at {end // 60}:{end % 60:02d}; longest rest {max(rests)} s, half of the rests "
            f"{sorted(rests)[len(rests) // 2]} s or less."), moving


def unowned(brief: str, parts: list) -> tuple[list[str], str]:
    """(the weights a plan names that aren't on hand, those that are), both in pounds or kilos as the brief lists them."""
    line = re.search(r"^- Loads on hand: (.*?)(?:\. (?:At the|Prescribe)|$)", brief, re.MULTILINE)
    if not line:
        return [], ""
    listed = re.sub(r" \(heaviest[^)]*\)", "", line.group(1))
    own = set(re.findall(r"\d+(?:\.\d+)?", listed))
    named = {w for p in parts for i in p.items for w in re.findall(r"(\d+(?:\.\d+)?) ?(?:lb|kg)\b", i.load)}
    return (sorted(named - own, key=float) if own else []), listed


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
    page, limits = sorted_menu(brief), blockwriter.limits_of(brief) or "None today."
    todo = "\n".join(f"- {a.want} (done when: {a.test})" for a in wanted if a.about == "plan")
    said = f"# What they typed\n\"{deps.asked}\"\n\n# What they asked for\n{todo or '- What they typed.'}\n\n"
    aim = re.search(r"they're moving for (\d+) to", brief)
    prompt, history, best, reads, pushes = said + before(deps) + page + "\n\nPlan the session.", None, None, 0, 0
    try:
        for _ in range(TRIES):
            got = await _asked(deps, "plan", PLANNER, model, prompt, usage, history)
            history, made = got.all_messages(), got.output
            odd, own = unowned(brief, made.parts)
            if odd:
                writers.logline(deps, "plan refused: a weight not on hand")
                prompt = (f"They don't own a {' or a '.join(odd)}. On hand: {own}. Plan again, changing only that; at the heaviest, make a "
                          "set harder with a slower lowering, a pause or more seconds.")
                continue
            laid = await asyncio.to_thread(tools.plan_skeleton, deps, path, [p.model_dump() for p in made.parts])
            if laid.code != 0 or laid.refused:
                prompt = f"Code couldn't lay that out: {laid.error or laid.output}\nPlan again, changing only what that needs."
                continue
            facts, moving = measured(laid.output)
            best = laid.output, made
            if aim and moving < int(aim.group(1)) * NEAR and pushes < PUSHES:
                pushes += 1
                writers.logline(deps, f"plan sent back: moving {moving} s of {aim.group(1)}")
                prompt = (f"It fits the clock, but they're moving for only {moving} s and came for at least {aim.group(1)}. Put "
                          f"{int(aim.group(1)) - moving} s more into the sets and take it from the rests: longer or more sets, pairs back "
                          f"to back, or one more pair. As it ran:\n{facts}\n\nPlan again.")
                continue
            if reads == READS:
                break
            reads += 1
            menu = writers._section(page, "Safe menu")
            misses = (await _asked(deps, "check-plan", CHECKER, model, usage=usage, prompt=(
                f"{said}# Last time\n{last_time(brief)}\n\n# Their limits\n{limits}\n\n{menu}\n\n# The plan as it runs\n{facts}"))).output.misses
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
