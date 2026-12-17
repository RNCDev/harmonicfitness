"""The pantry (bench only, 2026-12-17: design B in .bench/designs-2026-12-17.md).

A listener's pieces are researched off the request path, into the engine's own stock (`research/reserve/`, the
sheets `content.read_piece` reads, each with a Good until), and a session's places are filled from it by code: no
model and no search on the request path when the stock covers them. `restock` writes cards; `pick` chooses them.

Every source makes the same card: a stock sheet. A feed, a search, the log or (later) a calendar is an adapter
that writes sheets; nothing downstream knows where a card came from. A timely card carries its source and a Good
until, and `pick` never tells one past it (`content.reserve` with today).
"""
import datetime
import os
import re
from dataclasses import replace

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from . import tools, writers

STOCK_DIR = "workouts/research/reserve"
SLUG = re.compile(r"[^a-z0-9]+")


class Card(writers.Told):
    good_until: str = Field(description="evergreen, or YYYY-MM-DD: the last day it's still true told as it stands "
                                        "(news: about a week after its date; an event: its night)")
    series: str = Field(default="", description="for a piece told across places (a serial's beats, a quiz and its "
                                                "answer, a myth and its check): a short name its parts share; else empty")
    part: int = Field(default=0, description="its part in that series, from 1, in the order told; 0 for none")


class Cards(BaseModel):
    stories: list[Card]


STOCKER = Agent(output_type=Cards, retries=2)


def slug(title: str) -> str:
    return SLUG.sub("-", title.lower()).strip("-")[:60] or "piece"


def sheet(card: Card, today: str) -> str:
    """A card as a stock sheet `content.read_piece` reads, its notes below the header."""
    until = card.good_until.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", until):
        until = "evergreen"
    return (f"# {card.title.strip()}\n\n- Topic: {card.topic.strip() or '-'}\n- Format: {card.format.strip()}\n"
            f"- Source: {card.source.strip()}\n- Added: {today}\n- Good until: {until}\n- Lands: {card.lands}\n"
            + (f"- Series: {card.series.strip()}\n- Part: {card.part}\n" if card.series.strip() and card.part else "")
            + "\n"
            f"{card.text.strip()}\n")


def write_cards(deps, cards: list[Card]) -> list[str]:
    """Each card into the stock, never over a sheet already there. The bench writes in its own copy of a home."""
    folder = os.path.join(deps.home, STOCK_DIR)
    os.makedirs(folder, exist_ok=True)
    out = []
    for c in cards:
        name = slug(c.title)
        path, i = os.path.join(folder, name + ".md"), 2
        while os.path.exists(path):
            path, i = os.path.join(folder, f"{name}-{i}.md"), i + 1
        with open(path, "w", encoding="utf-8") as f:
            f.write(sheet(c, deps.today))
        out.append(os.path.basename(path))
    return out


async def restock(deps, model, usage, count: int, search=()) -> list[str]:
    """One research request, off the request path, for `count` pieces for the coming sessions: the content plan's
    topics due, today's feeds sheet, what's on near them, never what's been told. Returns the sheets written."""
    plain = replace(deps, say=None)
    import asyncio
    plan, feeds, checked = await asyncio.gather(
        asyncio.to_thread(tools.run, plain, ["content", "plan", "--minutes", "30"]),
        asyncio.to_thread(tools.run, plain, ["feeds"]),
        asyncio.to_thread(writers.checked_told, plain, 30))
    titles = writers.ToldIndex([*writers.told_titles(plan.output), *checked], deps.today)
    never = "\n".join(f"- {t}" for t in dict.fromkeys(t for t, _ in titles.items))
    plan_text = re.sub(r"\n## (Restock|Stock).*?(?=\n## |\Z)", "", plan.output, flags=re.DOTALL).strip()
    prompt = (f"Now: {deps.now}.\n\n# Their profile\n\n{writers._home_text(deps, 'profile.md').strip()}\n\n"
              f"# What they like\n\n{writers._home_text(deps, 'content.md').strip()}\n\n# The content plan\n\n{plan_text}\n\n"
              f"# Today's feeds sheet\n\n{(feeds.output if feeds.code == 0 else '').strip() or 'none today'}\n\n"
              + (f"# Told before: never again\n\n{never}\n\n" if never else "")
              + f"# What to write\n\nThis isn't one session: it's their stock for the next few. Write {count} pieces, "
              "spread over the topics due and the formats the plan allows, a few told across places (a serial's "
              "beats, a quiz and its answer, numbered in order), the rest standing alone; each with notes enough for "
              f"about {writers.STORY_WORDS} words once told, marked steady or rest by where it suits, with its Good "
              "until (evergreen for what stays true; news about a week after its date; an event, its night). Lean "
              "on the feeds sheet first, which costs nothing; search the web at most "
              f"{writers.SEARCHES} times in all, for what's current near them and in their topics.")
    got = await writers._ask(deps, "research", STOCKER, model, prompt, usage, writers.LEVEL["research"],
                             capabilities=search)
    return write_cards(deps, got.output.stories)


