"""The writers' room for a block draft (docs/script-clock-design.md), which writers.write hands over by its header: code
runs the clock, the host only talks. One research request finds a few true stories as rich raw material, and short items for the rests (find.md); one
host request, by knowledge/host.md and a single page (the listener, the movements, the material, a running order of a
line a block), writes the whole session, and nothing is sent back to be written again: code turns it into the draft and
the build makes that ready to record (tools/mend.py), taking out a sentence that runs over or isn't safe for them, and
saying what the welcome left out."""
import asyncio
import re
from dataclasses import replace
from typing import Literal

from pydantic import BaseModel, Field, computed_field, model_validator
from pydantic_ai import Agent, ModelRetry

from . import judge, tools, writers
from .shared import hosting, planning


FORMATS, KINDS = hosting.FORMATS, hosting.KINDS


class Tale(writers.About, BaseModel):
    """One story's raw material, or a short item, in the shape writers.stories and the told log read."""
    number: int = Field(description="its number, from 1")
    title: str = Field(description="a short title, for the log")
    topic: str = Field(description="its topic as their list names it, or - for none")
    source: str = Field(description="the source addresses")
    material: str = Field(description="a story: 250 to 350 words of plain factual sentences, in time order; a short item: "
                                      "20 to 40 words")
    surprise: str = Field(default="", description="a story's surprise, and what mustn't be given away before it; empty if there's none")
    ending: str = Field(default="", description="how a story came out, in a sentence or two: the deciding thing itself (who won, what was "
                                                "ruled, what the fix was) and what followed; empty if your results don't say it, or for a short item")
    kind: Literal["story", "on", "news", "fact"] = Field(default="story", description="a story, or which short item: on (near them), news or fact")
    happened: str = Field(default="", description="for news, the day it happened, YYYY-MM-DD, as the source gives it; empty otherwise")
    about: str = Field(default="", description=writers.ABOUT)

    @model_validator(mode="after")
    def _kind_from_topic(self):
        """A short item with its kind put in its topic, as a small model may: the log refuses a topic that isn't theirs."""
        if self.topic.strip().lower() in KINDS:
            self.kind, self.topic = self.topic.strip().lower(), "-"
        return self

    @computed_field
    @property
    def format(self) -> str:
        return FORMATS[self.kind]

    @computed_field
    @property
    def text(self) -> str:
        return hosting.tale_text(self.material, self.surprise, self.ending)


class Tales(BaseModel):
    stories: list[Tale]


class BlockTalk(BaseModel):
    number: int = Field(description="the block's number in the running order")
    text: str = Field(description="everything said in it, but for a set's last line")
    last: str = Field(default="", description="a set's last line, where the running order gives it one")


class Script(BaseModel):
    blocks: list[BlockTalk]
    used: list[int] = Field(default=[], description="the numbers of the stories told and the short items said")


HOST = Agent(output_type=Script, retries=2)
THINKS = "LOW"   # how hard the host does: medium cost Sonnet half as much again, and its scripts read no better (2026-12-27)
UNTOLD = "the coach's own talk"   # a session's topics in the log code writes, until its stories are told
TELLER = Agent(output_type=Tales, retries=2)

STORIES = 3        # the stories find.md asks for
SPARES = 2         # and those asked for past a session's places, so the best are told: the searches are the cost, and five
                   # stories came from the three that found three (2.5 cents both ways, 12 asks each, 2026-12-30)






def edits(said: dict[int, hosting.Said]) -> list[writers.Edited]:
    return [writers.Edited(number=n, text=hosting.draft_text(x)) for n, x in said.items()]


WHOLE = 200        # the fewest words of a story's material before it's sent back for more
AN_ITEM = 90       # and with fewer than this it's a short item, whatever it was called
ENDING = 6         # the fewest words that say how a story came out


class Ending(BaseModel):
    number: int
    ending: str = Field(description="how it came out, in a sentence, from its own material; empty if the material doesn't say")


