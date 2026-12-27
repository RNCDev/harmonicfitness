"""The turn job: one turn of a workout conversation, the agent's, from the listener's message to its reply, and the
recording it may make on the way (the MP3 kept, the minutes settled)."""
import dataclasses
import datetime
import os
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .. import clipcache, codes, conversations, costs, folder, hosted, jobs, log, media, minutes, photos, prefs, \
    spend, store, turns
from ..jobctx import (
    ANSWER_NOT_OPEN, CANT_FINISH, Ctx, JobFailed, NEVER_WRITE_BACK, STOPPED, TOO_LONG, UNEXPECTED, _Stop, _model,
    _quietly_rollback, _settle, _writer_models, _writer_stop)


def listener_zone(now: str, utc: datetime.datetime | None = None) -> str | None:
    """A POSIX TZ for the listener's clock, from the "YYYY-MM-DD Weekday HH:MM" their page sent and the server's
    UTC (to the quarter hour), so every engine command in the turn (the brief's time, the menu's day, the build's)
    reads their local time, not the server's. None when `now` can't be read or is more than 14 hours off."""
    try:
        day, _, clock = now.split(" ")
        local = datetime.datetime.fromisoformat(f"{day} {clock}")
    except (ValueError, AttributeError):
        return None
    utc = (utc or datetime.datetime.now(datetime.timezone.utc)).replace(tzinfo=None)
    minutes = round((local - utc).total_seconds() / 60 / 15) * 15
    if abs(minutes) > 14 * 60:
        return None
    sign = "-" if minutes >= 0 else "+"   # POSIX: the offset to add to local time to reach UTC
    h, m = divmod(abs(minutes), 60)
    return f"LCL{sign}{h}" + (f":{m:02d}" if m else "")


def _turn_request(args: dict) -> tuple[str | None, tuple[str, dict] | None, str, str]:
    """turns.request, with what it refuses as a turn that fails with its words."""
    try:
        return turns.request(args)
    except turns.Invalid as e:
        raise _Stop(e.message) from None


def _save_clips(ctx: Ctx, clips: dict) -> None:
    """The recording's new clips kept, committed (rolled back when it fails, so it can be done again)."""
    try:
        clipcache.save(ctx.conn, ctx.uk, ctx.home, clips)
        ctx.conn.commit()
    except BaseException:
        _quietly_rollback(ctx.conn)
        raise


def _agent_line(conv: conversations.Conversation, text: str) -> list:
    return conv.lines + [{"role": "agent", "text": text}]


def _fail_conversation(ctx: Ctx, conv: conversations.Conversation, message: str, audio: list[dict] | None = None) -> None:
    """The conversation as stored (as it was before the turn: its history, plan and stem), failed with
    an agent line. Committed: run_one rolls back on JobFailed. Does nothing once it is no longer working,
    or once its turn is another job's (a late loss of an old job never fails a newer turn)."""
    ctx.conn.rollback()
    try:
        conv = conversations.load(ctx.conn, ctx.uk, conv.id)
    except LookupError:
        conv = None
    if conv is None or conv.state != "working" or conv.job_id != ctx.job_id:
        ctx.conn.rollback()
        return
    said = "Stopped. Send a message when you want to carry on." if message == STOPPED else f"That didn't work: {message}"
    lines = conv.lines + [{"role": "agent", "text": "", "audio": a} for a in audio or ()]
    failed = dataclasses.replace(conv, state="failed", question=None, offer=None if audio else conv.offer,
                                 lines=lines + [{"role": "agent", "text": said}])
    if conversations.save(ctx.conn, ctx.uk, failed, conv.version):
        ctx.conn.commit()
    else:
        ctx.conn.rollback()


AUDIO_KEPT = 2   # a workout's or a coach sample's MP3s a turn keeps, newest first (a turn normally makes one)


