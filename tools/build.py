"""One step from draft to deliverables, in one process: lint and export the .txt, check the draft against its
menu, render the .mp3, copy it to the phone.

Run it as ./harmonicfitness build.

    ./harmonicfitness build <draft> "<name>" [--coach <name>] [--route <route>] [--lint-only] [--follow] [--web] [render options]
    ./harmonicfitness build me/workouts/2026-10-19-bench-25/2026-10-19-bench-25.draft.txt "Workout 2026-10-19 Bench 25 min"

Writes <name>.txt and <name>.mp3 in the draft's workout folder (me/workouts/<stem>/), or in
me/workouts/checks/ for the smoke test and any draft outside one (the context folder is HARMONICFITNESS_HOME
if set). The draft is read once: the lint, the menu check and the render all see the same text, so
nothing can slip in between them. Stops after the lint if it finds issues (fix and rerun). --lint-only
skips rendering. Without --coach, uses the coach used last; without --route (or --engine, its older name), the first route in the
profile's render list that works on this computer (local, or a cloud voice with its key in me/.env). After
a render, copies the MP3 to each deliver_to folder that exists and, once every copy matches, removes the
local MP3.

The menu: every draft but the smoke test (knowledge/smoke-test.draft.txt, known by its place) needs the
menu ./harmonicfitness brief --save wrote beside it, from today and from health.md as it stands; the build stops
on a movement that isn't on it, a menu from another day or one made before health.md changed, and --lint-only
holds the draft to it just as strictly, so a clean lint means the build's menu check passes too (a draft checked
ahead of its day needs a brief written with the same --today).

--retime places the draft's time checks before the lint reads them (tools/retime.py): "ten seconds left" and
"halfway" made true with fixed holds where the segment has the room, and a time check that can't be made true
taken out when its sentence says nothing else. It rewrites the draft, and the lint, the menu check and the render
see the rewritten text; no word of a story, a cue or a movement changes.

--join, after --fill, has each lone one-sentence paragraph spoken with the paragraph beside it (tools/rejoin.py):
Phonon reads a sentence alone too fast. Only a plain paragraph break goes, never one beside a marker, a [reps] set
or a story, nor in a segment whose breaks take its spare time; no word changes, a segment the lint likes less goes
back as written, and a web coach's draft is left alone.

A block draft (its header says `clock: blocks`) is held to its plan, never to its wording: before the lint, whatever the
flags, code takes out the cues and times it says itself (blocks.tidy) and makes the rest ready to record (mend.py),
cutting a sentence that isn't safe for them or runs over and saying what the welcome left out. Its total is the sum of
its blocks. --names, --retime and --fill leave it alone. --join joins only lines of one role.

--follow renders ahead while the draft is still being written: it keeps the voice model loaded,
renders each new or edited paragraph as it appears in the draft, and stops when the full build starts
(which then renders only what's left), or after --idle seconds with nothing new. --clips-only renders
what the draft holds now, once. Neither lints, writes an MP3 or copies, and neither runs on a cloud
voice, where every re-render would be billed.

--web also makes the web copy: the MP3 at a speech bitrate in parts of at most 14 MB, and a player page
(tools/webcopy.py). It's on by default in a Claude Code cloud session, where it replaces the copy to a
delivery folder (--no-web turns it off, and the MP3 then stays in the workout folder). The build record,
<name>.build.json, says where the MP3 went.

--tolerance <fraction> sets how far the total may run off plan, for the lint and the render alike
(default five percent).

Exit codes (tools/cli.py): 0 done, 1 issues to fix, 2 the rendered total ran more than the tolerance
off plan (the MP3 is still delivered, as it is; for the smoke test, nothing is measured), 3 the coach's pace hasn't been measured on this route yet
(render the smoke test with them first, which measures it, or pass --allow-estimated), 4 a cloud voice
service refused the key, the payment or the quota, 64 the command was wrong (a mistyped option, an
unknown coach, a missing draft, rendering ahead on a cloud voice): fix the command, not the draft; 70 a
bug in the engine (its traceback goes to stderr and the build log): nothing to fix in the draft. A
default web coach with no voice yet (pending) is made (./harmonicfitness coaches make) once the lint and the
menu check pass, never with --lint-only. The render's chatter (model loading, errors) goes to
me/workouts/.logs/<name>.log with the engine's own lines, and its last lines print on a failure. Every
full build (not --lint-only, --follow or --clips-only) leaves one outcome line in builds.jsonl.

run_build(BuildOptions(...)) is the same build without a command line.
"""
import contextlib
import dataclasses
import datetime as dt
import filecmp
import hashlib
import json
import os
import re
import shutil
import sys
import traceback
import uuid
from dataclasses import dataclass, field
from typing import List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cli  # noqa: E402
import errors  # noqa: E402
import draft  # noqa: E402
import fileio  # noqa: E402
import paths  # noqa: E402
import workouts  # noqa: E402


LOG_KEEP = 1_000_000   # bytes: a build log past this starts over, its older lines kept once in <name>.log.1
LOG_TAIL = 64_000      # bytes of the log read back to show its last lines on a failure
CACHE_NOTE = 2 << 30   # bytes: past this, a build mentions ./harmonicfitness cache prune


class _Tee:
    """sys.stdout for a block of the build: what the engine prints reaches the terminal as before and the
    build log too, so the log tells the whole story beside the libraries' chatter."""

    def __init__(self, stream, log):
        self.stream, self.log = stream, log

    def write(self, s):
        n = self.stream.write(s)
        try:
            self.log.write(s)
            self.log.flush()
        except (OSError, ValueError):
            pass
        return n

    def flush(self):
        self.stream.flush()

    def __getattr__(self, attr):   # fileno, isatty, encoding...: the terminal's
        return getattr(self.stream, attr)


