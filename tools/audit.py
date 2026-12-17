"""What a workout made on this computer took, from the first message to the MP3:
`./harmonicfitness audit workout [<folder | build id>] [--json]`, `./harmonicfitness audit recent [--limit N] [--json]`.

On the listener's own computer the writing is done by the assistant they run (Claude Code, Codex), on their own plan,
so there's no bill to read. What there is: the assistant's own session log. This reads it and says, for one workout,
how long it took, how many model requests it made and who made them (the session itself, or a subagent), the tokens
(in, of them read from cache, out, of them thinking), the web searches, and the rounds (the listener's turns, the
drafts written, the lints, the builds), each request under the phase it was in: the last engine command run before
it (before any, the check-in). Then the renders from builds.jsonl, with a web coach's or the voice service's
estimate. On the site, `python -m webapp.costaudit` is the same report with OpenRouter's own charges
(docs/cost-design.md).

A session counts for a workout when it ran a command that makes one (brief, skeleton, a lint, a build, log-session) or
wrote a draft, naming the workout's folder; its share
runs from the listener's first message after the workout before it (in that session) to their first message after
the workout's last command. A workout made on the web app has no session here and says so.

Where the logs are: Claude Code's under $CLAUDE_CONFIG_DIR (default ~/.claude), in the project folder for this
checkout, with each subagent's beside its session; Codex's under $CODEX_HOME (default ~/.codex), sessions/, those
whose folder is this checkout. Another assistant's (Antigravity's) aren't read yet. Claude Code also keeps its own
figure for a whole session at API prices, which is shown beside it; on a subscription it's not what was paid.

Privacy: the logs hold the listener's words. This reads them on this computer and prints only numbers, model names,
engine command names and workout folder names; it writes nothing."""
import datetime as dt
import glob
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402

# an engine call: the program run is harmonicfitness (./harmonicfitness, a path to it, after VAR=value settings), never
# the word inside another command's arguments (a commit message)
ENGINE = re.compile(r"^[\s(\"'&]*(?:\w+=\S*\s+)*(?:\S*[/\\])?harmonicfitness(?:\.cmd)?\s+([a-z][a-z-]*)")
DRAFT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"WebSearch", "WebFetch", "web_search"}
SUPPORTED = ("Claude Code", "Codex")
NOT_TRACKED = ("what the assistant's plan costs: a subscription isn't billed by the request",
               "the computer's own time (a local coach speaks here)")
TOKENS = ("tokens_in", "tokens_cached", "tokens_out", "tokens_thinking", "searches")


def _time(text):
    if not isinstance(text, str) or not text:
        return None
    try:
        t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.astimezone()


