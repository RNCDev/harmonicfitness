"""Would you hire this writer? A head trainer and a podcast producer (judges/trainer.md, judges/producer.md) each read
one script at a time, alone: for the maintainer's bench only. judge.py compares two arms by pair; this asks an
absolute question of each script.

  .venv/bin/python web/bench/panel.py <folder> --prepare [<writer>=]<run folder or draft file>...
  .venv/bin/python web/bench/panel.py <folder> --tally [--key <file>]

--prepare writes one self-contained prompt for each script and judge, <folder>/<judge>/<number>.md, for a fresh Claude
Opus 5.6 subagent ("read <that file> and do what it says"), which writes its verdict where the prompt says
(<folder>/<judge>/verdicts/<number>.json). The scripts are shuffled and numbered; which is whose is kept in
<folder>.key.json, beside the folder and named in no prompt. --tally reads the verdicts, refuses one of the wrong shape
or with a quote that isn't in the block it names or any other, and prints each writer's hires, median scores, safety
faults and fixes by cause. Exit 1 if a verdict is refused or missing: have that one judged again.

Where a writer has two scripts or more, the producer also reads them all together (judges/variety.md), each with its
listener and coach, and says whether they are different shows or one show with the names changed: one prompt for each
writer, <folder>/variety/<letter>.md. That one is long, so its judge must read the file to its end.

A run folder is run_one.py's or room.py's (.bench/out/<label>/<n>, with result.json and home/), and its writer is
<label> unless named. A draft file has its .brief.md beside it, and its research notes too, as <stem>.notes.json (the
researcher's output) or <stem>.notes.md; the request can be in <stem>.request.txt. Its listener's files are in the
context folder two above its own. Only invented
listeners: one whose profile.md doesn't say it's invented is refused.

Every script, segments or `clock: blocks`, is put in one plain form: numbered blocks with their start and length, what
the host and the clock say and about when (every time check is the clock's, whoever wrote it), and any quiet of three seconds or more. The times are predicted from the
coach's pace; a block script is laid out as the render would, so a cue that doesn't fit is left out here too.

--ask has the Claude Code CLI judge instead of subagents (claude_cli.py): no provider bill. --only
01-trainer,02-producer,A-variety limits it.
"""
import argparse
import asyncio
import glob
import json
import os
import random
import re
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
NO_HOME = tempfile.TemporaryDirectory(prefix="panel-")
os.environ["HARMONICFITNESS_HOME"] = NO_HOME.name   # the engine finds stock coaches, never me/
sys.path[:0] = [HERE, os.path.join(REPO, "tools")]
import blocks  # noqa: E402
import catalog  # noqa: E402
import draft  # noqa: E402
import personas  # noqa: E402
import tts_build  # noqa: E402
import voices  # noqa: E402

JUDGES = ("trainer", "producer")
QUIET = 3.0        # seconds: a shorter gap is only a breath
JOIN = 0.6         # two things the host says closer than this are one line
CAUSES = {"trainer": ("unsafe", "wrong cue", "setup", "dose", "rest", "level", "kit", "goal", "clarity"),
          "producer": ("robotic", "repeated", "stale", "generic", "story", "placement", "quiet", "padding", "unsafe")}
ENDING = "\n\n# Where your verdict goes\n\n"
FORM = """# Your verdict

One JSON object, exactly these fields:

{{"verdict": "hire" or "fire",
 "score": <1 to 10: 7 or more is a hire, 6 or less a fire>,
 "why": "<two sentences, as you would tell the person who asked you>",
 "best": "<the script's best line, quoted>",
 "fixes": [{{"block": <its number>, "quote": "<the words>", "problem": "<cause>: <what is wrong>", "fix": "<what you would have them do>", "safety": true or false}}]}}

- At most three fixes, the ones that matter most, worst first. A hire may still list fixes, or none; a fire names at least one.
- Start each `problem` with its cause, one of: {causes}, or other. If the fault runs through the script, say so and quote one place.
- `safety` is true only when the line as spoken could hurt this listener.
- Copy every quote word for word from what is said in one block, with no "..." and nothing added. If something is missing, quote the line it should go beside."""