@contextlib.contextmanager
def log_to(path, name, build_id=None, verbose=False):
    """Send everything written to the standard error descriptor to the build log for the block: the engines'
    native libraries write there, not to Python's sys.stderr, so the descriptor itself is pointed at the log
    (and back afterwards). What the engine prints (sys.stdout) goes to the terminal and the log alike. The log
    is appended to, with a dated line naming the build, so two builds of one name both keep it. With
    `verbose`, the chatter stays on the terminal, and the log gets that line and the engine's own lines."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        if os.path.getsize(path) > LOG_KEEP:
            os.replace(path, path + ".1")
    except OSError:
        pass
    with open(path, "a", encoding="utf-8") as log:
        log.write(f"--- {dt.datetime.now().isoformat(timespec='seconds')} build {name}"
                  + (f" ({build_id})" if build_id else "") + "\n")
        log.flush()
        saved_out = sys.stdout
        sys.stdout = _Tee(saved_out, log)
        try:
            if verbose:
                yield
                return
            sys.stderr.flush()
            saved = os.dup(2)
            try:
                os.dup2(log.fileno(), 2)
                yield
            finally:
                try:
                    sys.stderr.flush()
                except (OSError, ValueError):
                    pass
                os.dup2(saved, 2)
                os.close(saved)
        finally:
            sys.stdout = saved_out


def show_log(log):
    print(f"--- last lines of {log}:", file=sys.stderr)
    with open(log, "rb") as f:
        f.seek(max(0, os.path.getsize(log) - LOG_TAIL))
        tail = f.read().decode("utf-8", "replace")
    print("".join(tail.splitlines(keepends=True)[-20:]), end="", file=sys.stderr)


def delivery_plan(remote, web, deliver_to, client=False):
    """Where a finished MP3 goes, decided from where the build runs (`remote`: Claude Code on the web), whether
    a web copy was made and the delivery folders found here. Pure: {"copy_to": folders to copy into,
    "remove_local": whether to remove the MP3 now, "record": the record's delivery fields when no copy is made
    (None when the copies decide them), "note": what to tell the listener, with {out} for the workout folder}.
    `client`: the web client (HARMONICFITNESS_WEB) uploads the MP3 itself, so it is kept, whatever else holds."""
    if client:
        return {"copy_to": [], "remove_local": False, "note": None,
                "record": {"delivered_to": [], "kept_local": True, "reason": workouts.WEB_CLIENT_KEPT}}
    if remote and web:   # no folder syncs to a phone from there: the web copy is the delivery
        return {"copy_to": [], "remove_local": True, "note": None,
                "record": {"delivered_to": [], "kept_local": False,
                           "reason": "a Claude Code cloud session: the web copy and player page are the delivery"}}
    if remote:
        return {"copy_to": [], "remove_local": False,
                "note": "The MP3 is in {out} (no web copy was asked for, and no folder syncs from here).",
                "record": {"delivered_to": [], "kept_local": True,
                           "reason": "a Claude Code cloud session with --no-web: the MP3 stays in the workout folder"}}
    if not deliver_to:
        return {"copy_to": [], "remove_local": False, "note": "The MP3 is in {out}",
                "record": {"delivered_to": [], "kept_local": True, "reason": "no delivery folder on this computer"}}
    return {"copy_to": list(deliver_to), "remove_local": False, "note": None, "record": None}


def deliver(mp3, out_dir, folders, say=print, keep_local=False):
    """Copy the MP3 into every delivery folder in `folders`; remove the local one once all match, unless
    `keep_local` (keep_mp3: the newest stay in the workout folder, for sync to send to the web app).
    Returns what happened, for the build record: {"delivered_to": [...], "kept_local": bool, "reason": str},
    the reason naming each folder that failed and why (a full disk, a permission, an offline sync folder)."""
    done, failed = [], []
    for dest in folders:
        target = os.path.join(dest, os.path.basename(mp3))
        part = target + ".part"   # a synced folder never sees a half-copied MP3 under its real name
        why = ""
        try:
            shutil.copyfile(mp3, part)
            ok = filecmp.cmp(mp3, part, shallow=False)
            if ok:
                os.replace(part, target)
            else:
                why = "the copy didn't match"
        except OSError as e:
            ok, why = False, e.strerror or str(e) or type(e).__name__
        finally:
            try:
                if os.path.exists(part):
                    os.remove(part)
            except OSError:
                pass
        if ok:
            done.append(dest)
            say(f"Copied to {dest}/{os.path.basename(mp3)}")
        else:
            failed.append(f"{dest}: {why}")
            say(f"Couldn't copy to {dest}: {why}; the MP3 is in {paths.show(out_dir)}")
    if folders and not failed and keep_local:
        return {"delivered_to": done, "kept_local": True, "reason": "keep_mp3: kept for sync with the web app"}
    if folders and not failed:
        os.remove(mp3)
        say(f"Removed the local copy; the text and build record stay in {paths.show(out_dir)}")
        return {"delivered_to": done, "kept_local": False, "reason": ""}
    if not folders:
        say(f"The MP3 is in {paths.show(out_dir)}")
        return {"delivered_to": [], "kept_local": True, "reason": "no delivery folder on this computer"}
    return {"delivered_to": done, "kept_local": True, "reason": "couldn't copy to " + ", ".join(failed)}


def note_in_record(mp3, fields):
    """Merge `fields` into the MP3's <name>.build.json, which the render wrote. Returns the record, or None
    when it can't be read."""
    path = workouts.record_path(mp3)
    try:
        rec = fileio.read_json(path)
    except (OSError, errors.ContextError) as e:
        print(f"Couldn't add where the MP3 went to {paths.show(path)}: {e}", file=sys.stderr)
        return None
    rec.update(fields)
    fileio.atomic_write(path, json.dumps(rec, indent=1) + "\n")
    return rec