def _int(x):
    return int(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 else 0


def _lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    yield rec
    except OSError:
        return


def claude_dir(env=None):
    env = os.environ if env is None else env
    return env.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def codex_dir(env=None):
    env = os.environ if env is None else env
    return env.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")


def _project_folder(root):
    """Claude Code's folder name for a working folder: every character but a letter or digit made a dash."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(root))


def session_files(root=None, env=None):
    """[(harness, path)] for every session log of this checkout."""
    root = os.path.realpath(root or paths.ROOT)
    out = [("Claude Code", p) for p in sorted(glob.glob(os.path.join(claude_dir(env), "projects",
                                                                   _project_folder(root), "*.jsonl")))]
    for p in sorted(glob.glob(os.path.join(codex_dir(env), "sessions", "**", "*.jsonl"), recursive=True)):
        for rec in _lines(p):   # the first line names the folder it ran in
            payload = rec.get("payload") if isinstance(rec.get("payload"), dict) else {}
            if rec.get("type") == "session_meta":
                cwd = payload.get("cwd")
                if isinstance(cwd, str) and os.path.realpath(cwd) == root:
                    out.append(("Codex", p))
            break
    return out


# reading a session: a list of events in time order, each one of
#   {"t", "kind": "prompt"}                                      a message the listener typed
#   {"t", "kind": "request", "who", "model", "model_s", tokens}  one model request
#   {"t", "kind": "command", "name", "text", "seconds"}           an engine command (`text` is matched, never shown)
#   {"t", "kind": "draft", "text"}                                a draft written or edited
#   {"t", "kind": "tool", "seconds"}                              any other tool's run

def _request(t, who, model, model_s, **tokens):
    return {"t": t, "kind": "request", "who": who, "model": model, "model_s": model_s,
            **{k: _int(tokens.get(k)) for k in TOKENS}}


def read_claude(path):
    """A Claude Code session, its subagents' requests folded in: (events, Claude Code's own figure at API prices)."""
    events, figure = _read_claude_file(path, "session")
    for sub in sorted(glob.glob(os.path.join(os.path.splitext(path)[0], "subagents", "*.jsonl"))):
        kind = "subagent"
        try:
            with open(os.path.splitext(sub)[0] + ".meta.json", encoding="utf-8") as f:
                meta = json.load(f)
            kind = f"subagent: {str(meta.get('agentType') or 'agent')[:40]}"
        except (OSError, ValueError, AttributeError):
            pass
        events += [e for e in _read_claude_file(sub, kind)[0] if e["kind"] in ("request", "tool")]
    events.sort(key=lambda e: e["t"])
    return events, figure


def _read_claude_file(path, who):
    events, requests, pending, figure, last = [], {}, {}, None, None
    for rec in _lines(path):
        t = _time(rec.get("timestamp"))
        kind = rec.get("type")
        if kind == "cost-state":
            figure = _own_count(rec) or figure
            continue
        if t is None or kind not in ("user", "assistant"):
            continue
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else {}
        content = msg.get("content")
        parts = content if isinstance(content, list) else []
        if kind == "user":
            results = [p for p in parts if isinstance(p, dict) and p.get("type") == "tool_result"]
            for p in results:
                began = pending.pop(p.get("tool_use_id"), None)
                if began is not None:
                    began["seconds"] = round((t - began["t"]).total_seconds(), 1)
            typed = isinstance(content, str) or any(isinstance(p, dict) and p.get("type") == "text" for p in parts)
            origin = rec.get("origin")
            human = origin.get("kind") == "human" if isinstance(origin, dict) else origin is None   # older logs: none
            if typed and human and not results and not rec.get("isMeta") and not rec.get("isCompactSummary") \
                    and not rec.get("isSidechain"):
                events.append({"t": t, "kind": "prompt"})
            last = t
            continue
        key = rec.get("requestId") or msg.get("id") or f"line-{len(events)}"
        usage = msg.get("usage") if isinstance(msg.get("usage"), dict) else {}
        details = usage.get("output_tokens_details") if isinstance(usage.get("output_tokens_details"), dict) else {}
        server = usage.get("server_tool_use") if isinstance(usage.get("server_tool_use"), dict) else {}
        tokens = {"tokens_in": _int(usage.get("input_tokens")) + _int(usage.get("cache_read_input_tokens"))
                  + _int(usage.get("cache_creation_input_tokens")),
                  "tokens_cached": _int(usage.get("cache_read_input_tokens")),
                  "tokens_out": _int(usage.get("output_tokens")),
                  "tokens_thinking": _int(details.get("thinking_tokens")),
                  "searches": _int(server.get("web_search_requests")) + _int(server.get("web_fetch_requests"))}
        req = requests.get(key)
        if req is None:   # one request is several lines, one a content block, each repeating its usage so far
            req = requests[key] = _request(t, who, str(msg.get("model") or "")[:60] or None, None, **tokens)
            req["_since"] = last
            events.append(req)
        else:
            for k, v in tokens.items():
                req[k] = max(req[k], v)
        if req["_since"] is not None:   # the model's time runs to its last line
            req["model_s"] = round((t - req["_since"]).total_seconds(), 1)
        for p in parts:
            if not isinstance(p, dict) or p.get("type") != "tool_use":
                continue
            name, args = p.get("name"), p.get("input") if isinstance(p.get("input"), dict) else {}
            evs = _tool_events(t, name, args.get("command"), args.get("file_path") or args.get("notebook_path"))
            if name in SEARCH_TOOLS:
                req["searches"] += 1
            events += evs
            if p.get("id"):
                pending[p["id"]] = evs[-1]
    return events, figure


def _own_count(rec):
    """Claude Code's own count for its session (its cost-state line): the dollars at API prices, and the tokens of every
    request it made, its background ones included (the permission check, the advisor, the title), which its log
    doesn't itemize. None when the line holds nothing usable."""
    usd = rec.get("totalCostUSD")
    models = rec.get("modelUsage") if isinstance(rec.get("modelUsage"), dict) else {}
    tokens = {k: 0 for k in TOKENS}
    for u in models.values():
        if not isinstance(u, dict):
            continue
        tokens["tokens_in"] += (_int(u.get("inputTokens")) + _int(u.get("cacheReadInputTokens"))
                                + _int(u.get("cacheCreationInputTokens")))
        tokens["tokens_cached"] += _int(u.get("cacheReadInputTokens"))
        tokens["tokens_out"] += _int(u.get("outputTokens"))
        tokens["tokens_thinking"] += _int(u.get("thinkingTokens"))
        tokens["searches"] += _int(u.get("webSearchRequests"))
    if not isinstance(usd, (int, float)) and not models:
        return None
    return {"usd": float(usd) if isinstance(usd, (int, float)) else None, **tokens}