def _candidate_names(folder_path: str) -> dict[str, str]:
    """{mp3 file name: chat name} for an audition's candidates: by letter and cost a workout, never the
    service (the listener picks by ear). Empty when its candidates list can't be read."""
    import json
    try:
        with open(os.path.join(folder_path, "candidates.json"), encoding="utf-8") as f:
            cands = json.load(f)
        names = {}
        for c in cands:
            usd = c.get("usd_per_workout")
            cost = f", about ${usd:.2f} a workout" if isinstance(usd, (int, float)) else ""
            if isinstance(c.get("mp3"), str) and isinstance(c.get("letter"), str):
                names[c["mp3"]] = f"Candidate {c['letter']}{cost}"
        return names
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _coach_name(folder_path: str) -> str | None:
    """The coach's name from its persona.md's settings block, else None."""
    try:
        with open(os.path.join(folder_path, "persona.md"), encoding="utf-8") as f:
            text = f.read()
        block = text.split("+++")[1] if text.startswith("+++") else ""
        name = tomllib.loads(block).get("name")
    except (OSError, IndexError, ValueError):
        return None
    return name.strip() if isinstance(name, str) and name.strip() else None


def new_audio(home: str, written: dict[str, str]) -> list[tuple[str, str]]:
    """(path, chat name) of each MP3 this turn made: the newest AUDIO_KEPT workouts or coach samples, then
    every candidate of an audition, in letter order. An MP3 the folder already held (`written`: an audition
    from an earlier turn) isn't one. A coach's sample is named for the coach ("Coach Miles's voice"), and left
    out when the turn also made a workout: the coach was made during that build, and the workout is its voice."""
    found, candidates = [], []
    for top in ("workouts", "coaches"):   # a workout, or a coach's voice sample made at setup or a keep
        for dirpath, _, files in os.walk(os.path.join(home, top)):
            for f in files:
                path = os.path.join(dirpath, f)
                rel = os.path.relpath(path, home).replace(os.sep, "/")
                if not f.endswith(".mp3") or ".web-" in f or rel in written:
                    continue
                (candidates if rel.startswith(folder.AUDITIONS) else found).append(path)
    found.sort(key=os.path.getmtime, reverse=True)
    out = []
    kept = found[:AUDIO_KEPT]
    workout = any(os.path.basename(p) != "sample.mp3" for p in kept)
    for path in kept:
        if os.path.basename(path) != "sample.mp3":
            out.append((path, os.path.basename(path)[:-4]))
        elif not workout:
            where = os.path.dirname(path)
            name = _coach_name(where)
            out.append((path, f"{name}'s voice" if name else f"{os.path.basename(where)}: voice sample"))
    by_audition: dict[str, list[str]] = {}
    for path in sorted(candidates):
        by_audition.setdefault(os.path.dirname(path), []).append(os.path.basename(path))
    named = []
    for where, mp3s in sorted(by_audition.items()):
        names = _candidate_names(where)   # in letter order
        listed = [m for m in names if m in mp3s] + [m for m in mp3s if m not in names]
        named += [(os.path.join(where, m), names.get(m, "Voice candidate")) for m in listed]
    return out + named


def _build_id(mp3: str) -> str | None:
    """The build_id in the build record beside a workout's MP3 (<name>.build.json), or None."""
    import json
    try:
        with open(mp3[:-4] + ".build.json", encoding="utf-8") as f:
            found = json.load(f).get("build_id")
    except (OSError, ValueError, AttributeError):
        return None
    return found if isinstance(found, str) and found else None