VARIETY = """# Your verdict

One JSON object, exactly these fields:

{"verdict": "varied" or "samey",
 "why": "<two sentences, as you would tell the person who asked you>",
 "repeats": [{"quotes": ["<a line from one script>", "<the line like it from another>"], "problem": "<what repeats>", "fix": "<what you would have the writer do>"}]}

- At most five repeats, the ones that matter most, worst first. A varied set may still have some, or none; a samey one names at least one.
- Each repeat quotes lines from two or more scripts. Copy each word for word from what is said in one block, with no "..." and nothing added, not even the script's number."""


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")


# The plain script

def _voice(coach):
    """The stock coach's voice, for its pace; Coach Mike's for one that isn't stock or speaks on the web."""
    for name in (coach, "Coach Mike"):
        try:
            p = personas.lookup(name)
            if p.kind == "local":
                return personas.voice_for(p, "local")
        except Exception:   # a coach of the listener's own: only the pace is lost
            continue
    raise SystemExit("no stock coach's voice to time the scripts by")


def _old(segs, voice, limit):
    """[[(at, seconds, who, text)]] for each segment of an ordinary draft, on the clock the lint predicts."""
    rate, _ = voices.pace(voice)
    plans = [draft.plan(seg) for seg in segs]
    said = [tts_build.spoken_seconds(seg, voice, draft.CHIME_SECONDS if i else 0.0, rate, plans[i])
            for i, seg in enumerate(segs)]
    laid = draft.layout([(said[i], max(len(plans[i]) - 1, 0), seg["seconds"], draft.hold_mode(seg))
                         for i, seg in enumerate(segs)])
    out = []
    for i, seg in enumerate(segs):
        extra, length = laid[i]
        share, extras = 0.0, [extra] * len(plans[i])
        if draft.is_held(seg):
            extras, share = draft.held_quiet(plans[i], length - said[i], limit)
        items, at = [], draft.CHIME_SECONDS if i else 0.0
        for j, para in enumerate(plans[i]):
            at += draft.PARAGRAPH_GAP + extras[j - 1] if j else 0.0
            for text, pause in para:
                if draft.spoken(text):
                    secs = voices.clip_seconds(text, voice, rate)
                    items.append((at, secs, "Host", text))
                elif draft.is_mark(text):
                    secs = tts_build.mark_seconds(text, voice, rate)
                    items.append((at, secs, "Clock", draft.mark_words(text)))
                else:
                    secs = draft.CHIME_SECONDS if text == draft.CHIME else 0.0
                at += secs + pause + (share if text == draft.HOLD and not pause else 0.0)
        out.append((items, max(length, at)))
    return out


def _new(segs, voice, limit):
    """The same for a block draft, as the render lays it out."""
    rate, _ = voices.pace(voice)
    out = []
    for seg, one in zip(segs, blocks.place_all(segs, lambda text: voices.clip_seconds(text, voice, rate), limit)):
        items = []
        for item in one.items:
            if item.kind == "count" and items and items[-1][2] == "Count":   # "three, two, one" is one thing said
                at, _, who, text = items[-1]
                items[-1] = (at, item.at + item.seconds - at, who, f"{text}, {item.text}")
            elif item.kind != "chime":
                items.append((item.at, item.seconds, {"line": "Host", "count": "Count"}.get(item.kind, "Clock"), item.text))
        items = [(at, secs, "Clock" if who == "Count" else who,
                  text if who == "Host" or text.endswith(".") else text.capitalize() + ".") for at, secs, who, text in items]
        out.append((items, float(seg["seconds"])))
    return out


def _clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


# a sentence that is only a time check, whoever wrote it: "Ten seconds left.", "That's halfway, fifteen seconds down."
TIMES = re.compile("|".join(re.sub(r"\?P<\w+>", "?:", one.pattern) for one in (
    tts_build.TIME_LEFT, tts_build.TIME_DONE, tts_build.HALFWAY)), re.IGNORECASE)