def _commands():
    """The engine's own command names: a phase is only ever one of these (a word after "harmonicfitness" in a commit
    message or a note is never printed)."""
    import harmonicfitness
    return set(harmonicfitness.COMMANDS) | {"lint"}


def _tool_events(t, name, command=None, file_path=None):
    """The events one tool call makes: a command event for each engine call in a shell line (`a && b` is two), a
    draft event for a draft written with the file tools, else one plain tool event. Drafts changed through the shell
    aren't seen."""
    if isinstance(command, list):   # a shell running a script (["bash", "-lc", "..."], PowerShell's -Command): the script
        flag = str(command[-2]).lower() if len(command) >= 3 else ""
        command = str(command[-1]) if flag in ("-c", "-lc", "-command", "/c") else " ".join(str(c) for c in command)
    if isinstance(command, str):
        calls = [s for s in re.split(r"&&|\|\||;|\n|\|", command) if ENGINE.search(s)]
        if calls:
            known = _commands()
            out = []
            for call in calls:
                sub = ENGINE.search(call).group(1)
                if sub == "build" and "--lint-only" in call:
                    sub = "lint"
                out.append({"t": t, "kind": "command", "name": sub if sub in known else "other", "text": call,
                            "seconds": None})
            return out
    if name in DRAFT_TOOLS and isinstance(file_path, str) and file_path.endswith(".draft.txt"):
        return [{"t": t, "kind": "draft", "text": file_path, "seconds": None}]
    return [{"t": t, "kind": "tool", "seconds": None}]