class Fit(BaseModel):
    missing: list[str] = Field(description="each thing they asked to hear that no story or item answers, with the search that "
                                           "would find it; empty when all are")
    flat: list[int] = Field(default=[], description="the numbers of the stories nobody would retell; empty when all are worth it")
    endings: list[Ending] = Field(default=[], description="one for each story marked as having no ending given")


FIT = Agent(output_type=Fit, retries=2)


def teller(deps, model, usage, count: int, wanted=None, flat: set[str] | None = None, short: int = 0) -> Agent:
    """The researcher, its answer held to its shape by code: whole stories, enough of them, each with its ending (a small
    model told the ending in the material and left the field empty, so every story it found was dropped, 2026-12-27),
    and, by a fresh read of each answer, on what they asked to hear (`wanted`, a future of planner.asks) and worth
    retelling: the titles that aren't go in `flat`, to be told last. With `count` stories whole and worth telling, a
    spare with something wrong is dropped, never sent back for. Nor is a list without its short items (`short` were asked
    for) let through at once. Sent back twice at most: what's still short then is used as it is."""
    agent, tries = Agent(output_type=Tales, retries=3), []
    flat = set() if flat is None else flat

    def faults(s: Tale) -> list[str]:
        """What a story still lacks."""
        words = len(s.material.split())
        return ([f'story {s.number} "{s.title}": `ending` is empty. Say how it came out, from your results.'] * (len(s.ending.split()) < ENDING)
                + [f'story {s.number} "{s.title}": only {words} words of material; it needs 250 to 350, '
                   "with the names, numbers and turns your results give."] * (words < WHOLE))

    async def read(got: Tales) -> list[str]:
        try:
            talk = await wants(wanted)
            found = "\n\n".join(f"{s.number} ({s.kind}) {s.title}: " + (f"{s.material}\nHow it ends: {s.ending or 'not given'}" if s.kind == "story" else s.material)
                                for s in got.stories)
            r = (await writers._ask(deps, "research", FIT, model, "What they want to hear:\n" + ("\n".join(f"- {x}" for x in talk) or "- nothing named")
                                    + f"\n\nWhat was found:\n{found}", usage, "MEDIUM", label="fit", guide="fit")).output
            ends = {e.number: e.ending.strip() for e in r.endings}
            for s in got.stories:   # four whole stories were thrown away for a field left empty three times over (2026-12-27)
                if s.kind == "story" and len(s.ending.split()) < ENDING:
                    s.ending = ends.get(s.number, s.ending)
            dull = [s for s in got.stories if s.kind == "story" and s.number in r.flat]
            flat.clear()
            flat.update(s.title for s in dull)
            enough = len([s for s in got.stories if s.kind == "story" and s not in dull and not faults(s)]) >= count
            return ([f"they asked to hear this and nothing here answers it: {x}" for x in (r.missing[:3] if talk else [])]
                    + [f'story {s.number} "{s.title}" is news, not a story: nobody wants something, meets trouble and comes out changed. Bring '
                       "another in its place." for s in dull if not enough])
        except Exception as e:  # noqa: BLE001 - a second look only: without it the stories stand
            writers.logline(deps, f"research not read back ({type(e).__name__})")
            return []

    @agent.output_validator
    async def whole(got: Tales) -> Tales:
        for s in got.stories:
            if s.kind == "story" and len(s.material.split()) < AN_ITEM:
                s.kind = "fact"
        wrong = await read(got) if wanted is not None else []
        stories = [s for s in got.stories if s.kind == "story"]
        lacking = [s for s in stories if faults(s)]
        if len([s for s in stories if s not in lacking and s.title not in flat]) >= count:
            got.stories = [s for s in got.stories if s not in lacking]
        else:
            wrong += [x for s in lacking for x in faults(s)]
        if len(stories) < count:
            wrong.append(f"only {len(stories)} whole stories; this session needs {count}.")
        items = len(got.stories) - len([s for s in got.stories if s.kind == "story"])
        if items < short // 2:   # five stories crowded them out of two lists in twelve
            wrong.append(f"only {items} short items; this session needs {short}, from what you've already found.")
        tries.append(len(wrong))
        if wrong and len(tries) < 3:
            writers.logline(deps, f"research sent back: {len(wrong)} to put right")
            raise ModelRetry("Return the whole list again, with these put right (search again only where you need to):\n- "
                             + "\n- ".join(wrong))
        return got
    return agent


