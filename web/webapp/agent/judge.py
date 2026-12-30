"""Quick judgments on what the writers made, from a decision model through OpenRouter (POST /api/v1/decisions): typed
questions about a text, each answered with a number, in under a second for a small part of a cent. Code owns what is done
with an answer, and a judgment that doesn't come changes nothing: every caller goes on as it would have without one.

Off with HARMONICFITNESS_JUDGE=0, and with no OpenRouter key (a test's). The request goes only to a host that keeps nothing
and trains on nothing, as the writers' do (writers.PRIVATE)."""
import asyncio
import json
import os
import re
import time

from .. import costs, hosted
from . import writers
from .shared import mend

URL = "https://openrouter.ai/api/v1/decisions"
MODEL = "typesafe/jev-1.16"
TIMEOUT = 8   # seconds for one request: the writers wait on it, and do without it
ON = os.environ.get("HARMONICFITNESS_JUDGE", "").strip() != "0"

MISSED = ["Nothing is lost: an aside, a list, an extra detail or a repeat. The rest reads as if it was never there.",
          "Some color or interest is lost, but the listener still follows everything and learns how it came out.",
          "The listener is lost: a later 'he', 'she', 'it' or 'they' has nobody to point to, a later sentence depends on it, "
          "or they never learn how it came out."]


def ready(deps) -> bool:
    return bool(ON and (getattr(deps, "keys", None) or {}).get(hosted.KEY_VAR))


async def ask(deps, model, who: str, state, questions: dict) -> dict:
    """{question id: its number (a score, or the probability of yes)}; {} when it's off or doesn't answer. `model` is the
    turn's own, whose meter counts the charge."""
    if not (ready(deps) and questions):
        return {}
    key = deps.keys[hosted.KEY_VAR]
    import httpx
    began, usage, error = time.monotonic(), {}, None
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
            r = await client.post(URL, headers={"Authorization": f"Bearer {key}"},
                                  json={"model": MODEL, "state": state, "questions": questions,
                                        "provider": {**writers.PRIVATE, "zdr": True}})
        if r.status_code != 200:
            error = f"HTTP {r.status_code}"
            return {}
        body = r.json()
        usage = body.get("usage") or {}
        got = {k: a.get("score", a.get("noul")) for k, a in body["answers"].items() if k in questions}
        return {k: float(v) for k, v in got.items() if isinstance(v, (int, float))}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as e:   # its kind only: a service's words may echo the text
        error = type(e).__name__
        return {}
    finally:
        if isinstance(model, costs.Metered):
            model.decided(who, MODEL, time.monotonic() - began, usage, error)
        if error:
            writers.logline(deps, f"{who} not judged ({error})")


A_SET = re.compile(r"\bset \w+ of \w+\b|\b(?:last|final) set\b", re.IGNORECASE)


def stories_said(said: dict) -> list[list[str]]:
    """Each story as told in the blocks (hosting.Said, by number), its sentences in order as the build reads them: one ends
    where three blocks or more go by without it. A paragraph that announces a set is the coaching, put among a story's by
    mistake: a story loses nothing without it, and the listener their weight and reps, so it's never scored."""
    out, last = [], None
    for n, block in sorted(said.items()):
        told = [s for role, para in block if role == "story" and not A_SET.search(para)
                for s in mend.SENTENCES.split(mend.readable(para)) if s]
        if told:
            if last is None or n - last > 3:
                out.append([])
            out[-1] += told
            last = n
    return out


async def missed(deps, model, said: dict, path: str) -> None:
    """Each story sentence scored for how much it would be missed (0 to 2), kept beside the draft for the build, which takes
    a sentence out of a block that runs over (mend.trimmed). Without it the build goes by where a sentence stands, and
    the one taken was often the one naming who the rest was about (22 of 51 passages, against 8, 2026-12-30)."""
    async def one(told: list[str]) -> dict[str, float]:
        got = await ask(deps, model, "cuts", {"story_as_told": {f"s{n}": s for n, s in enumerate(told, 1)}}, {
            f"s{n}": {"type": "score", "criteria": MISSED, "instructions":
                      f"The story in `story_as_told` is heard once, in order. Sentence s{n} is taken out and every other "
                      f"sentence stays as it is. What does the listener lose?\nSentence s{n}: \"{s}\""}
            for n, s in enumerate(told, 1)})
        return {s: got[f"s{n}"] for n, s in enumerate(told, 1) if f"s{n}" in got}
    scores: dict[str, float] = {}
    for got in await asyncio.gather(*map(one, stories_said(said))):
        scores.update(got)
    full = mend.missed_path(path)
    try:
        if scores:
            with open(full, "w", encoding="utf-8") as f:
                json.dump(scores, f, ensure_ascii=False)
        elif os.path.exists(full):   # another script's, for this same draft
            os.remove(full)
    except OSError as e:
        writers.logline(deps, f"cuts not kept ({type(e).__name__})")