def read_codex(path):
    """A Codex session: (events, None). Each token_count event with a change in the running total is one request."""
    events, pending, model, total_before, last = [], {}, None, None, None
    for rec in _lines(path):
        t = _time(rec.get("timestamp"))
        payload = rec.get("payload") if isinstance(rec.get("payload"), dict) else {}
        kind = payload.get("type")
        if rec.get("type") == "turn_context" and isinstance(payload.get("model"), str):
            model = payload["model"][:60]
        if kind == "thread_settings_applied":
            settings = payload.get("thread_settings") if isinstance(payload.get("thread_settings"), dict) else {}
            model = str(settings.get("model") or model or "")[:60] or None
        if t is None:
            continue
        if kind == "user_message":
            events.append({"t": t, "kind": "prompt"})
            last = t
        elif kind == "token_count":
            info = payload.get("info") if isinstance(payload.get("info"), dict) else {}
            used, total = info.get("last_token_usage"), info.get("total_token_usage")
            if not isinstance(used, dict) or total == total_before:   # a repeat, sent with a rate-limit update
                continue
            total_before = total
            events.append(_request(t, "session", model, round((t - last).total_seconds(), 1) if last else None,
                                   tokens_in=used.get("input_tokens"), tokens_cached=used.get("cached_input_tokens"),
                                   tokens_out=used.get("output_tokens"),
                                   tokens_thinking=used.get("reasoning_output_tokens")))
            last = t
        elif kind in ("function_call", "local_shell_call", "custom_tool_call"):
            command, drafts = None, []
            if kind == "local_shell_call":
                action = payload.get("action") if isinstance(payload.get("action"), dict) else {}
                command = action.get("command")
            elif kind == "function_call":
                try:
                    args = json.loads(payload.get("arguments") or "{}")
                except ValueError:
                    args = {}
                command = (args.get("command") or args.get("cmd")) if isinstance(args, dict) else None
            else:   # apply_patch: the files it touches
                drafts = re.findall(r"\*\*\* (?:Add|Update) File: (\S+\.draft\.txt)", str(payload.get("input") or ""))
            name = str(payload.get("name") or "")
            evs = [{"t": t, "kind": "draft", "text": d, "seconds": None} for d in drafts] or _tool_events(t, name, command)
            if name in SEARCH_TOOLS:
                for ev in reversed(events):
                    if ev["kind"] == "request":
                        ev["searches"] += 1
                        break
            events += evs
            if payload.get("call_id"):
                pending[payload["call_id"]] = evs[-1]
        elif kind in ("function_call_output", "local_shell_call_output", "custom_tool_call_output"):
            began = pending.pop(payload.get("call_id"), None)
            if began is not None:
                began["seconds"] = round((t - began["t"]).total_seconds(), 1)
            last = t
        elif kind == "web_search_call" and events:
            for ev in reversed(events):
                if ev["kind"] == "request":
                    ev["searches"] += 1
                    break
    events.sort(key=lambda e: e["t"])
    return events, None


READERS = {"Claude Code": read_claude, "Codex": read_codex}


# the workouts, from builds.jsonl

def _stem(draft):
    base = os.path.basename(str(draft or ""))
    return base[:-len(".draft.txt")] if base.endswith(".draft.txt") else None


def workouts(log=None):
    """{folder: [builds, oldest first]}, each build {build_id, kind, started_at, render_s, voice, route, usd}."""
    out = defaultdict(list)
    for rec in records.build_records(log):
        if rec["kind"] not in ("mp3", "failed"):
            continue
        stem = _stem(rec.get("draft"))
        if not stem or stem in NOT_WORKOUTS:
            continue
        draft = str(rec.get("draft") or "")
        out[stem].append({"build_id": rec.get("build_id"), "kind": rec["kind"], "started_at": rec.get("started_at"),
                          "render_s": rec.get("render_s"), "voice": rec.get("voice"), "route": rec.get("route"),
                          "usd": float(rec.get("usd_estimate") or 0),
                          # the site's worker builds in a folder of its own (web/webapp/worker.py), which sync brings
                          # here; its voice service's route says so too, from 0.96.0
                          "on_site": SITE_FOLDER in draft or rec.get("route") == records.REMOTE_ROUTE})
    return dict(out)


MAKING = {"brief", "skeleton", "lint", "build", "log-session"}   # the commands that make a workout
NOT_WORKOUTS = {"smoke-test"}
SITE_FOLDER = "wt-job-"   # the web app worker's folder for a job (tempfile.mkdtemp(prefix="wt-job-"))   # the smoke test measures a coach; it's no listener's workout