def web_copy(mp3, name, out_dir, say=print):
    """The speech-bitrate parts and the player page (tools/webcopy.py). Returns (parts, page)."""
    import webcopy
    parts = webcopy.make(mp3, name, out_dir)
    page = webcopy.page(name, parts, os.path.join(out_dir, f"{name}.player.html"))
    say(f"Web copy: {paths.show(page)}, with " + ", ".join(os.path.basename(p) for p in parts))
    return parts, page


@dataclass(frozen=True)
class BuildOptions:
    """One build's flags, as ./harmonicfitness build takes them (see the module's docstring)."""
    draft: str
    name: str
    coach: Optional[str] = None
    engine: Optional[str] = None
    lint_only: bool = False
    names: bool = False
    retime: bool = False
    fill: bool = False
    join: bool = False
    allow_estimated: bool = False
    follow: bool = False
    clips_only: bool = False
    idle: Optional[float] = None
    web: bool = False
    no_web: bool = False
    tolerance: float = draft.TOTAL_TOLERANCE
    seed: int = 42
    no_chime: bool = False
    no_check: bool = False
    verbose: bool = False
    max_chars: Optional[int] = None
    today: Optional[dt.date] = None

    @property
    def full(self):
        """A build meant to make an MP3: each one leaves exactly one outcome line in builds.jsonl. A lint-only
        run is a writer's check, and rendering ahead makes no MP3."""
        return not (self.lint_only or self.follow or self.clips_only)

    @classmethod
    def from_args(cls, args):
        return cls(**{f.name: getattr(args, f.name) for f in dataclasses.fields(cls)})


@dataclass
class BuildResult:
    """What a build ended with: its exit code, the MP3's build record as delivered (None when no MP3 was made
    or its record can't be read) and every line it said, in order (printed as they were said)."""
    code: int
    record: Optional[dict] = None
    lines: List[str] = field(default_factory=list)