def _keep_audio(ctx: Ctx, written: dict[str, str], done: set[str] | None = None) -> list[dict]:
    """The MP3s this turn made (new_audio), kept for the listener (a workout's until five newer ones replace
    it), less those in `done` (kept
    already this turn; each kept one is added to it). Committed now, so the chat can link them as soon as
    the turn is saved."""
    kept, now = [], []
    done = set() if done is None else done
    try:
        for path, name in new_audio(ctx.home, written):
            if path in done:
                continue
            now.append(path)
            with open(path, "rb") as f:
                body = f.read(media.MAX_BYTES + 1)
            try:
                build = _build_id(path)
                kept.append(media.put(ctx.conn, ctx.uk, name, body, build))
            except ValueError:
                continue
            # a workout's recording, made and stored: its minutes are spent, in the same transaction. A hold the
            # sweep handed back (this turn reaped while it ran) is held again; past the balance the listener
            # still gets the recording, and the log says it went unpaid
            if build and not minutes.keep(ctx.conn, ctx.uk.user_id, ctx.job_id):
                log.event(f"worker: job {ctx.job_id} kept a recording whose minutes were handed back and no longer "
                      "covered")
        if kept:
            ctx.conn.commit()
    except BaseException:   # nothing counted as kept: a retry (ctx.retrying) keeps them all again
        _quietly_rollback(ctx.conn)
        raise
    done.update(now)
    if kept:
        ctx.say("step", text="Your audio is ready", failed=False)
    return kept


def _step(ctx: Ctx, text: str, tool: str, code: int | None, step: int | None = None, think: bool = False) -> None:
    """One step of a turn, live in the chat (a sealed job event) and in the worker's log (the tool and its
    exit code only, never what it read or wrote). With a step id, the step is said as it starts (code None:
    state "running") and again under the same id as it ends ("done" or "failed"); an event without an id, as
    before 0.25.2, is a step already done."""
    failed = code not in (0, None)
    if step is None:
        ctx.say("step", text=text, failed=failed)
        return
    if code is None:   # a running step said again (a recording's "18 of 40") keeps the time it began
        ctx.started.setdefault(step, time.monotonic())
    else:
        began = ctx.started.pop(step, None)
        took = f" {time.monotonic() - began:.1f}s" if began is not None else ""
        # how long the model thought, and each tool's exit: the turn's timeline, never what it read or wrote
        line = f"think{' failed' if failed else ''}{took}" if think else f"{tool} exit {code}{took}"
        log.event(f"worker: job {ctx.job_id} {line}")
    kind = codes.step_kind(text, tool, think)
    ctx.say("step", text=text, failed=failed, id=step,
            state="running" if code is None else "failed" if failed else "done", **({"think": True} if think else {}),
            **({"kind": kind} if kind else {}))


def turn(ctx: Ctx) -> dict:
    """One agent turn on the user's folder and the site's language model, saved to their conversation. A scheduled
    turn wakes its conversation first, on the listener's clock as it is now."""
    args = ctx.args
    cid = args.get("conversation_id") if isinstance(args, dict) else None
    if type(cid) is not int:
        raise JobFailed("invalid request: needs conversation_id, line, answer, today and now")
    ctx.conversation_id = cid
    if args.get("scheduled") is True and type(args.get("offset")) is int:
        today, now = turns.local_clock(args["offset"])
        ctx.args = args = dict(args, today=today, now=now)
        woke = conversations.wake(ctx.conn, ctx.uk, cid, ctx.job_id)
        due = jobs.due_at(ctx.conn, ctx.job_id)
        ctx.conn.commit()
        if not woke:
            raise JobFailed("the conversation moved on")   # cancelled, or changed, as the turn was claimed
        if due is not None:   # how early the run starts, for tuning its lead (the log, never the page)
            late = (datetime.datetime.now(datetime.timezone.utc) - due).total_seconds()
            log.event(f"worker: job {ctx.job_id} scheduled turn began {late:.0f}s after it was due")
    try:
        conv = conversations.load(ctx.conn, ctx.uk, cid)
    except LookupError:
        conv = None
    ctx.conn.commit()
    if conv is None or conv.state != "working" or conv.job_id != ctx.job_id:
        raise JobFailed("the conversation moved on")   # another job's turn, or none
    kept: list[dict] = []   # audio the turn has kept so far: a turn that fails after its recording still shows it
    try:
        done = _turn(ctx, conv, kept)
    except _Stop as e:
        _settle(ctx)
        _fail_conversation(ctx, conv, e.message, kept)
        raise JobFailed(e.message, code=e.code) from None
    except Exception:
        _settle(ctx)
        try:
            _fail_conversation(ctx, conv, UNEXPECTED, kept)
        except Exception:  # noqa: BLE001 - the connection may be what broke; the first error is the one to log
            ctx.conn.rollback()
        raise   # run_one logs its type only
    _settle(ctx)
    return done


