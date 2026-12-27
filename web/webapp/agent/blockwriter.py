"""The writers' room for a block draft (docs/script-clock-design.md), which writers.write hands over by its header: code
runs the clock, the host only talks. The researcher writes notes for the skeleton's places as before; then one host
request, by knowledge/host.md, writes the whole session, each paragraph with its role; code puts the paragraphs into
the draft and the build checks it. A clean script is done. What stops the build goes back to the host once, those
blocks alone with the check's own words, and what is still wrong after that is handed on as any draft with issues is.
The check's warnings never cause a request."""
import asyncio
import itertools
import re
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from . import tools, writers


class HostLine(BaseModel):
    role: Literal["safety", "setup", "after", "cue", "story", "extra"] = Field(
        description="setup: the movement coming next. after: the set just done. story: from the block's story notes. "
                    "safety: the welcome's safety words. extra: said only if there's quiet to spare. cue: all other talk")
    text: str = Field(description="one paragraph as it is spoken, no tags")


class BlockTalk(BaseModel):
    number: int = Field(description="the block's number in the plan")
    lines: list[HostLine]


class Script(BaseModel):
    blocks: list[BlockTalk]


HOST = Agent(output_type=Script, retries=2)

# a block's second field, as tools/draft.py reads it (BLOCK_SPEC)
SPEC = re.compile(r"(?P<kind>talk|rest|work|change)"
                  r"(?: (?!(?:left|right|first|second)(?: |$))(?P<movement>(?=[^ =]*[a-z])[^ =]+))?"
                  r"(?: (?P<set>[1-9]\d*))?(?: (?P<side>left|right|first|second))?(?: reps=(?P<reps>[1-9]\d*))?")
# a skeleton's row in the build's report: "  3    45   55 to 72     0       72  Warm-up  (then a closing line of at
# most 12 words)", the closing line only where there's room for one, or one number for the most
ROOM = re.compile(r"^\s*(\d+)\s+\d+\s+(\d+)(?: to (\d+))?\s+\d+\s+\d+\s+\S"
                  r"(?:.*\(then a closing line of at most (\d+) words\))?", re.MULTILINE)
CUES = 18         # words a set keeps for its cues before a story, and about what a rest says of the set just done
LESSON = 30       # and the words a movement's first setup takes, and a later one's
AGAIN = 12
LONG_REST = 60    # seconds: a rest this long carries a story whatever is told beside it
STORY_MOST = 130  # words: past about a minute, a story leaves a long rest no talk of its own
PASSAGE = 50      # the most words in a paragraph, which is spoken in one go
SPARE = 0.6       # and past its words, this share of them again in a long talk or rest, for a coach who talks fast
BURSTS = 0.7      # a set whose fewest words are under this share of its most is hard: said in bursts, as a counted one is
BREATHS = 0.5     # and one with no fewest is breathing work, whose range leaves out its pauses: this share is plenty
# a sheet's sentences about the other side, for a movement today's menu allows on one side only
OTHER_SIDE = re.compile(r"\b(?:each|per|other|both|either|opposite) (?:side|arm|leg)s?\b|\bswitch|\bsides\b", re.IGNORECASE)
# what the plan was made from, not what it holds: a host shown these promises a finisher the session hasn't got
PLANNERS = re.compile(r"^- (?:Preferred format|Usual length|Time of day):.*\n?", re.MULTILINE)
SENTENCES = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Block:
    number: int
    kind: str       # talk, rest, work or change
    seconds: int
    label: str
    movement: str   # its id: the one a rest or change leads into, or a set's own
    set: int
    side: str
    reps: int
    story: bool     # the skeleton marks a place for one here
    least: int      # words to write, at the coach's pace
    most: int
    closing: int = 0   # and the most of one short last line over and above them, for a set's last seconds; 0 for none