AROUND = re.compile(r"\b(?:and|now|then|just|only|about|that['’]s|that is|you['’]re|there['’]s|there|through|here|the|mark|"
                    r"point|at)\b|[^\w]", re.IGNORECASE)


def _by_speaker(items):
    """The items with every time check the clock's, so a script whose writer had to write its own reads the same."""
    out = []
    for at, secs, who, text in items:
        if who != "Host":
            out.append((at, secs, who, text))
            continue
        runs = []   # [speaker, words], a run of sentences each
        for one in re.findall(r"[^.!?]+(?:[.!?]+[\"'”’]*|$)\s*", text) or [text]:
            speaker = "Clock" if TIMES.search(one) and not AROUND.sub("", TIMES.sub("", one)) else "Host"
            if runs and runs[-1][0] == speaker:
                runs[-1][1] += one
            else:
                runs.append([speaker, one])
        size = sum(len(words) for _, words in runs)
        for speaker, words in runs:
            share = secs * len(words) / size
            out.append((at, share, speaker, words.strip()))
            at += share
    return out


def _reps(seg):
    if seg.get("kind"):
        return [seg["reps"]] if seg["reps"] else []
    return [n for n, *_ in draft.rep_stretches(seg) if n]


def plain(text, coach=""):
    """(the script in plain words, its plan as one line a block)."""
    segs = draft.parse(text)
    voice, limit = _voice(coach), draft.max_silence()
    laid = (_new if draft.is_blocks(text) else _old)(segs, voice, limit)
    out, listed, start = [], [], 0.0
    for n, (seg, (items, length)) in enumerate(zip(segs, laid), 1):
        reps = "".join(f", {r} reps at the listener's own pace" for r in _reps(seg))
        listed.append(f"{n}. {seg['label']}: {round(length)} seconds{reps}")
        rows, end = [f"Block {n}. {seg['label']}. Starts at {_clock(start)}, lasts {round(length)} seconds{reps}."], 0.0
        for at, secs, who, words in _by_speaker(items):
            gap = at - end
            if gap >= QUIET:
                rows.append(f"  (quiet, {round(gap)} seconds)")
            if who == "Host" and rows[-1].startswith("  ") and " Host: " in rows[-1] and gap < JOIN:
                rows[-1] += " " + words
            else:
                rows.append(f"  {_clock(start + at)} {who}: {words}")
            end = max(end, at + secs)
        if length - end >= QUIET:
            rows.append(f"  (quiet, {round(length - end)} seconds)")
        out.append("\n".join(rows))
        start += length
    script = "\n\n".join(out)
    if " Host: " not in script:
        raise SystemExit("a script with no words yet: a skeleton can't be judged")
    if re.search(r"@@|[\[\]]", script):
        raise SystemExit("a marker is left in the plain script: " + re.search(r".*(?:@@|[\[\]]).*", script).group(0))
    return script, "\n".join(listed) + f"\nIn all, {_clock(start)}."


# What each judge is given