RETOLD = ["Facts in a row, an announcement, a process or a career in dates: nobody in it wants anything.",
          "Something happened, but it's flat: little in the way, or the end is what anyone would expect.",
          "A story: someone wants something, something stands in the way, and it comes out.",
          "A story they'd retell at dinner: someone to care about, real trouble, and an end or a detail nobody would guess."]
SURE = 0.6    # the least chance that a story is on what they asked to hear for it to go first
WHOLE = 0.5   # and that its title, material and ending are one happening's: under it, it's told only when nothing else is left


# a request naming their body or how it feels: no subject for a story, and it goes to nobody who needn't have it
HEALTH = re.compile(r"\b(?:ankles?|feet|foot|achilles|shins?|cal(?:f|ves)|knees?|hamstrings?|quads?|groin|hips?|glutes?|(?:lower|upper|my|the) "
                    r"back|spine|neck|ribs?|chest|heart|shoulders?|elbows?|wrists?|hands?|arms?|legs?|joints?|injur\w*|pain\w*|hurt\w*|"
                    r"ach(?:e|es|ing|y)|sore\w*|pinch\w*|surger\w*|pregnan\w*|doctor|physio\w*|rehab\w*|condition|medic\w*)\b", re.IGNORECASE)


def subjects(wants: list[str]) -> str:
    """What they asked to hear about, a line each, without any that touch on their health."""
    return "\n".join(w for w in wants if not HEALTH.search(w))


async def best(deps, model, tales: list, asked: str, flat: set[str]) -> list:
    """The researcher's stories, the best first, then its short items: the best on what they asked to hear leads, and one
    whose parts don't belong together goes last. Of 60 stories rated without knowing its score (2026-12-30), the three it
    chose of each five averaged 2.25 of 3, against 2.10 for the first three not called flat, and 2.31 at best. Those in
    `flat` go last, as they stand, where it doesn't answer. `asked` is subjects(), never their request itself, which often
    names an injury."""
    async def one(s) -> dict[str, float]:
        return await ask(deps, model, "stories", {**({"they_asked": asked} if asked else {}), "story": {
            "title": s.title, "what_happened": s.material, "ending": s.ending, "surprise": s.surprise}}, {
            "retell": {"type": "score", "criteria": RETOLD, "instructions": "A coach will tell `story` aloud to one listener "
                       "mid-workout, with nothing to look at. How good a story is it?"},
            **({"asked": {"type": "noul", "instructions": "Is `story` about a subject the listener names in `they_asked`? The "
                          "subject itself, not a neighbor of it.", "criteria": {
                              "true": "They named a subject to hear about, and this is about it",
                              "false": "They named no subject to hear about, or this is about something else"}}} if asked else {}),
            "whole": {"type": "noul", "instructions": "Do `story.title`, `story.what_happened` and `story.ending` all describe "
                      "the same happening?"}})
    told = [s for s in tales if s.kind == "story"]
    rest = [s for s in tales if s.kind != "story"]
    got = await asyncio.gather(*map(one, told))
    if not all("retell" in g for g in got):
        return sorted(told, key=lambda s: s.title in flat) + rest
    order = sorted(zip(told, got), key=lambda x: (x[1].get("whole", 1) < WHOLE, -x[1]["retell"]))
    first = next((x for x in order if x[1].get("asked", 0) > SURE and x[1].get("whole", 1) >= WHOLE), None)
    if first:
        order.remove(first)
        order.insert(0, first)
    return [s for s, _ in order] + rest


AGAIN = 0.7      # the least chance that two are the same for a story to be dropped
AT_ONCE = 16     # requests out together
AGAIN_WAIT = 12  # seconds for every pair: past it, the writers' own check does it


async def retold(deps, model, pairs: list[tuple[str, str]]) -> list[bool] | None:
    """Whether each new story is the told one beside it again (both as writers._print_line gives them), or None where any
    pair has no answer, which leaves them all to the small model's check. Of 96 clear pairs labelled before any score was
    seen (2026-12-30), it missed 1 of the 17 repeats and dropped none of the 79 new; the small model, asked three times,
    missed 2 to 4 and dropped up to 2."""
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(told: str, new: str) -> float | None:
        async with gate:
            return (await ask(deps, model, "same", {"told_before": told, "new": new}, {"same": {
                "type": "noul", "instructions": "The listener was told `told_before`. Is `new` the same happening, or the same "
                "point about the same thing, so that they would say 'you told me that one'?", "criteria": {
                    "true": "The same event, act or fact again, even in other words, under another title or from another angle",
                    "false": "Another happening, another game, show or part of a life, or another fact, even about the same "
                             "person, team, place or thing"}}})).get("same")
    if not (ready(deps) and pairs):
        return None
    try:
        got = await asyncio.wait_for(asyncio.gather(*(one(*p) for p in pairs)), AGAIN_WAIT)
    except TimeoutError:
        return None
    return None if None in got else [p >= AGAIN for p in got]