def read_blocks(skeleton: str, report: str) -> list[Block]:
    """A block skeleton's blocks, with each one's room in words from the build's report of it."""
    room = {}
    for m in ROOM.finditer(report):
        least, most = (int(m.group(2)), int(m.group(3))) if m.group(3) else (0, int(m.group(2)))
        room[int(m.group(1))] = (least, most, int(m.group(4) or 0))
    out = []
    for n, (_, marker, seconds, body) in enumerate(writers.split(skeleton)[1], 1):
        spec, _, label = marker.partition("|")
        m = SPEC.fullmatch(" ".join(spec.split()))
        if not m or n not in room:
            raise writers.NotReady("the skeleton's word budgets couldn't be read; its lint said: " + report.strip()[:1500])
        out.append(Block(n, m["kind"], seconds, label.strip(), m["movement"] or "", int(m["set"] or 0), m["side"] or "",
                         int(m["reps"] or 0), bool(writers.PLACE.search("\n".join(body))), *room[n]))
    return out


def places(blocks: list[Block]) -> dict[int, int]:
    """The blocks that carry a story, and about how many words it runs to: the skeleton's places with room for one
    beside the block's own talk. A short rest between two that carry one is left to the coach, who has a set to react
    to and one to set up, so the stories don't run on wall to wall."""
    out = {}
    for b in blocks:
        own = CUES + (0 if b.kind == "work" else LESSON if b.set == 1 else AGAIN)
        words = min(b.most - own, STORY_MOST)
        if b.story and words >= writers.SMALLEST_STORY:
            out[b.number] = words
    for b in blocks:
        if b.kind == "rest" and b.seconds < LONG_REST and {b.number - 1, b.number, b.number + 1} <= set(out):
            del out[b.number]
    return out


def one_side(blocks: list[Block]) -> dict[str, str]:
    """The movements today's menu allows on one side only, and the side."""
    return {b.movement: b.side for b in blocks if b.kind == "work" and b.side in ("left", "right")}


def sheets(about: str, menu: str, sides: dict[str, str]) -> dict[str, str]:
    """Each planned movement's catalog sheet (`movements --about`) and its line on today's menu, by id."""
    found = {writers._plain(m.group(1)): m for m in writers.ABOUT_HEAD.finditer(about)}
    starts = sorted(m.start() for m in found.values()) + [len(about)]
    out = {}
    for entry in filter(None, map(writers.MENU_ENTRY.match, menu.split("\n"))):
        name, one = entry.group(1), entry.group(2)
        m = found.get(writers._plain(name))
        text = about[m.start():next(s for s in starts if s > m.start())].strip("\n") if m else f"  {name}"
        text += "\n    Menu: " + entry.string.split("): ", 1)[-1]
        if one in sides:
            text = "\n".join(" ".join(s for s in SENTENCES.split(ln) if not OTHER_SIDE.search(s)) if ln.startswith("    ")
                             else re.sub(r", one side at a time", "", ln) for ln in text.split("\n"))
            text += f"\n    Today: the {sides[one]} side only."
        out[one] = text
    return out