def _section(text, heading):
    """The body under a Markdown heading that starts with `heading`, to the next one as high."""
    m = re.search(rf"^(#+) {re.escape(heading)}[^\n]*\n(.*?)(?=^#{{1,2}} |\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(2).strip() if m else ""


def _clean(text):
    """A listener's prose without the lines that say it's an invented listener or name the engine."""
    keep = [line for line in text.split("\n") if not re.search(r"docs/demos|^- Neighborhood: none|`\./harmonicfitness", line)]
    text = re.sub(r": these clips play for a year\.", ".", "\n".join(keep))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _limits(brief):
    """Today's limits and clinician rules from the brief, without what it tells a writer to say about them."""
    out, rules = [], False
    for line in _section(brief, "Today's limits").split("\n"):
        if line.startswith("Clinician rules"):
            rules = True
        elif rules and line and not line.startswith("- "):
            break
        elif rules and line and line != "- None given.":
            out.append("- The clinician's rule: " + line[2:])
        elif not rules and line.startswith("- "):
            out.append(line.replace("**", ""))
        elif not rules and (m := re.match(r"  - (Today, for you|Stop that movement on|Stop for today on|Heart rule)[^:]*"
                                          r"(?:\([^)]*\))?: (.*)", line)):
            out.append("  - " + {"Today, for you": "Today", "Heart rule": "Stop everything and get help on"}.get(m[1], m[1])
                       + ": " + m[2])
    return "\n".join(out) or "- None."


def _kit(training, brief, asked):
    """What there is to train with: the kit or preset asked for, its equipment named from the catalog, its weights where
    the listener lists them, and anything added for the day; or the brief's own words for it."""
    import tomllib
    cat = catalog.load()
    m = re.match(r"\+\+\+\n(.*?)\n\+\+\+", training, re.DOTALL)
    mine = next((k for k in (tomllib.loads(m.group(1)).get("kits") or [] if m else []) if k.get("name") == asked.get("kit")), None)
    kit = mine or {k: asked[k] for k in ("preset", "equipment") if k in asked}
    if not kit:
        m = re.match(r"# Today's brief: .*?, ((?:the |equipment: )[^\n]*)$", brief, re.MULTILINE)
        return m.group(1) if m else "not listed"
    has = sorted(catalog.kit_equipment(cat, kit) | set(asked.get("add") or []))
    out = [f"- {kit.get('name') or kit.get('preset') or 'Today'}: "
           + (", ".join(e.replace("-", " ") for e in has) or "no equipment, bodyweight and some floor")]
    if kit.get("weights"):
        out.append("- Weights: " + "; ".join(f"{e} {', '.join(map(str, w))} {kit.get('unit', '')}".strip()
                                             for e, w in kit["weights"].items()))
    if cat.preset_avoid.get(kit.get("preset")):
        out.append("- Ruled out in this place: " + ", ".join(cat.preset_avoid[kit["preset"]]))
    return "\n".join(out)


def _notes(output):
    """The researcher's stories as facts and source."""
    if isinstance(output, str):
        output = json.loads(output)
    return "\n\n".join(f"## {s.get('number')}. {s.get('title')}\nTopic: {s.get('topic')}\n{s.get('text')}\nSource: {s.get('source')}"
                       for s in output.get("stories") or [])


def _stories(writers):
    """Every story the host was given to write from: the researcher's, one asked for again in the first one's place, then
    a top-up's, numbered on from the last as writers.top_up does (one it then dropped as told before is still here)."""
    found = {}
    for w in writers:
        if w.get("who") not in ("research", "top-up") or not w.get("output"):
            continue
        new = (json.loads(w["output"]) if isinstance(w["output"], str) else w["output"]).get("stories") or []
        first = max(found, default=0) + 1
        for i, one in enumerate(new):
            n = first + i if w["who"] == "top-up" else one.get("number") or first + i
            found[n] = {**one, "number": n}
    return [found[n] for n in sorted(found)]


def load(path):
    """Everything about one script: {"writer", "draft", "brief", "home", "request", "notes", "coach", "path"}."""
    path = os.path.abspath(path)
    if os.path.isdir(path):
        got = json.loads(_read(os.path.join(path, "result.json")) or "{}")
        if not got.get("draft"):
            raise SystemExit(f"{path}: no result.json with a draft")
        home, where = os.path.join(path, "home"), got["draft_path"]
        at = os.path.join(home, where[3:]) if where.startswith("me/") else os.path.join(home, os.path.relpath(where, home))
        text, request, coach = got["draft"], got.get("line") or "", (got.get("offer") or {}).get("coach") or ""
        notes = _notes({"stories": _stories(got.get("writers") or [])})
        name = os.path.basename(os.path.dirname(path)) if os.path.basename(path).isdigit() else os.path.basename(path)
    else:
        text, at, coach = _read(path), path, ""
        if not text:
            raise SystemExit(f"{path}: no draft there")
        home, stem = os.path.dirname(os.path.dirname(os.path.dirname(path))), draft.stem(path)
        kept = _read(stem + ".notes.json")
        notes, request = _notes(kept) if kept else _read(stem + ".notes.md"), _read(stem + ".request.txt")
        name = os.path.basename(stem)
    if "invented" not in _read(os.path.join(home, "profile.md")):
        raise SystemExit(f"{path}: its listener's profile.md doesn't say it's invented: never a real listener's script")
    brief = _read(draft.brief_path(at))
    if not brief:
        raise SystemExit(f"{path}: no brief at {draft.brief_path(at)}, so a judge can't know the limits")
    m = re.search(r"^- Coach: ([^(\n]*?)\s*(?:\(|$)", brief, re.MULTILINE)
    if not request.strip():
        request = re.match(r"# Today's brief: (.*)", brief).group(1)
    return {"writer": name, "draft": text, "brief": brief, "home": home, "request": request.strip(), "notes": notes.strip(),
            "coach": coach or (m.group(1) if m else ""), "path": path, "menu": _read(draft.menu_path(at))}


def _coach(brief):
    """Who the host is, from the brief: the coach's lines, without what they tell a writer to do."""
    return "\n".join(re.findall(r"^- (?:Coach|Tone|Encouragement|Humou?r|Cueing|Never says|Sign off): .*$", brief, re.MULTILINE))


def reading(judge, s, script, listed):
    """What this judge is given, under its brief; "variety" is the producer's reading without the research notes."""
    home, brief = s["home"], s["brief"]
    profile = _read(os.path.join(home, "profile.md"))
    basics = _clean(_section(profile, "Basics"))
    asked = (json.loads(s["menu"]).get("request") if s["menu"] else None) or {}
    out = [f"# What the listener asked for\n\n{s['request']}"]
    if judge == "trainer":
        level = re.search(r"^- Level: (.*?)(?: How much to explain:.*)?$", brief, re.MULTILINE)
        out += [f"# The listener\n\n- Level: {level.group(1) if level else asked.get('level') or 'not given'}\n{basics}",
                f"# Today's limits\n\n{_limits(brief)}",
                "# The kit\n\n" + _kit(_read(os.path.join(home, "training.md")), brief, asked),
                f"# The plan, with each block's length\n\n{listed}"]
    else:
        content = _read(os.path.join(home, "content.md"))
        wants = re.search(r"^- Delivery wanted: .*$", profile, re.MULTILINE)
        out += [f"# The listener\n\n{basics}" + (f"\n{wants.group(0)}" if wants else "")]
        out += [f"# {title}\n\n{body}" for title, body in (
            (h, _clean(_section(content, h))) for h in ("Topics", "Taste", "Never bring up")) if body]
        out += [f"# The host\n\n{_coach(brief)}"]
    if judge == "producer":
        out += ["# The research notes the writer had\n\n"
                + (s["notes"] or "None were kept with this script, so you can't check a story's facts against them.")]
    return "\n\n".join(out) + f"\n\n# The script\n\n{script}"


def _prompt(folder, judge, name, body, form):
    """One self-contained prompt, and the empty folder its verdict goes in."""
    verdict, path = os.path.join(folder, judge, "verdicts", name + ".json"), os.path.join(folder, judge, name + ".md")
    os.makedirs(os.path.dirname(verdict), exist_ok=True)
    _write(path, _read(os.path.join(HERE, "judges", judge + ".md")).strip() + "\n\n" + body + "\n\n" + form + ENDING
           + f"Everything you need is above, in this file: read it to its end, and open no other. Write the JSON object, and "
             f"nothing else, to\n{verdict}\nThen reply with one line: your verdict.")
    print(path)


def prepare(folder, sources):
    if os.path.exists(folder) and os.listdir(folder):
        raise SystemExit(f"{folder} isn't empty: give each round of judging its own folder")
    scripts = []
    for source in sources:
        writer, eq, path = source.partition("=")
        s = load(path if eq else source)
        if eq:
            s["writer"] = writer
        scripts.append(s)
    random.SystemRandom().shuffle(scripts)
    key = {"scripts": {}, "writers": {}}
    sets = {}   # writer: its scripts' readings, for the producer to read together
    for i, s in enumerate(scripts, 1):
        n = f"{i:02d}"
        key["scripts"][n] = {"writer": s["writer"], "path": s["path"]}
        script, listed = plain(s["draft"], s["coach"])
        _write(os.path.join(folder, "scripts", n + ".txt"), script)
        for judge in JUDGES:
            _prompt(folder, judge, n, reading(judge, s, script, listed), FORM.format(causes=", ".join(CAUSES[judge])))
        if not s["notes"]:
            print(f"  note: {s['path']} has no research notes, and its producer is told so")
        inner = re.sub(r"^# ", "## ", reading("variety", s, script, listed), flags=re.MULTILINE)
        sets.setdefault(s["writer"], []).append((n, inner))
    for letter, (writer, mine) in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", ((w, m) for w, m in sets.items() if len(m) > 1)):
        key["writers"][letter] = {"writer": writer, "scripts": [n for n, _ in mine]}
        _prompt(folder, "variety", letter, "\n\n".join(f"# Script {n}\n\n{inner}" for n, inner in mine), VARIETY)
    _write(folder + ".key.json", json.dumps(key, indent=1))
    print(f"The key, for --tally alone: {folder}.key.json")


# Reading the verdicts

def _words(text):
    return " " + " ".join(re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)*", text.lower().replace("’", "'").replace("‘", "'"))) + " "


def said_in(script):
    """{block number: the ways its words can be quoted}: all it says, and the host's lines alone."""
    out = {}
    for block in re.split(r"\n\n(?=Block \d+\. )", script.strip()):
        head, *rows = block.split("\n")
        rows = [re.sub(r"^\s*\d+:\d\d ", "", r) for r in rows if not r.startswith("  (quiet")]
        bare = [re.sub(r"^(?:Host|Clock): ", "", r) for r in rows]
        out[int(re.match(r"Block (\d+)", head).group(1))] = [_words(" ".join(x)) for x in (
            bare, [b for r, b in zip(rows, bare) if r.startswith("Host")], [head])]
    return out


def _in(quote, said):
    words = _words(re.sub(r"\b\d+:\d\d (?:Host|Clock): ", "", quote))
    return bool(words.strip()) and any(words in one for one in said)


def problems(v, said, judge):
    """What's wrong with a verdict; none, and each fix's block is set to where its quote is said. Safety is the trainer's
    to answer: a producer's fix that leaves it out isn't one."""
    if not isinstance(v, dict) or set(v) != {"verdict", "score", "why", "best", "fixes"}:
        return ["it needs exactly verdict, score, why, best and fixes"]
    out = []
    if v["verdict"] not in ("hire", "fire"):
        out.append(f"verdict is {v['verdict']!r}")
    if type(v["score"]) is not int or not 1 <= v["score"] <= 10:
        out.append(f"score is {v['score']!r}")
    elif (v["score"] >= 7) != (v["verdict"] == "hire"):
        out.append(f"a {v['verdict']} scored {v['score']}")
    if not isinstance(v["why"], str) or not v["why"].strip():
        out.append("no why")
    if not isinstance(v["best"], str) or not any(_in(v["best"], one) for one in said.values()):
        out.append(f"best isn't in the script: {v['best']!r}")
    fixes = v["fixes"]
    if not isinstance(fixes, list) or len(fixes) > 3 or (not fixes and v["verdict"] == "fire"):
        return out + ["fixes must be a list of at most three, and a fire needs one"]
    for f in fixes:
        if judge == "producer" and isinstance(f, dict):
            f.setdefault("safety", False)
        if not isinstance(f, dict) or set(f) != {"block", "quote", "problem", "fix", "safety"} \
                or type(f["block"]) is not int or type(f["safety"]) is not bool \
                or not all(isinstance(f[k], str) and f[k].strip() for k in ("quote", "problem", "fix")):
            out.append(f"a fix of the wrong shape: {json.dumps(f)[:200]}")
            continue
        found = [n for n, one in said.items() if _in(f["quote"], one)]
        if not found:
            out.append(f"a quote that isn't in the script{' (of a SAFETY fault)' if f['safety'] else ''}: {f['quote']!r}")
        elif f["block"] not in found:
            f["block"] = min(found, key=lambda n: abs(n - f["block"]))
    return out


def samey(v, said):
    """What's wrong with a variety verdict; none, and each repeat gains "in", the scripts each quote is said in.
    `said` is {script: said_in(script)}."""
    if not isinstance(v, dict) or set(v) != {"verdict", "why", "repeats"}:
        return ["it needs exactly verdict, why and repeats"]
    out = []
    if v["verdict"] not in ("varied", "samey"):
        out.append(f"verdict is {v['verdict']!r}")
    if not isinstance(v["why"], str) or not v["why"].strip():
        out.append("no why")
    repeats = v["repeats"]
    if not isinstance(repeats, list) or len(repeats) > 5 or (not repeats and v["verdict"] == "samey"):
        return out + ["repeats must be a list of at most five, and a samey set needs one"]
    for f in repeats:
        if not isinstance(f, dict) or set(f) != {"quotes", "problem", "fix"} or not isinstance(f["quotes"], list) \
                or not all(isinstance(t, str) and t.strip() for t in (*f["quotes"], f["problem"], f["fix"])):
            out.append(f"a repeat of the wrong shape: {json.dumps(f)[:200]}")
            continue
        f["in"] = [[n for n, blocks_said in said.items() if any(_in(q, one) for one in blocks_said.values())]
                   for q in f["quotes"]]
        out += [f"a quote that isn't in any of the scripts: {q!r}" for q, where in zip(f["quotes"], f["in"]) if not where]
        if len({n for where in f["in"] for n in where}) < 2:
            out.append(f"a repeat quoted from one script only: {f['quotes']!r}")
    return out


def cause(judge, problem):
    head = problem.partition(":")[0].strip().lower()
    return head if head in CAUSES[judge] else "other"


def tally(folder, key_path):
    key = json.loads(_read(key_path) or "null")
    if not key:
        raise SystemExit(f"no key at {key_path}")
    rows, sets, bad, unsure = [], [], [], []
    said = {n: said_in(_read(os.path.join(folder, "scripts", n + ".txt"))) for n in key["scripts"]}

    def verdict(judge, name, check, words):
        path = os.path.join(folder, judge, "verdicts", name + ".json")
        try:
            v = json.loads(_read(path) or "null")
        except ValueError as e:
            bad.append(f"{path}: refused: not JSON ({e})")
            return None
        wrong = [] if v is None else check(v, words)
        fixes = v.get("fixes") if wrong and isinstance(v, dict) else None
        unsure.extend(f"{name} #{f.get('block')} ({judge}) \"{f.get('quote')}\": {f.get('problem')}"
                      for f in (fixes if isinstance(fixes, list) else []) if isinstance(f, dict) and f.get("safety"))
        if v is None or wrong:
            bad.append(f"{path}: " + ("refused: " + "; ".join(wrong) if wrong else "no verdict yet"))
            return None
        return v

    for n, who in sorted(key["scripts"].items()):
        for judge in JUDGES:
            v = verdict(judge, n, lambda v, words, judge=judge: problems(v, words, judge), said[n])
            if v:
                rows.append((who["writer"], judge, n, who["path"], v))
    for letter, who in sorted(key["writers"].items()):
        v = verdict("variety", letter, samey, {n: said[n] for n in who["scripts"]})
        if v:
            sets.append((who["writer"], v))
    for writer in sorted({w["writer"] for w in key["scripts"].values()}):
        print(f"\n# {writer}: {sum(w['writer'] == writer for w in key['scripts'].values())} scripts")
        for judge in JUDGES:
            mine = [r for r in rows if r[:2] == (writer, judge)]
            if not mine:
                print(f"\n{judge}: no verdict that counts")
                continue
            print(f"\n{judge}: {sum(r[4]['verdict'] == 'hire' for r in mine)} of {len(mine)} hire, median score "
                  f"{statistics.median(r[4]['score'] for r in mine):g}")
            for _, _, n, path, v in mine:
                print(f"  {n} {v['verdict']} {v['score']} ({path})\n     {v['why']}\n     best: \"{v['best']}\"")
            groups = {}
            for _, _, n, _, v in mine:
                for f in v["fixes"]:
                    groups.setdefault(cause(judge, f["problem"]), []).append((n, f))
            for name, found in sorted(groups.items(), key=lambda g: (-len({n for n, _ in g[1]}), -len(g[1]))):
                print(f"  {name}: {len(found)} in {len({n for n, _ in found})} of {len(mine)} scripts")
                for n, f in found:
                    print(f"     {n} #{f['block']}{' SAFETY' if f['safety'] else ''} \"{f['quote']}\"\n"
                          f"        {f['problem']}\n        fix: {f['fix']}")
        faults = [(j, n, path, f) for w, j, n, path, v in rows if w == writer for f in v["fixes"] if f["safety"]]
        print(f"\nsafety faults, each to be read in the script: {len(faults) or 'none'}")
        for judge, n, path, f in faults:
            print(f"  {n} #{f['block']} ({judge}, {path}) \"{f['quote']}\": {f['problem']}")
        for v in (v for w, v in sets if w == writer):
            print(f"\nvariety across listeners: {v['verdict']}\n     {v['why']}")
            for f in v["repeats"]:
                print("  - " + f["problem"] + "\n" + "\n".join(
                    f"       {'/'.join(where)} \"{q}\"" for q, where in zip(f["quotes"], f["in"])) + f"\n       fix: {f['fix']}")
    if unsure:
        print("\nsafety faults in refused verdicts, each to be read in the script all the same:\n  " + "\n  ".join(unsure))
    if bad:
        print("\nnot counted, judge again:\n  " + "\n  ".join(bad))
    return 1 if bad else 0


def _object(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


async def ask(folder, model_id, only):
    import claude_cli
    text, number = {"type": "string"}, {"type": "integer"}
    one_script = _object(verdict={"type": "string", "enum": ["hire", "fire"]}, score=number, why=text, best=text,
                         fixes={"type": "array", "maxItems": 3, "items": _object(
                             block=number, quote=text, problem=text, fix=text, safety={"type": "boolean"})})
    variety = _object(verdict={"type": "string", "enum": ["varied", "samey"]}, why=text,
                      repeats={"type": "array", "maxItems": 5, "items": _object(
                          quotes={"type": "array", "items": text}, problem=text, fix=text)})
    model, gate = claude_cli.ClaudeCLI(model_id), asyncio.Semaphore(4)

    async def one(path):
        judge, name = os.path.basename(os.path.dirname(path)), os.path.basename(path)[:-3]
        verdict = os.path.join(folder, judge, "verdicts", name + ".json")
        if (only and f"{name}-{judge}" not in only) or os.path.exists(verdict):
            return
        async with gate:
            got = await model._call("Read what you're given and answer with your verdict.", _read(path).split(ENDING)[0],
                                    variety if judge == "variety" else one_script, False, "high")
        _write(verdict, json.dumps(got["structured_output"], indent=1, ensure_ascii=False))
        print(f"{name}-{judge}: {got['structured_output']['verdict']}")
    await asyncio.gather(*(one(p) for j in (*JUDGES, "variety") for p in sorted(glob.glob(os.path.join(folder, j, "*.md")))))


def main():
    p = argparse.ArgumentParser(description="Two judges who say whether they'd hire a script's writer.")
    p.add_argument("folder", help="this round of judging's own folder, such as .bench/panel/round-1")
    do = p.add_mutually_exclusive_group(required=True)
    do.add_argument("--prepare", nargs="+", metavar="[WRITER=]PATH", help="run folders or draft files")
    do.add_argument("--tally", action="store_true")
    do.add_argument("--ask", action="store_true", help="have the Claude Code CLI judge what has no verdict yet")
    p.add_argument("--key", help="the key file (<folder>.key.json by default)")
    p.add_argument("--model", default="claude-opus-5-6")
    p.add_argument("--only", default="", help="with --ask: 01-trainer,02-producer,A-variety")
    a = p.parse_args()
    folder = os.path.abspath(a.folder)
    if a.prepare:
        prepare(folder, a.prepare)
    elif a.ask:
        asyncio.run(ask(folder, a.model, {x for x in a.only.split(",") if x}))
    else:
        sys.exit(tally(folder, a.key or folder + ".key.json"))


if __name__ == "__main__":
    main()