def _names(ev, stem):
    """Whether an event makes the workout: a command that makes one, or a draft written, naming its folder (as a
    whole name, not a prefix of another). Any other command naming it (a look at it: `workouts show`, `audit`) is
    no part of making it, so a session that only looked at it isn't counted."""
    if ev["kind"] == "command" and ev["name"] not in MAKING or ev["kind"] not in ("command", "draft"):
        return False
    return re.search(re.escape(stem) + r"(?![\w-])", ev["text"]) is not None


def share(events, stem, others):
    """The workout's part of a session's events, or None when the session never named it. `others`: the other
    workouts' folders, whose commands bound it."""
    named = [i for i, ev in enumerate(events) if _names(ev, stem)]
    if not named:
        return None
    first, last = named[0], named[-1]
    before = max((i for i, ev in enumerate(events[:first]) if any(_names(ev, o) for o in others)), default=-1)
    start = next((i for i in range(before + 1, first + 1) if events[i]["kind"] == "prompt"), before + 1)
    end = next((i for i in range(last + 1, len(events)) if events[i]["kind"] == "prompt"), len(events))
    return events[start:end]


def summarize(part):
    """Groups by who and phase, the rounds and the times of a workout's events."""
    phase, groups, order = "check-in", {}, []
    rounds = {"prompts": 0, "drafts": 0, "lints": 0, "builds": 0}
    tool_s = 0.0
    for ev in part:
        if ev["kind"] == "prompt":
            rounds["prompts"] += 1
        elif ev["kind"] == "command":
            phase = ev["name"]
            if ev["name"] in ("lint", "build"):
                rounds[ev["name"] + "s"] += 1
        elif ev["kind"] == "draft":
            rounds["drafts"] += 1
        if ev["kind"] in ("command", "draft", "tool") and ev.get("seconds"):
            tool_s += ev["seconds"]
        if ev["kind"] != "request":
            continue
        key = (ev["who"], phase)
        if key not in groups:
            groups[key] = {"who": ev["who"], "phase": phase, "models": set(), "requests": 0, "model_s": 0.0,
                           **{k: 0 for k in TOKENS}}
            order.append(key)
        g = groups[key]
        g["requests"] += 1
        g["model_s"] += ev["model_s"] or 0
        if ev["model"]:
            g["models"].add(ev["model"])
        for k in TOKENS:
            g[k] += ev[k]
    out = []
    for key in order:
        g = groups[key]
        out.append(dict(g, models=sorted(g["models"]), model_s=round(g["model_s"], 1)))
    return out, rounds, round(tool_s, 1)


class Sessions:
    """The session logs of this checkout, each read once, the first time a workout needs it."""

    def __init__(self, root=None, env=None):
        self.files = session_files(root, env)
        self._read = {}
        self._text = {}

    def mentioning(self, stem):
        for harness, path in self.files:
            if path not in self._text:
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        self._text[path] = set(re.findall(r"\d{4}-\d{2}-\d{2}-[\w-]+", f.read()))
                except OSError:
                    self._text[path] = set()
            if stem in self._text[path] or (not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[\w-]+", stem)
                                            and self._contains(path, stem)):
                yield harness, path

    @staticmethod
    def _contains(path, stem):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                return any(stem in line for line in f)
        except OSError:
            return False

    def events(self, harness, path):
        if path not in self._read:
            self._read[path] = READERS[harness](path)
        return self._read[path]


def _find(ref, built):
    if ref in built:
        return ref
    for stem, builds in built.items():
        if any(b["build_id"] == ref for b in builds):
            return stem
    if os.path.basename(ref.rstrip("/\\")) in built:
        return os.path.basename(ref.rstrip("/\\"))
    raise errors.UsageError(f"No build in {paths.show(paths.BUILDS)} is for '{ref}': give a workout's folder name "
                            "or a build id (./harmonicfitness workouts list).")