def _words(b: Block) -> str:
    """How much to write for a block, as the host is told it: near the most, but in hard work and breathing."""
    many = -(-b.most // PASSAGE)
    if b.kind == "work" and not b.least:
        said = f"about {round(b.most * BREATHS)} words, the rest in pauses"
    elif b.kind == "work" and (b.reps or b.least < BURSTS * b.most):
        said = f"{b.least} to {b.most} words, in short bursts"
    elif not b.least:
        said = f"up to {b.most} words"
    else:
        said = f"{b.least} words at the very least and nearer {b.most}, in {many} full paragraph{'s' if many > 1 else ''}"
        if b.kind != "work" and b.seconds >= LONG_REST:
            said += (f"; and on top of those words, {max(2, round(b.most * SPARE / PASSAGE))} `extra` paragraphs of forty "
                     "words among them, that could be left out unnoticed")
    return said + (f"; then a closing line of its own, {b.closing} words at most" if b.closing else "")


def _names(menu: str) -> dict[str, str]:
    return {m.group(2): m.group(1) for m in map(writers.MENU_ENTRY.match, menu.split("\n")) if m}


def plan(blocks: list[Block], names: dict, sheet: dict, room: dict[int, int], told: dict) -> str:
    """The whole session as the host reads it, a block at a time in the order it's heard."""
    sets = {}
    for b in blocks:
        sets[b.movement] = max(sets.get(b.movement, 0), b.set)
    shown: dict[str, int] = {}

    def which(b: Block, side: bool = True) -> str:
        said = f"{names.get(b.movement, b.movement)}, set {b.set} of {sets[b.movement]}"
        return said + (f", {b.side} side" if side and b.side else "")

    def lesson(movement: str, n: int) -> list[str]:
        if movement in shown or movement not in sheet:
            return [f"Its sheet is in block {shown[movement]}."] if movement in shown else []
        shown[movement] = n
        return ["Its sheet:\n" + sheet[movement]]
    again = "They've been taught it: bring something new."
    out = []
    for b in blocks:
        before = next((x for x in reversed(blocks[:b.number - 1]) if x.kind == "work"), None)
        after = next((x for x in blocks[b.number:] if x.kind == "work"), None)
        if b.kind == "change" or not b.most:
            out.append(f"## Block {b.number}. {b.label}, {b.seconds} seconds. Code's alone: write nothing for it.")
            continue
        part = [f"## Block {b.number}. {b.kind.capitalize()}, {b.seconds} seconds: {_words(b)}"]
        if b.kind == "work":
            part.append(f"The set: {which(b)}. In the plan: {b.label}."
                        + (f" Counted: {b.reps} reps at their own pace." if b.reps else ""))
            part += [again] if b.set > 1 and b.movement in shown else lesson(b.movement, b.number)
        else:
            first, last = b.number == 1, b.number == len(blocks)
            if first:
                part.append("The welcome. It holds the safety words.")
            elif last:
                part.append("The close.")
            elif b.kind == "talk":
                part.append(b.label + ".")
            if before and not first:
                part.append(f"Just done: {which(before, False)}.")
            if b.kind == "talk" and not last and b.label.startswith("Learn"):   # every move of the part, taught at once
                ahead = itertools.takewhile(lambda x: x.kind != "talk", blocks[b.number:])
                for one in dict.fromkeys(x.movement for x in ahead if x.movement):
                    part += lesson(one, b.number)
            elif after and not last:
                part.append(f"Next: {which(after)}" + (f" ({after.label})" if b.kind == "rest" else "") + ".")
                if b.kind == "rest":
                    part += [again] if after.set > 1 and b.movement in shown else lesson(b.movement, b.number)
        if b.number in told:
            s = told[b.number]
            part.append(f"Its story, {'after a cue to start them off, ' if b.kind == 'work' else ''}about {room[b.number]} "
                        f"of the words ({s.topic}; {s.format}):\n{s.text.strip()}")
        out.append("\n".join(part))
    return "\n\n".join(out)


BRACKETS = re.compile(r"\[(?!\s*pause\b)[^\]]*\]", re.IGNORECASE)


def written(blocks: list[Block], talk: list[BlockTalk], told: dict) -> tuple[list[writers.Edited], list[int]]:
    """The host's blocks as draft text, each run of paragraphs of one role in that role's tags; and the blocks where a
    story was told that nobody researched, taken out."""
    known, out, unasked = {b.number: b for b in blocks}, [], []
    for t in talk:
        b = known.get(t.number)
        if b is None or b.kind == "change" or not b.most:   # code's own block: anything said there is one line too many
            continue
        lines = []
        for line in t.lines:
            role = "cue" if line.role == "setup" and (b.kind == "work" or b.kind == "rest" and not b.movement) else line.role
            if role == "story" and b.number not in told:
                unasked.append(b.number)
                continue
            for para in re.split(r"\n\s*\n", BRACKETS.sub(" ", line.text)):
                para = " ".join(ln for ln in para.split("\n") if not ln.lstrip().startswith("@@"))
                if re.search(r"\w", para):
                    lines.append((role, " ".join(para.split())))
        parts = []
        for role, run in itertools.groupby(lines, key=lambda x: x[0]):
            text = "\n\n".join(para for _, para in run)
            parts.append(text if role == "cue" else f"[{role}]\n{text}\n[/{role}]")
        out.append(writers.Edited(number=b.number, text="\n\n".join(parts)))
    return out, sorted(set(unasked))


ROW = re.compile(r"^\s*(\d+)\s+\d+\s+\d+(?: to \d+)?\s+\d+")
HEAD = re.compile(r"^\s*#\s+secs\s")   # and the table's header
MENU_LINE = re.compile(r'\(line (\d+)\)')
NAMED = re.compile(r'the script names "([^"]+)"')


def stops(check: str, text: str, blocks: list[Block]) -> dict[int, list[str]]:
    """What stops the build, by block, in the check's own words: each row's issues, the menu check's, and any block
    left without words. Its warnings and notes aren't among them."""
    found: dict[int, list[str]] = {}
    if check.startswith("clean"):
        return found
    segs = writers.split(text)[1]
    starts = [i for i, line in enumerate(text.split("\n"), 1) if writers.SEGMENT.match(line)]
    row, reading = 0, True   # the table of blocks and the menu check: what else a report holds is notes
    for line in check.split("\n"):
        if line.strip() and not line.startswith(" "):
            row, reading = 0, line.startswith("Menu check")
        reading = reading or bool(HEAD.match(line))
        if not reading:
            continue
        m = ROW.match(line)
        if m:
            row = int(m.group(1))
            continue
        said = line.strip()
        if not line.startswith("  ") or said.startswith("warning:"):
            continue
        at, named = MENU_LINE.search(said), NAMED.search(said)
        if at:
            where = [sum(1 for s in starts if s <= int(at.group(1)))]
        elif named:
            where = [n for n, seg in enumerate(segs, 1) if named.group(1).lower() in "\n".join(seg[3]).lower()]
        else:
            where = [row]
        for n in where:
            if 1 <= n <= len(segs):
                found.setdefault(n, []).append(re.sub(r"^line \d+: ", "", said))
    for b, seg in zip(blocks, segs):
        if b.kind != "change" and b.least and not tools._words("\n".join(seg[3])):
            found.setdefault(b.number, []).append("no words yet")
    return found


def fix_prompt(wrong: dict[int, list[str]], text: str, blocks: list[Block]) -> str:
    """The one fix: the blocks that stop the build, the check's words for each, and each as it stands."""
    segs, known = writers.split(text)[1], {b.number: b for b in blocks}
    parts = []
    for n, said in sorted(wrong.items()):
        b = known[n]
        parts.append(f"## Block {n}: {_words(b)}\nThe check says:\n" + "\n".join(f"- {x}" for x in said)
                     + "\nAs it stands:\n" + ("\n".join(segs[n - 1][3]).strip() or "(nothing)"))
    return ("The build stops on these blocks; the rest of the script passed. Write each of them again, whole, putting "
            "right what the check says and keeping the rest of it as it is, its story's facts included. Return only "
            "these blocks.\n\n" + "\n\n".join(parts))


async def write(deps, model, usage, path: str, search=(), name: str | None = None,
                coach: str | None = None) -> tuple[str, str]:
    """writers.write for a block skeleton: (the draft, a note for the agent)."""
    full, rel = tools._mine(deps, path)
    if full is None:
        raise writers.NotReady(rel)
    skeleton = writers._read(full)
    plain = replace(deps, say=None)
    name, coach = name or tools.build_name(path), coach or deps.brief_coach
    if not (name and coach):
        raise writers.NotReady("build the skeleton first (write_file with build_name and coach): its word budgets come next")
    report = deps.reports.get(path)
    if report is None:
        linted = await asyncio.to_thread(tools.run, plain, ["build", path, name, "--coach", coach, "--lint-only"])
        report = linted.output + "\n" + linted.error
    blocks = read_blocks(skeleton, report)
    try:
        brief = writers._read(full[:-len(".draft.txt")] + ".brief.md")
    except OSError:
        raise writers.NotReady("no brief beside this draft: run brief with --save for it first") from None
    ids = list(dict.fromkeys(b.movement for b in blocks if b.movement))
    room = places(blocks)
    deps.places = len(room)   # as writers.write: the research needs no more new stories than these
    spots = {n: (blocks[n - 1].most - w, w) for n, w in room.items()}
    steady = {n for n in room if blocks[n - 1].kind == "work"}
    wanted = [("steady" if n in steady else "rest", room[n]) for n in sorted(room)] if deps.lean else None
    about, feeds = await asyncio.gather(asyncio.to_thread(tools.run, plain, ["movements", "--about", ",".join(ids)]),
                                        asyncio.to_thread(tools.run, plain, ["feeds"]))
    weather = writers._section(feeds.output if feeds.code == 0 else "", "Weather") or "not known"
    stories = await writers.placed_stories(deps, model, usage, path, search, writers.split(skeleton)[1], spots,
                                           wanted) if room else []
    told = writers.place(stories, spots, steady, in_order=wanted is not None)

    menu = writers._menu_entries(writers.sections(brief).get("Safe menu", ""), ids)
    loads = re.search(r"^- Loads on hand: [^\n]*", brief, re.MULTILINE)
    likes = writers._home_text(deps, "content.md")
    prompt = "\n\n".join(filter(None, (
        f"Now: {deps.now}.",
        brief.split("\n", 1)[0].lstrip("# ").strip() + ".",
        PLANNERS.sub("", writers._section(brief, "The listener")),
        writers._section(brief, "Today in the week"),
        "\n\n".join(filter(None, (writers._section(likes, head) for head in ("Topics", "Taste")))),
        writers.never_said(deps).strip(),
        writers._section(brief, "Today's limits"),
        f"## The weather\n{weather}",
        "## Their kit (nothing else is there)\n" + (loads.group(0) + "\n" if loads else "")
        + writers._section(writers.coach_brief(brief, ids), "Equipment notes").partition("\n")[2],
        "# The session, in the order it's heard\n\n"
        + plan(blocks, _names(menu), sheets(about.output, menu, one_side(blocks)), room, told),
        "Write the whole session as one conversation, and return every block that has words, by its number.")))
    hosted = await writers._ask(deps, "host", HOST, model, prompt, usage, writers.LEVEL["host"], guide="blocks")
    edits, unasked = written(blocks, hosted.output.blocks, told)
    if unasked:
        writers.logline(deps, f"host told {len(unasked)} stories nobody researched: taken out")
    check = await writers._lint(deps, plain, path, full, name, coach, writers.apply_edits(skeleton, edits), blocks=True)
    text = writers._read(full)
    wrong = stops(check, text, blocks)
    if wrong:
        writers.logline(deps, f"host asked to fix {len(wrong)} of {len(blocks)} blocks")
        fixed = await writers._ask(deps, "host", HOST, model, fix_prompt(wrong, text, blocks), usage,
                                   writers.TOP_UP_LEVEL, history=hosted.all_messages(), label="host fix", guide="blocks")
        edits, _ = written(blocks, [t for t in fixed.output.blocks if t.number in wrong], told)
        check = await writers._lint(deps, plain, path, full, name, coach, writers.apply_edits(text, edits), blocks=True)
        text = writers._read(full)
    writers.keep_told(deps, path, told)
    left = len(stops(check, text, blocks))
    ended = (f"{left} block{'s' if left > 1 else ''} still stop{'' if left > 1 else 's'} it. " if left else
             "it passes. " if check.startswith("clean") else "the build says what's left. ")
    note = (f"The writers' room wrote the words: the host told {len(told)} stories and wrote {len(blocks)} blocks, and "
            + (f"wrote again the {len(wrong)} the build's check stopped on: {ended}" if wrong else f"by the build's check, {ended}")
            + ("The site logs the stories told itself once the recording is made: no `content log` for them."
               if told else ""))
    return text, note