@dataclasses.dataclass
class TurnInputs:
    """What a turn starts from, read and set up before the model is asked anything: the listener's request, the
    folder written out (`written` and `base`, which the recording's checkpoints move on as they save), the agent's
    deps with the recording's reserve and checkpoint on them, and the clips a recording reuses."""
    line: str | None
    answer: Any
    today: str
    kit: Any
    model: Any
    deps: Any          # agent.Deps
    written: dict
    base: dict
    clips: clipcache.Kept
    record: bool


def _turn(ctx: Ctx, conv: conversations.Conversation, kept: list[dict] | None = None) -> dict:
    """A turn in three steps: what it starts from, the model's turn, and what it leaves (0.111.1, one function
    before). `kept` collects the audio kept on the way, so a turn that fails after its recording still shows it."""
    kept = [] if kept is None else kept
    kept_paths: set[str] = set()
    inputs = _prepare(ctx, conv, kept, kept_paths)
    try:
        outcome = _run(ctx, conv, inputs)
        return _persist(ctx, conv, inputs, outcome, kept, kept_paths)
    finally:
        inputs.clips.close()   # still loading for a recording that never came: ended before the folder goes


def _prepare(ctx: Ctx, conv: conversations.Conversation, kept: list[dict], kept_paths: set[str]) -> TurnInputs:
    """The listener's request and settings read, their folder written out, and the agent's deps set up, with the
    recording's reserve (the allowance and minutes, both or neither) and checkpoint (what it made, kept at once)."""
    from .. import agent   # imported here: pydantic-ai only in the jobs that use it
    line, answer, today, now = _turn_request(ctx.args)
    # the kit photos the line carried, deleted as they're read: from here they live only in this turn's memory
    kit = photos.take(ctx.conn, ctx.uk, ctx.job_id)
    picked = prefs.coach(ctx.conn, ctx.uk)
    auto = prefs.auto_record(ctx.conn, ctx.uk)
    ctx.conn.commit()
    model = _model(ctx)

    ctx.say("folder")
    files = store.read_all(ctx.conn, ctx.uk)
    ctx.conn.commit()
    base = {path: version for path, (version, _) in files.items()}
    written = folder.materialize(hosted.engine_files({path: body for path, (_, body) in files.items()}), ctx.home)
    ctx.builds_before = costs.builds_lines(ctx.home)
    zone = listener_zone(now)   # the engine's clock is the listener's: the brief's time, today's date for the menu
    deps = agent.Deps(engine_root=ctx.settings.engine_root, home=ctx.home, writers=ctx.settings.writers,
                      keys=dict(ctx.keys, **({"TZ": zone} if zone else {})), today=today,
                      now=now, say=lambda text, tool, code, step=None, think=False: _step(ctx, text, tool, code, step, think),
                      cancel=ctx.cancel, picked=picked, event=lambda stage, **fields: ctx.say(stage, **fields),
                      voiced=ctx.settings.voice,
                      log=lambda text: log.event(f"worker: job {ctx.job_id} {text}"))
    deps.model_for = _writer_models(ctx)
    model.phase = lambda: deps.phase   # each request's item says the turn's phase as it was asked
    deps.setup = agent.needs_setup(ctx.home) or agent.wants_setup(line)   # the setup skill comes too
    opening = next((x.get("text") for x in conv.lines if x.get("role") == "user"), None)
    # a topics job (topics add, or trending ideas): a light turn, with no workout skill, web search or feeds
    deps.topics = agent.topics_job(opening, line) and not agent.needs_setup(ctx.home)
    # and the coach skill only while an old audition waits to be closed: coaches are chosen in the gallery
    # here, never made (since 0.46.2), and the skill's text would steer the agent to an audition
    deps.coach = agent.audition_open(ctx.home)
    record = ctx.args.get("record") is True   # the listener pressed Record: the offer is approved
    deps.approved = conv.offer if record else None
    agent.carry_log(deps, conv.offer, record)   # a revision's new offer keeps the session's log
    deps.chars_left = ctx.settings.daily_chars - spend.used(ctx.conn, ctx.uk, today)
    deps.auto_record = auto and not record
    # a new listener's first screen said that their first workout records as soon as it's written, where its script
    # goes and what it costs: that one records with no Record card, once (this conversation's first recording)
    if agent.about_me(opening) and not record and not any(isinstance(x, dict) and x.get("audio") for x in conv.lines):
        deps.auto_record = True
    deps.later = conv.later if conv.later and not conv.offer else None
    if ctx.args.get("scheduled") is True:   # "Schedule it" approved one recording, up to its ceiling
        deps.scheduled_run = True
        deps.auto_record = not record
        deps.ceiling = int((conv.later or {}).get("ceiling_chars") or 0) or None

    reserved = [0]   # characters this turn has reserved already: a script recorded again (its build failed) adds
                     # only what it speaks beyond them, and its minutes become the turn's one hold (minutes.hold)

    def reserve(chars: int) -> bool:
        """Today's allowance, reserved for a recording made without the Record button (as its endpoint does), and
        its minutes held with it, both or neither. Says which refused (deps.allowance_refused, minutes_refused); a
        failure here is neither, and is logged."""
        with ctx.db_lock:
            try:
                more = max(0, chars - reserved[0])
                if not spend.reserve(ctx.conn, ctx.uk, today, more, ctx.settings.daily_chars):
                    _quietly_rollback(ctx.conn)
                    deps.allowance_refused = True
                    return False
                offer = deps.offer or {}
                if not minutes.hold(ctx.conn, ctx.uk.user_id, ctx.job_id, minutes.for_offer(offer),
                                    minutes.offer_tag(ctx.uk, offer)):
                    _quietly_rollback(ctx.conn)   # the allowance too
                    deps.minutes_refused = True
                    return False
                ctx.conn.commit()
                reserved[0] += more
                return True
            except Exception as e:  # noqa: BLE001 - then the Record button is offered, as without the setting
                _quietly_rollback(ctx.conn)
                log.failure(f"job {ctx.job_id} reserving a recording failed", e)
                return False
    deps.reserve = reserve
    # re-recording pays only for changes: the kept clips are loaded beside the turn's own work once a recording is
    # coming, and are whole before it starts (tools._record). Every turn plans by the coach's measured pace
    clips = deps.clips = clipcache.Kept(ctx.uk, ctx.home, ctx.connect)
    clipcache.load_pace(ctx.conn, ctx.uk, ctx.home)
    ctx.conn.commit()

    def checkpoint() -> None:
        """What the recording made, kept now (the files written back, the clips, the MP3), so a turn
        that later stops or fails loses none of it: the coach designed for it, above all, paid for once. A dropped
        connection is opened again and the save made once more (ctx.retrying)."""
        changes = folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK)

        def save() -> set:
            try:
                got = set(store.write_back(ctx.conn, ctx.uk, changes, base))
                if clips.clips is not None:
                    clipcache.save(ctx.conn, ctx.uk, ctx.home, clips.clips)
                ctx.conn.commit()
                return got
            except BaseException:
                _quietly_rollback(ctx.conn)
                raise
        try:
            conflicts = ctx.retrying(save)
        except Exception as e:  # noqa: BLE001 - the turn's own save at the end tries again
            log.failure(f"job {ctx.job_id} checkpoint failed", e)
            return
        for path, body in changes.items():   # what the end of the turn compares against from here on
            if path in conflicts:
                continue
            if body is None:
                written.pop(path, None)
                base.pop(path, None)
            else:
                written[path] = folder.digest(body)
                base[path] = base.get(path, 0) + 1
        if clips.clips is not None:
            clips.clips.update(clipcache.current(ctx.home))
        with ctx.db_lock:
            kept.extend(ctx.retrying(lambda: _keep_audio(ctx, written, kept_paths)))
    deps.checkpoint = checkpoint
    if record:   # the approved build runs at once
        clips.begin()
    return TurnInputs(line=line, answer=answer, today=today, kit=kit, model=model, deps=deps, written=written,
                      base=base, clips=clips, record=record)