def workout(ref=None, sessions=None, log=None):
    """One workout, from its first message to its MP3 (the newest built, with no `ref`)."""
    built = workouts(log)
    if not built:
        raise errors.UsageError("No workout has been built here yet.")
    stem = _find(ref, built) if ref else max(built, key=lambda s: max(b["started_at"] or "" for b in built[s]))
    builds = built[stem]
    sessions = sessions or Sessions()
    others = [s for s in built if s != stem]
    parts, found = [], []
    for harness, path in sessions.mentioning(stem):
        events, own = sessions.events(harness, path)
        part = share(events, stem, others)
        if part:
            whole = len(part) == len(events)
            parts.append(part)
            mine = {k: sum(e[k] for e in part if e["kind"] == "request") for k in TOKENS}
            found.append({"harness": harness, "session": os.path.splitext(os.path.basename(path))[0],
                          "whole": whole, "span_s": round((part[-1]["t"] - part[0]["t"]).total_seconds(), 1),
                          "own_count": own,
                          # what the harness counted for the session and its log didn't itemize: its background
                          # requests, known only for a session that was all this workout
                          "background": {k: max(0, own[k] - mine[k]) for k in TOKENS} if whole and own else None})
    events = sorted((e for p in parts for e in p), key=lambda e: e["t"])
    groups, rounds, tool_s = summarize(events)
    total = {k: sum(g[k] for g in groups) for k in TOKENS}
    on_site = not found and all(b["on_site"] for b in builds)
    notes = list(NOT_TRACKED)
    if on_site:
        notes.insert(0, "made on the web app: its writing is in the site's cost audit (python -m webapp.costaudit)")
    elif not found:
        notes.insert(0, f"no session log here ran this workout's commands: another assistant ({', '.join(SUPPORTED)} "
                        "are read), another computer, or its logs are gone")
    return {
        "workout": stem, "sessions": found, "made_on": "web app" if on_site else ("here" if found else "unknown"),
        "from": events[0]["t"].isoformat() if events else None, "to": events[-1]["t"].isoformat() if events else None,
        "wall_s": round(sum(s["span_s"] for s in found), 1) if found else None,   # each session's own span: never
                                                                                     # the night between two
        "model_s": round(sum(g["model_s"] for g in groups), 1), "tool_s": tool_s,
        "requests": sum(g["requests"] for g in groups), **total, "rounds": rounds, "groups": groups,
        "renders": builds, "render_s": round(sum(b["render_s"] or 0 for b in builds), 1),
        "voice_usd": round(sum(b["usd"] for b in builds), 6), "not_tracked": notes,
    }


def recent(limit=10, sessions=None, log=None):
    """A line per workout that made an MP3, the newest first."""
    built = workouts(log)
    made = sorted((s for s, bs in built.items() if any(b["kind"] == "mp3" for b in bs)),
                  key=lambda s: max(b["started_at"] or "" for b in built[s]), reverse=True)[:limit]
    sessions = sessions or Sessions()
    out = []
    for stem in made:
        w = workout(stem, sessions, log)
        out.append({k: w[k] for k in ("workout", "made_on", "wall_s", "model_s", "requests", "tokens_in",
                                      "tokens_cached", "tokens_out", "tokens_thinking", "searches", "rounds",
                                      "render_s", "voice_usd")}
                   | {"harness": ", ".join(sorted({s["harness"] for s in w["sessions"]})) or None})
    return out


# text forms

def _min(s):
    return "-" if s is None else f"{s / 60:.1f}m"