class _Trail:
    """One build's state as it runs: its id, the stage it's at and its outcome line. Every exit of a full build
    leaves exactly one outcome line in builds.jsonl ("stopped", "measured" or "delivered"), carrying its
    build_id, as its record, its failed line and its log header do."""

    def __init__(self, opts, say, log, draft_sha256, fail=None):   # log None: no log yet (run_build's checks)
        self.opts, self.log, self.draft_sha256 = opts, log, draft_sha256
        self.build_id = uuid.uuid4().hex[:12]
        self.stage = "start"
        self.lines = []
        self.noted = False
        self._say = say
        self._fail = fail or say

    def say(self, line=""):
        self.lines.append(line)
        self._say(line)

    def fail(self, line):
        """The line that says why the build stopped: on stderr from the command line (cli.run's rule for every
        failure summary), in the lines all the same."""
        self.lines.append(line)
        self._fail(line)

    def note(self, event, **fields):
        if self.opts.full and not self.noted:
            import records
            records.note(event, build_id=self.build_id, name=self.opts.name, **fields)
        self.noted = True

    def stopped(self, reason, stage=None, **fields):
        self.note("stopped", stage=stage or self.stage, reason=reason, draft=paths.show(os.path.abspath(
            self.opts.draft)), draft_sha256=self.draft_sha256, **fields)

    def crashed(self, e):
        """Any exception, at any stage: its traceback (a bug's) or its message into the build log, the stop in
        builds.jsonl, the log's closing line, and the log's end shown after a failed render or design (a design
        interrupted too: a voice it saved at the service is named there)."""
        import redact
        interrupted = isinstance(e, KeyboardInterrupt)
        known = isinstance(e, SystemExit) or getattr(e, "exit_code", None) is not None
        reason = "interrupted" if interrupted else _reason(e)
        self._log_line(f"--- build {self.opts.name} ({self.build_id}) stopped at {self.stage}: {reason}\n"
                       + ("" if known or interrupted else redact.scrub(traceback.format_exc())))
        self.stopped(reason)
        self.end(exit_code(e))
        ahead = self.opts.follow or self.opts.clips_only
        if not self.opts.verbose and self.log and os.path.exists(self.log) and (
                ahead or (self.stage == "render" and not interrupted) or self.stage == "design"):
            show_log(self.log)

    def end(self, code):
        """The build's closing line in its log, `--- end <build_id> <stage> <code>`, so each build's part of the
        shared log is bracketed (its opening line names the build_id too). Only a build that wrote to the log: a
        lint-only run leaves no section to close."""
        if not self.log:
            return
        try:
            with open(self.log, encoding="utf-8", errors="replace") as f:
                opened = f"({self.build_id})" in f.read()   # the log starts over past LOG_KEEP: a small read
        except OSError:
            return
        if opened:
            self._log_line(f"--- end {self.build_id} {self.stage} {code}\n")

    def _log_line(self, text):
        if not self.log:   # a build stopped before its name was known to be safe has no log
            return
        try:
            os.makedirs(os.path.dirname(self.log), exist_ok=True)
            with open(self.log, "a", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass


def exit_code(e):
    """The exit code cli.run gives what a build raised (130 for Ctrl-C, 70 for a bug)."""
    if isinstance(e, KeyboardInterrupt):
        return 130
    if isinstance(e, cli.Usage):
        return cli.USAGE
    if isinstance(e, SystemExit):
        return e.code if isinstance(e.code, int) else (cli.OK if e.code is None else cli.ISSUES)
    code = getattr(e, "exit_code", None)
    return cli.BUG if code is None else code


def resolve_voice(opts):
    """(coach, route) for the build: the coach named, else the one used last (context.py stops here, with the
    fix, if the context folder needs migrating); the route the coach's own service, else --engine, else the
    first in the profile's render list that works here. Resolved once, for the lint and the render alike."""
    import coachpick
    import context
    coach = coachpick.coach(opts.coach)
    if coach is None:
        raise errors.CoachError("No coach found: the ten local coaches ship in coaches/ (git pull), and a web coach "
                                "comes from the coach skill.")
    # a lint sends nothing, so a web coach's lint runs at its pace without the service's key (a writer checking a
    # draft on a computer without the key was refused, 2026-11-02)
    return coach, coachpick.pick(context.render_preferences(), coach, override=opts.engine,
                                 need_key=not opts.lint_only)


def profile_bed():
    """Whether the listener's settings turn the pulse bed on (context.bed); off when there's no profile."""
    import context
    if not os.path.isfile(paths.PROFILE):
        return False
    return context.bed(context.profile())


USUAL_REP_SECONDS = 3   # the catalog's most common seconds_per_rep: a set whose movement can't be told apart


def rep_timer(cat, declared=()):
    """For the lint: a [reps N] marker's (seconds a rep, what to call the movement), at the seconds a rep the
    brief shows, from the movement named last before it in its segment, else in its label, else the one declared
    movement whose main word (press, squat, row) the segment says; else the usual rep's seconds, said as a guess.
    (None, why) for a timed movement, whose work is holds, not reps."""
    import brief
    import catalog
    import menu
    import sessions
    pace = sessions.load().rep_pace
    usual = round(USUAL_REP_SECONDS * pace * 4) / 4
    mine = [m for m in (catalog.resolve(cat, name) for name in declared) if m]

    def timer(label, before):
        for text in (before, label):
            hits = [mid for mid, _, _ in menu.mentions(cat, text) if mid in cat.movements]
            if hits:
                return per_rep(cat.movements[hits[-1]])
        said = catalog.fold(f"{label} {before}")
        found = [m for m in mine if re.search(rf"\b{re.escape(m.name.split()[-1].lower())}(?:e?s)?\b", said)]
        if len(found) == 1:
            return per_rep(found[0])
        return usual, "a movement the segment doesn't name (timed at the usual rep; name it for its own)"

    def per_rep(m):
        if m.measure != "reps" or not m.seconds_per_rep:
            return None, f"{m.name} is timed, not counted: give its work as [hold Ns], not reps"
        return brief.rep_seconds(m, pace), m.name
    return timer


def lint(segments, voice, opts, text):
    """The lint's report of a parsed draft for `voice`, as this build's flags and the listener's settings have it."""
    import catalog
    import tts_build
    if "kind" in segments[0]:
        return lint_blocks(segments, voice, opts)
    return tts_build.lint(segments, voice, total_tolerance=opts.tolerance, chime=not opts.no_chime,
                          max_chars=opts.max_chars, bed=profile_bed(), rep_timer=rep_timer(catalog.default(), draft.declared(text)))


def lint_blocks(segments, voice, opts):
    """The report of a block draft (draft.parse): each block's words and talk against its room, blocks.check's issues, and
    every character recording it may send. Its length is the sum of its blocks, so its total is never off."""
    import blocks
    import counts
    import tts_build
    from voices import pace
    rate, exact = pace(voice)
    rows = []
    talk, share = blocks.talking(segments, voice, profile_bed())
    ranges, closings = blocks.word_ranges(segments, voice, profile_bed()), blocks.closings(segments, voice)
    for n, (seg, (least, most), closing, (spoken, room)) in enumerate(zip(segments, ranges, closings, talk), 1):
        words = {extra: tts_build.word_count([(0, line.text) for line in blocks.lines(seg)
                                              if (line.role == "extra") == extra]) for extra in (False, True)}
        rows.append(tts_build.Row(n, seg["label"], seg["seconds"], words[False], most, extra=words[True],
                                  empty=blocks.unwritten(seg, least), least=least, closing=closing,
                                  spoken=spoken, room=room))
    issues, notes = blocks.check(segments, voice, profile_bed())
    for n, issue in issues:
        rows[n - 1].clip_issues.append(issue)
    for n, note in notes:
        rows[n - 1].soft.append(note)
    report = tts_build.Report(rows, False, tts_build.sample_wpm(voice, rate), voice, rate, exact, blocks=True,
                              predicted=sum(seg["seconds"] for seg in segments), total_tolerance=opts.tolerance,
                              talking=share)
    report.price(counts.block_speech(segments, voice), opts.max_chars, counts.AGAIN)
    return report


def renamed(b, text):
    """(`text` with each movement's short name said in full, what was done in a line): --names, before --retime.
    Written again only when it changed, as retimed() does."""
    import catalog
    import shortnames
    new, n = shortnames.expand(catalog.default(), text)
    if new != text:
        fileio.atomic_write(b.opts.draft, new)
        b.draft_sha256 = hashlib.sha256(new.encode("utf-8")).hexdigest()
    return new, shortnames.said(n)


def retimed(b, text, voice):
    """(`text` with its time checks placed by code, what was done in a line): --retime, before the lint. The
    draft's file is written again only when a word of it changed, and the build's hash is the new text's."""
    import retime
    new, tally = retime.retime(text, lambda segments: lint(segments, voice, b.opts, text), profile_bed())
    if new == text:
        return text, ""
    fileio.atomic_write(b.opts.draft, new)
    b.draft_sha256 = hashlib.sha256(new.encode("utf-8")).hexdigest()
    return new, retime.said(tally)


def tidied(b, text, voice):
    """(a block draft's `text` without the cues and times code says itself, and made ready to record (mend.py), what was
    done in lines): before the lint. Written again only when it changed, as retimed() does."""
    import blocks
    import catalog
    import mend
    new, line = blocks.tidy(text)
    new, done = mend.mend(new, catalog.default(), _readable_menu(b.opts.draft), voice, profile_bed(),
                          mend.missed(b.opts.draft))
    line = "\n".join(filter(None, [line, "Mended: " + "; ".join(done) + "." if done else ""]))
    if new != text:
        fileio.atomic_write(b.opts.draft, new)
        b.draft_sha256 = hashlib.sha256(new.encode("utf-8")).hexdigest()
    return new, line


def filled(b, text, voice):
    """(`text` with its short segments held by code's quiet, what was done in lines): --fill, after --retime and
    before the lint. Written again only when it changed, as retimed() does."""
    import fill
    new, tally = fill.fill(text, lambda segments: lint(segments, voice, b.opts, text), profile_bed())
    if new != text:
        fileio.atomic_write(b.opts.draft, new)
        b.draft_sha256 = hashlib.sha256(new.encode("utf-8")).hexdigest()
    return new, fill.said(tally)


def joined(b, text, voice):
    """(`text` with each lone sentence spoken with the paragraph beside it, what was done in a line): --join, after
    --fill and before the lint. Written again only when it changed, as retimed() does."""
    import rejoin
    from voices import clip_seconds
    new, n, back = rejoin.rejoin(text, lambda segments: lint(segments, voice, b.opts, text),
                           lambda clip: clip_seconds(clip, voice) <= draft.MAX_CLIP, voice)
    if new != text:
        fileio.atomic_write(b.opts.draft, new)
        b.draft_sha256 = hashlib.sha256(new.encode("utf-8")).hexdigest()
    return new, rejoin.said(n, back)


def gate(segments, voice, opts, text, smoke):
    """(issues, warnings, report): the lint's report for `voice`, and the menu check's issues and warnings. The
    smoke test exists to measure a voice: it needs no menu. Every other draft is held to its menu, from today
    and today's health.md, a lint-only run as strictly as the build, so a clean lint means the build's menu
    check passes too."""
    import catalog
    import menu
    report = lint(segments, voice, opts, text)
    issues, warnings = ([], []) if smoke else menu.gate(catalog.default(), opts.draft, text, segments,
                                                         today=opts.today.isoformat() if opts.today else None)
    return issues, warnings, report


def _readable_menu(draft_path):
    """The menu beside the draft for the build's warnings, or {} when there's none or it can't be read or isn't
    shaped like one: the menu check (gate) has already named that as an issue, and the build stops on it below."""
    import menu
    try:
        got = menu.load(draft.menu_path(draft_path))
    except (OSError, errors.ContextError):
        return {}
    return got if got and not menu.validate(got) else {}


def run_build(opts, say=print, fail=None):
    """Lint, check against the menu, render and deliver one draft (see the module's docstring). Returns a
    BuildResult; a stop the listener or the writer must act on is raised, as cli.run maps it, after the build's
    outcome line is written. `say` takes the report's lines and `fail` the one saying why it stopped (default:
    stderr when `say` is print, else `say`)."""
    if fail is None:
        fail = (lambda line: print(line, file=sys.stderr)) if say is print else say
    b = _Trail(opts, say, None, None, fail)   # no log until the name is known to be safe to join into a path
    try:
        text = _start(b)
    except BaseException as e:   # a stop before the build began: its outcome line, and no log section to open
        try:   # (with no context folder at all, nowhere to note it: a fresh clone gains no me/ from a failed build)
            if os.path.isdir(paths.HOME):
                b.stopped("interrupted" if isinstance(e, KeyboardInterrupt) else _reason(e))
        except Exception:   # noting the stop must never hide what stopped it
            pass
        raise
    try:
        result = _run(b, text)
    except BaseException as e:
        try:
            b.crashed(e)
        except Exception:   # noting the stop must never hide what stopped it
            pass
        raise
    b.end(result.code)
    return result


def _reason(e):
    """Why a build stopped, as its outcome line and its log say it: the message, keys scrubbed."""
    import redact
    return redact.scrub(str(e) or type(e).__name__)[:300]


def _start(b):
    """The checks before a build begins, each a stop with its outcome line (run_build): a name that can be a file
    name, a draft and a profile. Then the one read of the draft (the lint, the menu check and the render all see
    this text), the build's log and the draft's hash set on the trail."""
    opts = b.opts
    name = workouts.safe_name(opts.name)   # before any path is joined from it (exit 64)
    out = os.path.abspath(workouts.out_dir(opts.draft))
    if os.path.dirname(os.path.abspath(os.path.join(out, f"{name}.mp3"))) != out:
        raise errors.UsageError(f"The name would write outside {paths.show(out)}: {name!r}")
    if not os.path.isfile(opts.draft):
        raise errors.UsageError(f"No draft at {opts.draft}")
    if not os.path.isfile(paths.PROFILE):
        raise errors.ContextError(f"No profile at {paths.PROFILE}. Run ./harmonicfitness setup first (it copies "
                                  "me.example/ to me/).")
    with open(opts.draft, encoding="utf-8") as f:
        text = f.read()
    b.log = os.path.join(paths.LOGS, f"{name}.log")
    b.draft_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text


def _run(b, text):
    opts = b.opts
    b.stage = "parse"
    segments = draft.parse(text)
    smoke = draft.is_smoke(opts.draft)
    out_dir = workouts.out_dir(opts.draft)

    import personas
    import render
    import tts_build
    import voices
    b.stage = "coach"
    coach, route = resolve_voice(opts)
    os.makedirs(paths.LOGS, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    if opts.clips_only or opts.follow:
        if draft.is_blocks(text):
            b.fail(f"{'--follow' if opts.follow else '--clips-only'} is off for a block draft: which of its lines are "
                   "spoken is known only once the clips are. Run the full build once the lint passes.")
            return BuildResult(cli.USAGE, None, b.lines)
        if route != "local":
            b.fail(f"Rendering ahead is off for a cloud voice ({route}): every re-render would be billed. Run the "
                  "full build once the lint passes.")
            return BuildResult(cli.USAGE, None, b.lines)
        b.stage = "render-ahead"
        voice = personas.voice_for(coach, route)
        if voice.get("backend") in ("remote", "cloud"):
            b.fail(f"Rendering ahead is off for {coach.name} here: the site's voice service "
                   "speaks them, a whole build at a time. Run the full build once the lint passes.")
            return BuildResult(cli.USAGE, None, b.lines)
        with log_to(b.log, opts.name, b.build_id, opts.verbose):   # no lint, no MP3
            if opts.follow:
                render.follow(voice, opts.draft, seed=opts.seed, check=not opts.no_check,
                              **({"idle": opts.idle} if opts.idle else {}))
            else:
                render.clips(voice, segments, seed=opts.seed)
        return BuildResult(cli.OK, None, b.lines)

    # A default web coach ships with no voice (pending): the lint and the menu check run first at its
    # estimated pace, and only a draft that passes them has the voice designed and saved (paid), below.
    b.stage = "pace"
    voice = personas.voice_for(coach, route, pending=bool(coach.pending))
    if not smoke and not opts.lint_only and not coach.is_web and not opts.allow_estimated and not voices.pace(voice)[1]:
        b.fail(f"{coach.name}'s speaking rate hasn't been measured on {route} yet, so this draft's timing is a guess.\n"
              "Render the smoke test with them first, which measures it, then rerun:\n"
              f'  ./harmonicfitness build {paths.show(paths.SMOKE_DRAFT)} "smoke-test" --coach "{coach.name}" --engine {route}\n'
              "(or pass --allow-estimated to render anyway)")
        b.stopped(f"{coach.name} isn't measured on {route}")
        return BuildResult(cli.UNMEASURED, None, b.lines)

    named = ""
    clocked = "kind" in segments[0]   # a block draft: code places its times and its quiet as it records
    if opts.names and not smoke and not clocked:   # a movement's short name said in full, where one declared movement it ends
        b.stage = "names"
        text, named = renamed(b, text)
        segments = draft.parse(text)
    placed = ""
    if clocked and not smoke:
        b.stage = "retime"
        text, placed = tidied(b, text, voice)
        segments = draft.parse(text)
    if opts.retime and not smoke and not clocked:   # a time said where it's untrue: placed or taken out, then linted
        b.stage = "retime"
        text, placed = retimed(b, text, voice)
        segments = draft.parse(text)
    held = ""
    if opts.fill and not smoke and not clocked:   # a segment short of words held to its seconds, with quiet
        b.stage = "fill"
        text, held = filled(b, text, voice)
        segments = draft.parse(text)
        if opts.retime and "evened the sides" in held:   # the holds that evened a set move its time checks
            text, again = retimed(b, text, voice)
            placed = "\n".join(x for x in (placed, again) if x)
            segments = draft.parse(text)
    rejoined = ""
    if opts.join and not smoke:   # a lone sentence spoken with its neighbour: Phonon reads one alone too fast
        b.stage = "join"
        text, rejoined = joined(b, text, voice)
        segments = draft.parse(text)
    b.stage = "lint"
    issues, warnings, report = gate(segments, voice, opts, text, smoke)
    b.say("\n".join(tts_build.render_report(report)))
    if named:
        b.say("\n" + named)
    if placed:
        b.say("\n" + placed)
    if held:
        b.say("\n" + held)
    if rejoined:
        b.say("\n" + rejoined)
    if not smoke:
        import catalog
        import menu
        import repeats
        b.say("\n".join(menu.report_lines(opts.draft, issues, warnings, len(draft.declared(text)))))
        cues = frozenset(repeats._norm(c) for c in menu._cue_sentences(catalog.default()))
        again = repeats.repeats(opts.draft, text, cues)
        if again:   # a warning, never an issue: the sessions shouldn't sound like a template
            b.say("\nSaid before, in the last workouts:\n" + "\n".join(f"  warning: {w}" for w in again))
        seen = repeats.seen_claims(text)
        if seen:   # a warning: praise for what the coach can't have seen
            b.say("\nThe coach can't see them:\n" + "\n".join(f"  warning: {w}" for w in seen))
        piled = repeats.stacked_stories(text)
        if piled:   # a warning: stories piled into one rest
            b.say("\nStories stacked:\n" + "\n".join(f"  warning: {w}" for w in piled))
        figures = repeats.crowded_figures(text)
        if figures:   # an issue: a list of numbers read out isn't something an ear can follow mid-set
            b.say("\nToo many figures for the ear:\n" + "\n".join(f"  {w}" for w in figures))
            issues = list(issues) + ([] if clocked else figures)   # in a block draft, a warning
        gaps = repeats.missing_patterns(catalog.default(), text, _readable_menu(opts.draft))
        if gaps:   # a warning: a whole-body session missing a main pattern
            b.say("\nWhole body:\n" + "\n".join(f"  warning: {w}" for w in gaps))
        rerun = repeats.same_movements(catalog.default(), opts.draft, text)
        if rerun:   # a warning: the same movements as a recent session
            b.say("\nVariety:\n" + "\n".join(f"  warning: {w}" for w in rerun))
        import content
        r = content.recipe()
        told, spoken = repeats.story_share(text)
        lean = repeats.story_balance(text, r.story_share,
                                     content.band(r, round(sum(s["seconds"] for s in segments) / 60)).in_work)
        if spoken or lean:   # a warning: a session of mostly instruction, against the content plan's balance
            b.say("\nBalance:" + (f"\n  stories {told / spoken:.0%} of the spoken words, the plan's aim about "
                                  f"{r.story_share:.0%}" if spoken else "")
                  + "".join(f"\n  warning: {w}" for w in lean))
    if issues:   # the lint's own issues listed above count too, so the work left isn't hidden behind one menu issue
        lint_left = f" and {report.problems} lint issue(s)" if report.problems and not smoke else ""
        b.fail(f"\n{len(issues)} menu issue(s){lint_left}. Fix and rerun. Nothing exported.")
        b.stopped(f"{len(issues)} menu issue(s){lint_left}", stage="menu")
        return BuildResult(cli.ISSUES, None, b.lines)
    problems = report.problems
    empty = [r.index for r in report.rows if r.empty]
    sets = sum(len(r.rep_issues) for r in report.rows if r.empty)
    if empty and sets and not smoke:   # a skeleton's sets out of shape: fixed before any words are written to them
        b.fail(f"\n{sets} issue(s) in the skeleton's sets (above): fix them, then build again.")
        b.stopped(f"{sets} issue(s) in the skeleton's sets", stage="lint")
        return BuildResult(cli.ISSUES, None, b.lines)
    if empty and not smoke:   # a skeleton, or a draft still being written: its budgets are the report
        b.fail("\nA skeleton, no words yet: write every segment to its budget, then build again."
               if not report.total_words else
               f"\n{len(empty)} segment(s) with no words yet (#{', #'.join(map(str, empty))}): write every segment to "
               "its budget, then build again.")
        b.stopped(f"{len(empty)} segment(s) with no words yet", stage="lint")
        return BuildResult(cli.ISSUES, None, b.lines)
    if problems and not smoke:
        b.fail(f"\n{problems} issue(s). Fix and rerun. Nothing exported.")
        b.stopped(f"{problems} lint issue(s)", stage="lint")
        return BuildResult(cli.ISSUES, None, b.lines)
    b.stage = "export"
    out_text, count = tts_build.export_text(segments)
    txt = os.path.join(out_dir, f"{opts.name}.txt")
    fileio.atomic_write(txt, out_text)
    b.say(f"\nExported {count} paragraphs to {paths.show(txt)}" + (f" despite {problems} issue(s)" if problems else ""))
    if opts.lint_only:
        return BuildResult(cli.OK, None, b.lines)
    if coach.pending:   # the draft passed: now the first build that needs this default designs its voice
        b.stage = "design"
        import audition
        import coachmake

        def warn(line):   # a voice left at the service: on the terminal, not only in the log (stderr is the log)
            b.say("  " + line)
            audition.stderr(line)
        with log_to(b.log, opts.name, b.build_id, opts.verbose):
            coachmake.make(coach.name, report=lambda line: b.say("  " + line), warn=warn)
        coach = personas.lookup(coach.name)   # the make wrote its voice
        voice = personas.voice_for(coach, route)
    return render_and_deliver(b, segments, voice, out_dir, smoke)


def render_and_deliver(b, segments, voice, out_dir, smoke):
    """Render the MP3, then: the smoke test is measured and kept (one off plan stops there), and a workout gets
    its web copy and goes where delivery_plan says, even when its total ran off plan, which is exit 2 after it's
    delivered. Returns the BuildResult."""
    import render
    opts = b.opts
    b.stage = "render"
    mp3 = os.path.join(out_dir, f"{opts.name}.mp3")
    quiet = []
    with log_to(b.log, opts.name, b.build_id, opts.verbose):   # model loading is chatty: it goes to the log,
        drift = render.run(segments, voice, mp3, seed=opts.seed,  # shown on any failure but drift
                           tolerance=opts.tolerance, no_chime=opts.no_chime, draft_path=opts.draft,
                           draft_sha256=b.draft_sha256, check=not opts.no_check,
                           build_id=b.build_id, max_chars=opts.max_chars, bed=profile_bed(), quiet=quiet)
    for n, label, secs, before in quiet:   # the lint checked predicted silences; these are the real ones
        b.say(f"warning: segment {n} ({label}) holds {secs:.0f}s of silence as rendered"
              + (f", after \"{' '.join(before.split()[:6])}...\"" if before else "")
              + "; the voice ran faster than predicted there, so give it a cue or fewer seconds next time")
    off = abs(drift) > opts.tolerance
    if off and smoke:   # a voice check off plan: the pace it measured is what's wrong, not the MP3
        b.fail(render.drift_message(drift, opts.tolerance))
        b.stopped(f"{drift:+.1%} of plan", stage="drift", drift=round(drift, 4))
        return BuildResult(cli.DRIFT, None, b.lines)
    if off:   # a workout off plan is still a workout: delivered as it is, and exit 2 says so
        b.fail(render.drift_message(drift, opts.tolerance))
    if smoke:   # a voice check, not a workout: no copy
        import records
        b.note("measured", voice=voice.get("name"), route=records.route(voice), drift=round(drift, 4))
        return BuildResult(cli.OK, None, b.lines)
    web = (opts.web or paths.REMOTE) and not opts.no_web
    record = {}
    if web:
        b.stage = "web-copy"
        parts, page = web_copy(mp3, opts.name, out_dir, say=b.say)
        record["web"] = {"page": os.path.basename(page), "parts": [os.path.basename(p) for p in parts]}
    b.stage = "deliver"
    folders, keep = [], 0
    if not (paths.REMOTE or paths.WEB):
        import context
        p = context.profile()
        _, folders = context.delivery_folders(p)
        missing = context.delivery_note(p)
        if missing:
            b.fail(missing)
        keep = context.keep_mp3(p)
    plan = delivery_plan(paths.REMOTE, web, folders, client=paths.WEB)
    if plan["remove_local"]:
        os.remove(mp3)
    if plan["note"]:
        b.say(plan["note"].format(out=paths.show(out_dir)))
    record.update(plan["record"] if plan["record"] is not None
                  else deliver(mp3, out_dir, plan["copy_to"], say=b.say, keep_local=keep > 0))
    # where it was made, for Logs and the books: the web app's worker, or this computer by name
    import context as ctx
    record["built_on"] = "web" if paths.WEB else ctx.computer_name()
    rec = note_in_record(mp3, record)
    if keep:   # the newest keep_mp3 stay here (this one among them); older ones go, their copies delivered already
        for gone in workouts.prune_mp3s(keep):
            b.say(f"Removed {paths.show(gone)} (keep_mp3 = {keep})")
    b.note("delivered", **{k: record.get(k) for k in ("delivered_to", "kept_local", "reason", "web")},
           drift=round(drift, 4) if off else None)
    b.stage = "done"
    cache_note(say=b.say)
    return BuildResult(cli.DRIFT if off else cli.OK, rec, b.lines)


def parser():
    ap = cli.ArgumentParser(prog="harmonicfitness build", allow_abbrev=False,
                            description="Lint a draft, check it against its menu, render it and copy the MP3.")
    ap.add_argument("draft", help="the draft (me/workouts/<stem>/<stem>.draft.txt)")
    ap.add_argument("name", help="the MP3's name, such as \"Workout 2026-10-25 Strength 25 min\"")
    ap.add_argument("--coach", help="the coach (default: the one used last, else your own, else a stand-in)")
    ap.add_argument("--route", "--engine", dest="engine", metavar="ROUTE",
                    help="the route: local, or a web service (default: the coach's own, or the profile's render "
                         "list); --engine is the older name")
    ap.add_argument("--lint-only", action="store_true", help="stop after the lint and the menu check")
    ap.add_argument("--names", action="store_true",
                    help="first say a movement's short name in full where it ends the name of exactly one declared "
                         "movement (\"push-ups\" in a session of incline push-ups); the draft is rewritten")
    ap.add_argument("--retime", action="store_true",
                    help="first place the draft's time checks (\"halfway\", \"ten seconds left\") where the clock makes "
                         "them true, with fixed holds, or take out one that can't be; the draft is rewritten")
    ap.add_argument("--fill", action="store_true",
                    help="hold each segment short of words to its seconds with quiet where a coach stops talking "
                         "(after --retime); the words still wanted are said as a warning; the draft is rewritten")
    ap.add_argument("--join", action="store_true",
                    help="then speak each lone one-sentence paragraph with the paragraph beside it, across a plain "
                         "break only (a local coach reads one alone too fast); no word changes; the draft is rewritten")
    ap.add_argument("--today", type=cli._date, help="pretend today is this date, YYYY-MM-DD, for the menu's "
                                                     "day (a brief written with the same --today); default: today")
    ap.add_argument("--allow-estimated", action="store_true",
                    help="render with a local coach whose pace isn't measured on this route yet")
    ap.add_argument("--follow", action="store_true", help="render ahead while the draft is written (local only)")
    ap.add_argument("--clips-only", action="store_true", help="render the draft's clips into the cache once (local only)")
    ap.add_argument("--idle", type=cli.positive_float, default=None, help="with --follow, stop after this many idle seconds")
    ap.add_argument("--web", action="store_true", help="also make the web copy and player page")
    ap.add_argument("--no-web", action="store_true", help="no web copy, even in a Claude Code cloud session")
    ap.add_argument("--tolerance", type=draft.tolerance_arg, default=draft.TOTAL_TOLERANCE,
                    help="how far the whole workout may run over or under plan, as a fraction (0 to 0.5)")
    ap.add_argument("--seed", type=cli.non_negative_int, default=42, help="a different seed gives a different take of every line")
    ap.add_argument("--no-chime", action="store_true", help="no bell at each new segment and no end tone")
    ap.add_argument("--no-check", action="store_true",
                    help="don't have the speech recognizer check each local take (a quicker test render)")
    ap.add_argument("--verbose", action="store_true",
                    help="show the engines' loading and rendering chatter here, not only in the build log")
    ap.add_argument("--max-chars", type=cli.positive_int, default=None,
                    help="a web voice's allowance: stop, before anything is sent, if the script is over this many "
                         "characters (the profile's cloud_max_chars still applies), as with a local coach on the voice "
                         "service; a local voice on this computer ignores it")
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    return run_build(BuildOptions.from_args(args)).code   # each line is printed as it's said


def cache_note(say=print):
    """A line when the clip cache has grown large: it's never pruned on its own, since a web coach's clips are
    paid for and a render running ahead may be using them."""
    import cache
    count, size = cache.size()
    if size > CACHE_NOTE:
        say(f"(The clip cache holds {size / (1 << 30):.1f} GB in {count} clips; ./harmonicfitness cache prune clears "
              "those unused for 45 days.)")


if __name__ == "__main__":
    sys.exit(cli.run(main))