async def wants(wanted) -> list[str]:
    """What they asked to hear, from planner.asks (a future of it, or None); none when that failed."""
    try:
        return [a.want for a in await asyncio.wrap_future(wanted) if a.about == "talk"] if wanted is not None else []
    except Exception:  # noqa: BLE001 - it only says which story goes first; asks has logged why
        return []


async def _tales(deps, model, usage, path: str, search, minutes: int,
                 count: int, short: int, wanted=None) -> list[Tale]:
    """The researcher's stories and short items; none when it failed twice, and the session is the coach's talk."""
    aide = writers.block_model(deps, "research", model)
    left_out = re.search(r"^skip_formats\s*=\s*\[([^\]]*)\]", writers._home_text(deps, "content.md"), re.MULTILINE)
    never = [kind for kind in ("on", "news") if left_out and f'"{FORMATS[kind]}"' in left_out.group(1)]
    asked = deps.asked
    ask = writers.Brief(agent=TELLER, guide="find", count=count + 2, enough=count, ask=(   # one a place: a repeat is written again
        (f"# What they asked for today, in their words\n\n\"{asked}\"\n\nIf that names something to hear (a story, a subject, a kind of news), "
         "it comes before everything below: search for it first, and again another way if the first search misses. Bring it as story 1, on "
         "that subject and not a neighbor of it (a Tudor story happens in Tudor times), and a spare on it too. Something small they asked "
         "for (an artist, a result) is a short item, with the name or the number that makes it worth hearing.\n\n" if asked else "") +
        f"# What to find\n\nThis session has {count} place{'s' * (count > 1)} for a story, and the best of what you bring are told: "
        f"find {count + SPARES}, not three. "
        + f"And {short} short items, " + ("of these kinds only: " + ", ".join(k for k in ("on", "news", "fact") if k not in never)) + ". "
        + f"Number everything in one run, the stories first. Search the web at most {writers.SEARCHES} times in all."))
    for again in (False, True):
        one, flat = model if again else aide, set()   # the turn's own model when the small one couldn't
        try:
            found = await writers.stories(deps, one, usage, path, minutes, search,
                                          brief_for=replace(ask, agent=teller(deps, one, usage, count, wanted, flat, short)))
            # a story whose ending the searches didn't give is never started: "my notes don't say" cost a listener's trust
            kept = [one for one in found if one.kind not in never and (one.kind != "story" or one.ending.strip())]
            return await judge.best(deps, model, kept, judge.subjects(await wants(wanted)), flat)   # the session takes as many as it has places, in order
        except Exception as e:  # noqa: BLE001 - narrowed below, as writers.placed_stories does
            if not writers.stands_in(e, one, model):
                raise
            writers.logline(deps, "research failed: " + ("the coach talks instead" if again else "written again"))
            if not again and aide is model:   # the same service again: give it a moment
                await asyncio.sleep(writers.PAUSE)
    return []