def _run(ctx: Ctx, conv: conversations.Conversation, inputs: TurnInputs):
    """The model's turn (agent.run_turn), with research started beside it and what step 1 reads handed over; a
    turn that stops keeps the clips it paid for and ends in _Stop with the words for why."""
    from pydantic_ai.exceptions import UsageLimitExceeded   # pydantic-ai only in the jobs that use it
    from .. import agent
    deps, clips, line, today, kit = inputs.deps, inputs.clips, inputs.line, inputs.today, inputs.kit
    model, answer = inputs.model, inputs.answer
    record = inputs.record

    def keep_clips() -> None:
        """A recording that stopped or failed partway still paid for each clip it made: kept, so the next
        recording sends only what's missing."""
        if clips.clips is None:
            return
        try:
            ctx.retrying(lambda: _save_clips(ctx, clips.clips))
        except Exception as e:  # noqa: BLE001 - the turn has failed already; this only saves money next time
            log.failure(f"job {ctx.job_id} keeping clips failed", e)
    ctx.say("thinking")
    # a history that's only the site's topics opener: the first turn that reads step 1, should it now be a workout
    first = conv.history is None or agent.only_opener(conv.history)
    # a workout the site planned from the page's picks (frompage): this turn is the first to read the request
    picked = conv.history is None and bool((conv.later or {}).get("picked")) and len(conv.lines) > 1
    asks = f"{line}\n{conv.lines[0].get('text')}" if picked and line else line
    background = ThreadPoolExecutor(max_workers=1)
    sheet = os.path.join(ctx.home, "workouts", "research", "daily", f"{today}-feeds.md")
    # the check-in is answered (or, a set-up listener's workout request from the page's sentence, needs none):
    # research begins now, while the model reads
    begin = not first or (agent.intent(asks) == "workout" and not agent.needs_setup(ctx.home))
    if begin and not deps.topics and not record and not os.path.exists(sheet):   # a Record press writes nothing
        deps.feeds = agent.start_feeds(deps, background)
    try:
        context = None
        if deps.topics:   # what a topics job reads, in place of step 1
            context = agent.topics_context(ctx.home)
        elif first and line:
            try:
                context = agent.prefetch(deps, asks)
            except Exception as e:  # noqa: BLE001 - without it the model reads step 1 itself
                log.failure(f"job {ctx.job_id} prefetch failed", e)
        if picked:
            deps.requested = str(conv.lines[0].get("text") or "")
            said = agent.answered_before(str(conv.lines[0].get("text")), str(conv.lines[1].get("text")))
            context = f"{context}\n\n{said}" if context else said
        if ctx.args.get("photos") and not kit:   # sent, but swept before the turn began (an hour in the queue)
            note = ("The listener sent photos of their kit with this message, but they weren't kept long enough to "
                    "reach you. Say so in a line and ask them to add them again, or to list the kit.")
            context = f"{context}\n\n{note}" if context else note
        if deps.later and not deps.scheduled_run and first:   # the page's picked time, said plainly for the check-in
            note = (f"This workout is for later: {turns.said_when(deps.later.get('local', ''))}, the listener's time. Do the "
                    "check-in now; once nothing's left to ask, call schedule_workout and end your turn with the plan "
                    "in a line. The brief, the research and the script come fifteen minutes before their time.")
            context = f"{context}\n\n{note}" if context else note
        began = time.monotonic()
        if conv.history is None and deps.topics and agent.BARE_TOPICS.search(line or ""):
            outcome = agent.opener_turn(line)   # "What's on your mind?": no model request to ask it
        else:
            outcome = agent.run_turn(model, deps, conv.history, line, answer, context=context, kit=kit)
        u = outcome.usage
        log.event(f"worker: job {ctx.job_id} turn {time.monotonic() - began:.1f}s, {u.get('requests')} model requests, "
                  f"{u.get('input_tokens')} tokens in, {u.get('output_tokens')} out, {u.get('searches', 0)} web searches"
                  + (f", ${float(ctx.meter.usd):.4f} over {ctx.meter.replies} priced replies" if ctx.meter is not None
                     else ""))
    except agent.TurnError as e:
        keep_clips()
        raise _Stop({agent.NOT_OPEN: ANSWER_NOT_OPEN, agent.TIMED_OUT: TOO_LONG,
                     agent.STOPPED: ctx.why_stopped()}.get(e.reason, CANT_FINISH)) from None
    except UsageLimitExceeded:
        keep_clips()
        raise _Stop(TOO_LONG) from None
    except Exception as e:  # noqa: BLE001 - a provider's failure; only explain's words go anywhere
        log.failure(f"job {ctx.job_id} turn stopped", e)
        keep_clips()
        raise _writer_stop(ctx, e) from None
    finally:
        background.shutdown(wait=True)   # feeds writes into the folder: done before it's harvested or removed
    return outcome


