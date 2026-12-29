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
from .shared import hosting, planning

READS = 2      # the times a plan is read against what they asked for
TRIES = 9      # and the most requests for a plan, code's refusals counted
PUSHES = 2     # times a plan is sent back for moving them too little
VARIED = 2     # times a plan is sent back for repeating them, or for a full body with a part left out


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


def before(deps) -> str:
    """The session this conversation already has, as it runs, for a request to change it: planned from nothing, "swap
    the squats" came back as another workout. "" with none. Read before the new skeleton can take its place."""
    full, _ = tools._mine(deps, deps.earlier) if deps.earlier else (None, "")
    try:
        text = writers._read(full) if full else ""
    except OSError:
        return ""
    return planning.already(text)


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
            f"What they typed today: \"{said}\"\n\n{before(deps)}{planning.last_time(brief)}\n\nTheir limits:\n{hosting.limits_of(brief) or 'None today.'}"))
        return got.output.asks
    except Exception as e:  # noqa: BLE001 - narrowed below
        if not writers.stands_in(e, writers.block_model(deps, "plan", model), model):
            raise
        return []


async def plan(deps, model, usage, path: str, wanted: list[Ask]) -> tuple[str, Plan] | None:
    """(the skeleton, its plan), or None when no plan could be laid out and the agent plans instead."""
    own, model, brief = model, writers.block_model(deps, "plan", model), _brief(deps, path)
    menu = planning.saved_menu(tools._mine(deps, path)[0])
    changing, varied = bool(before(deps)), 0   # a session they're changing keeps what they didn't ask to change
    out = set() if changing else planning.deal(brief, menu, planning.wants(brief, deps.asked))
    page, limits = planning.sorted_menu(brief, menu, out), hosting.limits_of(brief) or "None today."
    todo = "\n".join(f"- {a.want} (done when: {a.test})" for a in wanted if a.about == "plan")
    said = f"# What they typed\n\"{deps.asked}\"\n\n# What they asked for\n{todo or '- What they typed.'}\n\n"
    prompt, history, best, reads, pushes = said + before(deps) + page + "\n\nPlan the session.", None, None, 0, 0
    try:
        for _ in range(TRIES):
            got = await _asked(deps, "plan", PLANNER, model, prompt, usage, history)
            history, made = got.all_messages(), got.output
            prompt = planning.refused(menu, made.parts, out)
            if prompt:
                writers.logline(deps, "plan refused: " + ("a weight not on hand" if planning.unowned(menu, made.parts)[0] else "a movement not offered"))
                continue
            prompt = planning.alike(menu, made.parts, deps.asked, page) if varied < VARIED and not changing else ""
            if prompt:
                varied += 1
                writers.logline(deps, "plan sent back: too like the last ones")
                continue
            laid = await asyncio.to_thread(tools.plan_skeleton, deps, path, [p.model_dump() for p in made.parts])
            if laid.code != 0 or laid.refused:
                prompt = f"Code couldn't lay that out: {laid.error or laid.output}\nPlan again, changing only what that needs."
                continue
            facts, moving, main = planning.measured(laid.output)
            best = laid.output, made
            prompt = planning.thin(laid.output, brief) if pushes < PUSHES else ""
            if prompt:
                pushes += 1
                writers.logline(deps, f"plan sent back: moving {moving} s of {planning.least_moving(brief)}, {main} s of it main work")
                continue
            if reads == READS:
                break
            reads += 1
            choices = writers._section(page, "Safe menu")
            misses = (await _asked(deps, "check-plan", CHECKER, model, usage=usage, prompt=(
                f"{said}# Last time\n{planning.last_time(brief)}\n\n# Their limits\n{limits}\n\n{choices}\n\n# The plan as it runs\n{facts}"))).output.misses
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
    names = hosting._names(writers._section(brief, "Safe menu"))
    loads = {}
    for part in made.parts:
        if not re.match(r"warm|cool", part.name, re.IGNORECASE):
            for i in part.items:
                dose = f"{i.reps} reps" if i.reps else f"{i.seconds} s"
                loads.setdefault(names.get(i.movement, i.movement), ", ".join(x for x in (i.load.replace(";", ",").replace("=", " "), dose) if x))
    return tools.LogFields(format=made.format if made.format in known or not known else known[0], topics=blockwriter.UNTOLD,
                           loads="; ".join(f"{name} = {load}" for name, load in loads.items()))