async def write(deps, model, usage, path: str, search=(), name: str | None = None,
                coach: str | None = None) -> tuple[str, str]:
    """writers.write for a block skeleton: (the draft, a note for the agent)."""
    full, rel = tools._mine(deps, path)
    if full is None:
        raise writers.NotReady(rel)
    plain = replace(deps, say=None)
    name, coach = name or tools.build_name(path), coach or deps.brief_coach
    if not (name and coach):
        raise writers.NotReady("build the skeleton first (write_file with build_name and coach): its word budgets come next")
    try:
        brief = writers._read(full[:-len(".draft.txt")] + ".brief.md")
    except OSError:
        raise writers.NotReady("no brief beside this draft: run brief with --save for it first") from None
    skeleton = writers._read(full)

    async def measured(where: set[int] | None) -> tuple[str, list[hosting.Block]]:
        marked = hosting.with_places(skeleton, where)
        await asyncio.to_thread(tools.write_file, deps, path, marked)
        return marked, hosting.read_blocks(marked, await asyncio.to_thread(tools.block_words, deps, path, coach))
    try:
        every = (await measured(None))[1]
        places = hosting.places_in(every)
        skeleton, blocks = await measured(hosting.numbers(places))
    except (ValueError, hosting.errors.DraftError) as e:
        raise writers.NotReady(f"the skeleton's words couldn't be measured: {e}") from None
    ids = list(dict.fromkeys(b.movement for b in blocks if b.movement))
    early = deps.content_job if deps.content_for == path else None   # started as the brief was saved (_start_stories)
    minutes = max(1, round(sum(b.seconds for b in blocks) / 60))
    about, feeds, tales = await asyncio.gather(
        asyncio.to_thread(tools.run, plain, ["movements", "--about", ",".join(ids)]),
        asyncio.to_thread(tools.run, plain, ["feeds"]),
        asyncio.wrap_future(early) if early is not None else
        _tales(deps, model, usage, path, search, minutes, max(len(places), 1), hosting.short_items(blocks, places)))
    tales = hosting.chosen(tales, places)
    stories = [one for one in tales if one.kind == "story"]
    if len(stories) < len(places):   # a place with no story to tell had the host make one up
        places = hosting.fewer(places, len(stories))
        skeleton, blocks = await measured(hosting.numbers(places))
    prompt, limits = hosting.host_page(deps.now, deps.asked, lambda name: writers._home_text(deps, name), brief, blocks, places, ids,
                                       about.output, feeds.output if feeds.code == 0 else "", tales,
                                       {e["id"]: e for e in planning.saved_menu(full).get("movements", [])})
    host = writers.block_model(deps, "host", model)
    try:
        hosted = await writers._ask(deps, "host", HOST, host, prompt, usage, THINKS, guide="blocks")
    except Exception as e:  # noqa: BLE001 - narrowed below
        if host is model or not writers.stands_in(e, host, model):
            raise
        other = next(m for m in writers.HOSTS.values() if m != writers.BLOCK_MODELS["host"])
        writers.logline(deps, "the host didn't answer: the other writer")
        hosted = await writers._ask(deps, "host", HOST, deps.model_for(other), prompt, usage, THINKS, guide="blocks")

    names = hosting._names(writers._menu_entries(writers.sections(brief).get("Safe menu", ""), ids))
    said = hosting.with_gaps(hosting.written(blocks, hosted.output.blocks, limits, stories), blocks, names)
    await judge.missed(deps, model, said, full)   # which of a story's sentences the build may take out, where it must
    check = await writers._lint(deps, plain, path, full, name, coach, writers.apply_edits(hosting.with_places(skeleton, set()), edits(said)),
                                blocks=True)   # its story marks out first: one left in a block with no words reads as unwritten
    text = writers._read(full)
    told = hosting.told_in(text, tales, hosted.output.used)   # one the host left out can still be told another day
    writers.keep_told(deps, path, told)
    if deps.pending_log and UNTOLD in deps.pending_log:   # code planned it: its topics are what was told
        topics = ", ".join(dict.fromkeys(t for t in (s.topic.partition(":")[0].strip(" -") for s in tales if s.number in told) if t))
        deps.pending_log = [topics or x if x == UNTOLD else x for x in deps.pending_log]
    note = (f"The writers' room wrote the words: the host told {len(told)} stories and short items and wrote {len(blocks)} blocks, and "
            + ("by the build's check it passes. " if check.startswith("clean") else "the build says what's left. ")
            + ("The site logs the stories told itself once the recording is made: no `content log` for them."
               if told else ""))
    return text, note