def _persist(ctx: Ctx, conv: conversations.Conversation, inputs: TurnInputs, outcome, kept: list[dict],
             kept_paths: set[str]) -> dict:
    """What the turn leaves: its clips and audio kept, the conversation as it now stands saved when the job is marked
    done (ctx.on_done), and the folder's changes handed back to be written in that same transaction."""
    from .. import agent
    deps, clips, written = inputs.deps, inputs.clips, inputs.written
    if clips.clips is not None:
        ctx.retrying(lambda: _save_clips(ctx, clips.clips))
    lines = conv.lines if outcome.reply is None else _agent_line(conv, outcome.reply)
    kept.extend(ctx.retrying(lambda: _keep_audio(ctx, written, kept_paths)))
    for audio in kept:
        lines = lines + [{"role": "agent", "text": "", "audio": audio}]
    later = conv.later
    if deps.schedule and not deps.scheduled_run:   # the check-in is done: the plan's estimate, for Schedule it
        later = dict(conv.later or {}, **deps.schedule)
    elif deps.scheduled_run:   # written (and recorded, or priced for the Record button): the page opens it on return
        later = dict({k: v for k, v in (conv.later or {}).items() if k in ("at", "local", "due")}, done=True)
    done = dataclasses.replace(conv, state="waiting" if outcome.question else "idle", later=later,
                               history=outcome.history_json, lines=lines, question=outcome.question,
                               plan=outcome.plan, stem=outcome.stem, offer=deps.offer, asked=agent.asks(outcome.reply),
                               coach=deps.coach and not deps.coach_done)   # as returned: None after a failed brief

    def save_turn() -> None:
        if not conversations.save(ctx.conn, ctx.uk, done, conv.version):
            raise RuntimeError("the conversation moved on")   # complete rolls back; the job fails

    ctx.on_done = save_turn
    ctx.on_lost = lambda error: _fail_conversation(ctx, conv, error, kept)
    ctx.save(folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK), inputs.base)
    return {"conversation_id": conv.id, "state": done.state}