def show_workout(w):
    head = f"{'':32}{'req':>5}{'in':>11}{'cached':>11}{'out':>9}{'think':>8}{'srch':>5}{'model':>8}"
    lines = [f"Workout {w['workout']}: made {w['made_on']}"
             + (f", {', '.join(s['harness'] + ' ' + s['session'][:8] for s in w['sessions'])}" if w["sessions"] else ""),
             f"First message to last step: {_min(w['wall_s'])}: the model {_min(w['model_s'])}, its tools "
             f"{_min(w['tool_s'])} (rendering {_min(w['render_s'])} of it; the two overlap where a subagent works "
             "while the session waits)",
             f"Rounds: {w['rounds']['prompts']} of the listener's turns, {w['rounds']['drafts']} drafts written, "
             f"{w['rounds']['lints']} lints, {w['rounds']['builds']} builds", ""]
    if w["groups"]:
        lines.append(head)
        for g in w["groups"] + [{"who": "total", "phase": None, "requests": w["requests"], "model_s": w["model_s"],
                                 **{k: w[k] for k in TOKENS}}]:
            label = g["who"] + (f" ({g['phase']})" if g["phase"] else "")
            lines.append(f"{label[:31]:32}{g['requests']:>5}{g['tokens_in']:>11,}{g['tokens_cached']:>11,}"
                         f"{g['tokens_out']:>9,}{g['tokens_thinking']:>8,}{g['searches']:>5}{_min(g['model_s']):>8}")
        models = sorted({m for g in w["groups"] for m in g["models"]})
        lines.append(f"Models: {', '.join(models) or 'not said'}")
    for s in w["sessions"]:
        own = s["own_count"]
        if not own:
            continue
        whose = "the session" if s["whole"] else "its whole session (more than this workout)"
        lines.append(f"{s['harness']}'s own count for {whose}: {own['tokens_in']:,} in, {own['tokens_out']:,} out"
                     + (f", ${own['usd']:.2f} at API prices (not what a subscription pays)" if own["usd"] is not None
                        else ""))
        if s["background"] and any(s["background"].values()):
            b = s["background"]
            lines.append(f"  of which its background requests, not in the log line by line (the permission check, the "
                         f"advisor, the title): {b['tokens_in']:,} in, {b['tokens_out']:,} out")
    if w["renders"]:
        lines += ["", "Renders:"] + [f"  {b['build_id'] or '(no id)'}  {b['kind']}, {b['voice'] or 'voice?'}, "
                                     f"{_min(b['render_s'])}" + (f", ${b['usd']:.4f} (estimated)" if b["usd"] else "")
                                     for b in w["renders"]]
    lines += ["Not counted:"] + [f"  {n}" for n in w["not_tracked"]]
    return "\n".join(lines)


def show_recent(rows):
    if not rows:
        return "No workout has made an MP3 here yet."
    lines = [f"{'workout':30}{'made':>9}{'time':>8}{'req':>5}{'in':>11}{'out':>9}{'think':>8}{'lints':>6}"
             f"{'builds':>7}  harness"]
    for r in rows:
        if r["made_on"] == "web app":   # its writing is the site's to count
            lines.append(f"{r['workout'][:29]:30}{r['made_on']:>9}  see python -m webapp.costaudit")
            continue
        lines.append(f"{r['workout'][:29]:30}{r['made_on']:>9}{_min(r['wall_s']):>8}{r['requests']:>5}"
                     f"{r['tokens_in']:>11,}{r['tokens_out']:>9,}{r['tokens_thinking']:>8,}{r['rounds']['lints']:>6}"
                     f"{r['rounds']['builds']:>7}  {r['harness'] or '-'}")
    return "\n".join(lines)


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, default=str)


def main(argv=None):
    import cli
    ap = cli.ArgumentParser(prog="harmonicfitness audit", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("workout", help="one workout, from its first message to its MP3")
    w.add_argument("ref", nargs="?", help="a workout's folder name or a build id (default: the newest built)")
    r = sub.add_parser("recent", help="a line per workout that made an MP3")
    r.add_argument("--limit", type=cli.positive_int, default=10)
    for s in (w, r):
        s.add_argument("--json", action="store_true", help="print one JSON object")
    args = ap.parse_args(argv)
    if args.cmd == "workout":
        out = workout(args.ref)
        print(_json(out) if args.json else show_workout(out))
    else:
        rows = recent(args.limit)
        print(_json(rows) if args.json else show_recent(rows))
    return errors.OK


if __name__ == "__main__":
    import cli
    sys.exit(cli.run(main))