def stocked(deps) -> list[dict]:
    """The stock's unused current pieces, as the engine lists them (`content plan --json`'s reserve), each with its
    notes and where it lands."""
    plain = replace(deps, say=None)
    import json
    got = tools.run(plain, ["content", "plan", "--minutes", "10", "--json"])
    if got.code != 0:
        return []
    out, plan = [], json.loads(got.output)
    deps.pantry_due = [d["topic"] for d in plan.get("due", [])]
    for p in plan.get("reserve", []):
        try:   # by its slug in the stock folder: the plan shows a path from where the engine ran
            text = writers._read(os.path.join(deps.home, STOCK_DIR, p["slug"] + ".md"))
        except OSError:
            continue
        body = text.split("\n\n", 2)[2] if text.count("\n\n") >= 2 else text
        field = lambda k, d="": (re.search(rf"^- {k}:\s*(.+)$", text, re.MULTILINE) or [None, d])[1].strip()
        body = re.sub(r"^- (Lands|Series|Part):.*\n?", "", body, flags=re.MULTILINE)
        part_no = field("Part", "0")
        out.append({**p, "text": body.strip(), "lands": field("Lands", "rest").lower(), "series": field("Series"),
                    "part": int(part_no) if part_no.isdigit() else 0})
    return out


SESSION_FORMATS = ("inside_the_move", "reflection", "your_progress")   # about today's session: never from the stock
PART = re.compile(r"\((?:part|beat)\s+(\d+)\)", re.IGNORECASE)


def part(p: dict) -> tuple[str, int]:
    """A piece told across places (a serial's beats, a quiz and its answer): (its source, its part), else (its
    path, 0). The restock numbers the parts in its titles and gives them one source."""
    if p.get("series") and p.get("part"):
        return p["series"].casefold(), p["part"]
    m = PART.search(p["title"])
    return (p.get("source") or p["path"], int(m.group(1))) if m else (p["path"], 0)


def pick(deps, spots: list[tuple[str, int]], due: list[str] | None = None) -> list[writers.Told]:
    """The session's pieces from the stock, by code: for each place in order (steady or rest), the oldest unused
    piece that suits it, taking turns across topics (never the same topic twice running where another is left),
    the topics due first. A piece told in parts goes only as its next part, a place or more after the one before,
    and a first part only where its last part still has a place to go. Fewer than the places when the stock runs
    short; the room researches the rest."""
    left = [p for p in stocked(deps) if p["format"] not in SESSION_FORMATS]
    due = due if due is not None else getattr(deps, "pantry_due", [])
    order = {t.casefold(): i for i, t in enumerate(due or [])}
    left.sort(key=lambda p: (order.get(p["topic"].casefold(), len(order)), part(p)[1]))
    parts: dict[str, int] = {}
    for p in left:
        g, k = part(p)
        if k:
            parts[g] = max(parts.get(g, 0), k)
    told_part: dict[str, tuple[int, int]] = {}   # source: (the last part told, at which place)
    out, last, used = [], None, {}
    for i, (kind, _) in enumerate(spots, 1):
        def ready(p):
            g, k = part(p)
            if not k:
                return True
            done, at = told_part.get(g, (0, -9))
            return k == done + 1 and i - at >= 2 and (k > 1 or len(spots) - i >= parts[g] - 1)
        can = [p for p in left if ready(p)]
        if not can:
            break
        due_next = [p for p in can if part(p)[1] > 1]   # a part waiting goes first, so it's never left hanging
        fits = [p for p in (due_next or can) if p["lands"] == kind] or due_next or can
        fresh = [p for p in fits if p["topic"] != last] or fits
        p = min(fresh, key=lambda q: used.get(q["topic"], 0))   # the topic told least so far, the due first
        used[p["topic"]] = used.get(p["topic"], 0) + 1
        left.remove(p)
        g, k = part(p)
        if k:
            told_part[g] = (k, i)
        last = p["topic"]
        out.append(writers.Told(number=i, topic=p["topic"], format=p["format"], title=p["title"],
                                source=p.get("source") or p["path"], text=p["text"], lands=kind))
        deps.pantry_used = getattr(deps, "pantry_used", {}) | {p["title"]: p["slug"]}
    return out
