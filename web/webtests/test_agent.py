import asyncio
import json
import os
import shutil
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, ToolReturnPart, UserPromptPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from webapp import folder, hosted  # noqa: E402
from webapp import agent  # noqa: E402
from webapp.agent import tools  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TODAY = "2026-10-28"
STEM = f"{TODAY}-strength-20"
# the Record card's notes, read beside the price (tools._offer_notes): left out where a test counts the build's calls
NOTE_CALLS = (["get", "plan"], ["get", "web-builds"])


def counted(calls):
    """The engine calls a build made, without the Record card's notes."""
    return [a for a in calls if a[:2] not in NOTE_CALLS]


def parts(messages, kind):
    return [p for m in messages for p in m.parts if isinstance(p, kind)]


class AgentCase(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="hf-agent-")
        self.addCleanup(shutil.rmtree, self.home, True)
        folder.materialize(folder.seed(ROOT), self.home)
        self.deps = self.fresh_deps()

    def fresh_deps(self):
        # as the worker sets it; the site's coach listing already read, and empty, so it refuses no coach by name
        # (the price's own check, on the voice, is what these tests meet)
        return tools.Deps(engine_root=ROOT, home=self.home, keys={}, today=TODAY,
                          now=f"{TODAY} Wednesday 08:00", writers="three", hosted_rows=[])


class BlockDraftText(unittest.TestCase):
    """The agent's own reading of a block draft's text (agent/drafttext.py), known by its header."""

    DRAFT = ("movements: cat-cow\nclock: blocks\n\n@@ 30 | rest cat-cow 1 | Rest\nDown you go.\n"
             "[extra] No hurry. [/extra]\n\n@@ 6 | change cat-cow 1 right | Change sides\n\n"
             "@@ 40 | work cat-cow 1 right | Cat-cow\n")

    def test_a_segment_is_its_seconds_and_label(self):
        self.assertEqual([x[1] for x in tools.segments_of(self.DRAFT)], ["Rest", "Change sides", "Cat-cow"])
        old = "@@ 30 | rest | one more\nGo.\n"
        self.assertEqual(tools.segments_of(old), [(30, "rest | one more")])

    def test_words_and_unwritten_blocks(self):
        """Neither the header nor an extra is counted, and a change needs no words to be finished."""
        self.assertEqual(tools._words(self.DRAFT), 3)
        self.assertEqual(tools.empty_segments(self.DRAFT), (2, 1))
        done = self.DRAFT + "Breathe in.\n"
        self.assertEqual(tools.empty_segments(done), (2, 0))

    def test_the_clock_held_keeps_each_blocks_header(self):
        text, _ = tools.hold_clock(self.DRAFT.replace("@@ 30", "@@ 20"), [(30, "Rest"), (6, "Change sides"),
                                                                          (40, "Cat-cow")], 76)
        self.assertIn("@@ 30 | rest cat-cow 1 | Rest", text)


class Run(AgentCase):
    def test_a_command_that_fetches_pages_gets_no_key(self):
        self.deps.keys = {"FISH_AUDIO_API_KEY": "k" * 20, "TZ": "LCL-5"}
        with mock.patch.object(tools.engine, "run", return_value=tools.engine.Result(0, "", "")) as run:
            for args in (["topics", "add", "F1", "--feed", "https://example.org/feed"], ["youtube", "abc"],
                         ["content", "plan"], ["check"]):
                tools.run(self.deps, args)
        envs = {c.args[2][0]: c.kwargs["extra_env"] for c in run.call_args_list}
        self.assertEqual((envs["topics"], envs["youtube"], envs["content"]), ({"TZ": "LCL-5"},) * 3)   # the clock only
        self.assertEqual(envs["check"], {"FISH_AUDIO_API_KEY": "k" * 20, "TZ": "LCL-5"})

    def test_refuses_what_the_web_cant_do(self):
        """Commands the web can't run, a build without its coach, and paths outside the folder."""
        rows = [["setup"], ["keys", "init", "fish"], ["keys", "open"], ["migrate"], ["backup"],
                ["coaches", "audition", "me/coaches/.auditions/d.md", "--play"], ["coaches", "set"],
                ["coaches", "download"], ["coaches", "make"], ["cache", "prune"],
                ["build", "me/workouts/a/a.draft.txt", "A", "--follow"], [], ["rm", "-rf"]]
        rows.append(["build", "me/workouts/a/a.draft.txt", "A"])   # a build needs its coach
        rows += [["brief", "--save", bad] for bad in ("me/../../etc/passwd", "/etc/passwd", "../tools/paths.py",
                                                      "--save=/tmp/x", "--save=me/../x", "me/.env")]
        for args in rows:
            with self.subTest(args=args):
                self.assertEqual(tools.run(self.deps, args).code, 64)

    def fake_engine(self, speaks=3000, lint=0):
        from unittest import mock
        calls = []

        def run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            calls.append((argv, timeout))
            if argv[:2] == ["get", "cost"]:
                return tools.engine.Result(0, json.dumps({"service": hosted.VOICE_ROUTE, "model": "kyutai/pocket-tts",
                                                          "chars": speaks, "usd": 0.045}), "")
            if "--max-chars" in argv and argv[argv.index("--max-chars") + 1] == "1":
                return tools.engine.Result(64, f"  the script speaks {speaks:,} characters; this build may send at most 1", "")
            if "--lint-only" in argv:
                return tools.engine.Result(lint, "lint ok" if lint == 0 else "a line is too long", "")
            return tools.engine.Result(0, "recorded", "")
        return mock.patch.object(tools.engine, "run", side_effect=run), calls

    BUILD = ["build", "me/workouts/a/a.draft.txt", "Workout A", "--coach", "Coach Reed"]

    def test_a_build_without_its_approval_is_priced_and_offered_first(self):
        for approved in (None,   # an approval is for its own draft and coach
                         {"draft": "me/workouts/a/a.draft.txt", "coach": "Coach Ellis", "chars": 3000}):
            with self.subTest(approved=approved):
                self.deps = self.fresh_deps()
                self.deps.approved = approved
                patch, calls = self.fake_engine()
                with patch:
                    r = tools.run(self.deps, list(self.BUILD))
                self.assertIn("Not recorded yet", r.output)
                self.assertEqual(self.deps.offer, {"draft": "me/workouts/a/a.draft.txt", "name": "Workout A",
                                                   "coach": "Coach Reed", "chars": 3000, "usd": 0.045,
                                                   "service": hosted.VOICE_ROUTE, "design": False, "minutes": 5})
                self.assertFalse(any("--lint-only" not in a and a[0] == "build" for a, _ in calls))   # nothing recorded

    def test_nothing_is_offered_after_a_lint_problem_or_over_todays_allowance(self):
        for lint, chars_left, code in ((1, None, 1), (0, 1000, 64)):
            with self.subTest(lint=lint, chars_left=chars_left):
                self.deps = self.fresh_deps()
                if chars_left is not None:
                    self.deps.chars_left = chars_left
                patch, calls = self.fake_engine(lint=lint)
                with patch:
                    r = tools.run(self.deps, list(self.BUILD))
                self.assertEqual(r.code, code)
                self.assertIsNone(self.deps.offer)
                if lint:
                    self.assertEqual(len(calls), 1)   # the lint is fixed before any price
                else:
                    self.assertIn("today's allowance", r.error)

    def test_an_approved_build_records_within_its_price(self):
        self.deps.approved = {"draft": "me/workouts/a/a.draft.txt", "coach": "Coach Reed", "chars": 3000}
        patch, calls = self.fake_engine()
        with patch:
            r = tools.run(self.deps, list(self.BUILD))
        self.assertTrue(r.output.startswith("recorded\n"))
        self.assertIn("This workout is final", r.output)
        argv, timeout = calls[-1]
        self.assertEqual((argv[-2:], timeout), (["--max-chars", "3000"], tools.BUILD_TIMEOUT))

    def test_one_recording_at_a_time_in_a_worker(self):
        """Two turns recording at once (worker slots, 0.77.0) render one after the other: rendering is the memory
        a worker has least of. A Stop while waiting ends it without sending anything."""
        import copy
        import threading
        import time
        from unittest import mock
        live, most, started = [0], [0], []

        def run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            if "--max-chars" in argv:
                live[0] += 1
                most[0] = max(most[0], live[0])
                started.append(argv)
                time.sleep(0.3)
                live[0] -= 1
            return tools.engine.Result(0, "recorded", "")
        approved = {"draft": "me/workouts/a/a.draft.txt", "coach": "Coach Reed", "chars": 3000}
        mine, theirs = copy.copy(self.deps), copy.copy(self.deps)
        mine.approved, theirs.approved = dict(approved), dict(approved)
        with mock.patch.object(tools.engine, "run", side_effect=run):
            both = [threading.Thread(target=tools.run, args=(d, list(self.BUILD))) for d in (mine, theirs)]
            for t in both:
                t.start()
            for t in both:
                t.join()
            self.assertEqual((len(started), most[0]), (2, 1))
            with tools.RECORDING:   # another turn is recording: this one waits, and the listener presses Stop
                stopped = copy.copy(self.deps)
                stopped.approved, stopped.cancel = dict(approved), threading.Event()
                threading.Timer(0.2, stopped.cancel.set).start()
                r = tools.run(stopped, list(self.BUILD))
        self.assertEqual(r.code, tools.engine.STOPPED)
        self.assertEqual(len(started), 2)

    def test_one_approval_records_once_and_the_workout_is_then_final(self):
        draft = "me/workouts/a/a.draft.txt"
        self.deps.approved = {"draft": draft, "coach": "Coach Reed", "chars": 3000}
        patch, calls = self.fake_engine()
        with patch:
            tools.run(self.deps, list(self.BUILD))
            sent = len(calls)
            again = tools.run(self.deps, list(self.BUILD))
            lint = tools.run(self.deps, list(self.BUILD) + ["--lint-only"])
        self.assertIsNone(self.deps.approved)
        self.assertEqual(self.deps.recorded, draft)
        self.assertEqual(len(calls), sent)   # nothing ran again
        for r in (again, lint):
            self.assertEqual(r.code, 64)
            self.assertTrue(r.refused)
            self.assertIn("already recorded", r.error)
        self.assertEqual(tools.write_file(self.deps, draft, "rewritten").code, 64)
        self.assertEqual(tools.write_file(self.deps, "me/workouts/a/notes.md", "fine").code, 0)

    def test_a_failed_recording_spends_its_approval_but_leaves_the_draft_open(self):
        from unittest import mock
        self.deps.approved = {"draft": "me/workouts/a/a.draft.txt", "coach": "Coach Reed", "chars": 3000}
        with mock.patch.object(tools.engine, "run", return_value=tools.engine.Result(1, "", "lint issue")):
            r = tools.run(self.deps, list(self.BUILD))
        self.assertEqual(r.code, 1)
        self.assertIsNone(self.deps.approved)   # a retry is priced and offered again
        self.assertIsNone(self.deps.recorded)


class Files(AgentCase):
    def test_read_write_and_list_mine(self):
        with open(os.path.join(self.home, ".env"), "w", encoding="utf-8") as f:
            f.write("X=1\n")
        self.assertIn("+++", tools.read_file(self.deps, "me/profile.md").output)
        for path, code in (("knowledge/script.md", 0), (".claude/skills/workout/SKILL.md", 0), ("me/nothing.md", 1)):
            with self.subTest(read=path):
                self.assertEqual(tools.read_file(self.deps, path).code, code)
        r = tools.write_file(self.deps, f"me/workouts/{STEM}/{STEM}.draft.txt", "movements: none\n")
        self.assertEqual(r.code, 0, r.error)
        self.assertIn(f"me/workouts/{STEM}/{STEM}.draft.txt", tools.list_files(self.deps, "me/workouts").output)
        listing = tools.list_files(self.deps).output
        self.assertIn("me/profile.md", listing)
        self.assertNotIn(".env", listing)   # skipped files are hidden

    def test_read_refuses_the_rest(self):
        with open(os.path.join(self.home, ".env"), "w", encoding="utf-8") as f:
            f.write("FISH_AUDIO_API_KEY=secret-value-here\n")
        os.symlink("/etc/hosts", os.path.join(self.home, "out.md"))
        for bad in ("me/.env", "tools/paths.py", "CLAUDE.md", "knowledge/../tools/paths.py", "me/../x",
                    "/etc/passwd", "web/webapp/config.py", "me/out.md"):   # the last a symlink out
            with self.subTest(bad=bad):
                r = tools.read_file(self.deps, bad)
                self.assertEqual(r.code, 64)
                self.assertNotIn("secret-value-here", r.output + r.error)

    def test_write_refuses(self):
        for bad in ("me/.env", "me/a.mp3", "tools/x.py", "me/../x.md", "knowledge/x.md", "me/",
                    "me/coaches/coach-dana-fish/sample.mp3"):   # kept, but the engine's to make
            self.assertEqual(tools.write_file(self.deps, bad, "x").code, 64, bad)
        self.assertEqual(tools.write_file(self.deps, "me/big.md", "x" * (tools.WRITE_LIMIT + 1)).code, 64)


class Turns(AgentCase):
    def test_every_story_a_long_session_told_is_logged(self):
        """A 40-minute session's 36 stories went over the command's argument cap in one content log and none was
        recorded, so the next day's retold them (2026-11-22): the site logs every one, in batches under it."""
        draft = f"me/workouts/{STEM}/{STEM}.draft.txt"
        items = [f"- | quick_hit | Story {n} | https://example.org/{n}" for n in range(40)]
        self.deps.told = {"draft": draft, "items": items}
        calls = []

        def run(root, home, argv, **kw):
            calls.append(argv)
            return tools.engine.Result(0, "Recorded.", "")
        with mock.patch.object(tools.engine, "run", side_effect=run):
            out = agent.log_after(self.deps, {}, draft, tools.ToolResult(code=0, output="built"))
        logged = [a[i + 1] for a in calls if a[:2] == ["content", "log"] for i, x in enumerate(a) if x == "--item"]
        self.assertEqual(logged, items)
        self.assertIn("logged the 40 stories", out.output)

    def test_a_failed_recording_is_still_a_failure(self):
        from unittest import mock
        said = []
        self.deps.say = lambda text, tool, code, step: said.append((text, code))
        draft = f"me/workouts/{STEM}/{STEM}.draft.txt"
        self.deps.approved = {"draft": draft, "name": "W", "coach": "Coach Owen", "chars": 2000, "usd": 0.04, "service": "inworld"}

        def script(messages, info):
            if not parts(messages, ToolReturnPart):
                return ModelResponse(parts=[ToolCallPart("run", {"args": ["build", draft, "W", "--coach", "Coach Owen"]}, tool_call_id="r1")])
            return ModelResponse(parts=[TextPart("stopped")])
        with mock.patch.object(tools.engine, "run", return_value=tools.engine.Result(4, "", "quota")):
            agent.run_turn(FunctionModel(script), self.deps, None, "Yes, record it.")
        self.assertEqual(said, [("Recording your workout", None), ("Recording your workout", 4)])


class Prefetch(AgentCase):
    def test_two_turns_prefetching_run_at_most_the_workers_cap_of_engine_commands(self):
        """Worker slots (0.77.0) can start two turns at once: their step-one commands share one cap."""
        import copy
        import threading
        import time
        from unittest import mock
        live, most = [0], [0]
        lock = threading.Lock()
        real = agent.tools.run

        def run(deps, args):
            with lock:
                live[0] += 1
                most[0] = max(most[0], live[0])
            time.sleep(0.1)
            with lock:
                live[0] -= 1
            return real(deps, args)
        with mock.patch.object(agent.tools, "run", side_effect=run):
            both = [threading.Thread(target=agent.prefetch, args=(copy.copy(self.deps),)) for _ in range(2)]
            for t in both:
                t.start()
            for t in both:
                t.join()
        self.assertEqual(most[0], agent.PREFETCH_AT_ONCE)


class DraftCase(AgentCase):
    """A turn over one draft, me/workouts/a/a.draft.txt, with the engine faked."""
    DRAFT = "me/workouts/a/a.draft.txt"
    TEXT = "movements: air-squat\n\n@@ 30 | Welcome\nHello there.\n\n@@ 60 | Squats\nSquat now.\n[hold]\n\n@@ 30 | Close\nDone.\n"

    def draft(self, text=None):
        tools.write_file(self.deps, self.DRAFT, text or self.TEXT)
        return self.draft_text()

    def draft_text(self):
        with open(os.path.join(self.home, "workouts", "a", "a.draft.txt"), encoding="utf-8") as f:
            return f.read()

    def fake(self, sends=True, stops=()):
        """The engine faked: clean lints and prices, and a recording that ends on each of `stops` (its stderr) in
        turn, then makes its MP3."""
        from unittest import mock
        calls, stops = [], list(stops)

        def run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            calls.append(argv)
            if argv[:2] == ["get", "cost"]:
                return tools.engine.Result(0, json.dumps({"service": hosted.VOICE_ROUTE, "model": "kyutai/pocket-tts",
                                                          "chars": 3000, "usd": 0.05}), "")
            if "--max-chars" in argv and argv[argv.index("--max-chars") + 1] == "1":
                return tools.engine.Result(1, "  the script speaks 3,000 characters; this build may send at most 1", "")
            if "--lint-only" in argv:
                return tools.engine.Result(0, "lint ok\nSends 3,000 characters to the voice service" if sends else "lint ok", "")
            if argv[0] == "build" and stops:   # its output's warnings name segments nothing is wrong with
                return tools.engine.Result(1, "  warning: #3 Close: a little long", stops.pop(0))
            return tools.engine.Result(0, "recorded", "")
        return mock.patch.object(tools.engine, "run", side_effect=run), calls


class Research(DraftCase):
    """A failed research call never fails the turn (0.79.0): the places get coaching only."""
    SKELETON = ("movements: air-squat\n\n@@ 30 | Welcome\n\n@@ 60 | Squats\n[count 3 go]\n\n"
                "@@ 60 | Rest after squats\n\n@@ 30 | Close\n")
    REPORT = ("Skeleton: 4 segments, 180 s. Word budgets with Coach Freya (about 147 words a minute):\n"
              "  #  secs budget words to write  label\n  1    30     70     0       70  Welcome\n"
              "  2    60    140     0      140  Squats\n  3    60    140     0      140  Rest after squats\n"
              "  4    30     70     0       70  Close\n")

    def skeleton(self):
        tools.write_file(self.deps, self.DRAFT, self.SKELETON)
        tools.write_file(self.deps, "me/workouts/a/a.brief.md", "# Brief\n\n## The listener\n\nSam.\n\n## Today's limits\n\nNone.\n")
        self.deps.reports[self.DRAFT] = self.REPORT

    def room(self, researcher):
        """The room's models: `researcher` answers (or raises) for the researcher, the others reply with nothing."""
        from pydantic_ai.models.function import AgentInfo
        from webapp.agent import writers
        prompts = []

        def reply(messages, info: AgentInfo):
            props = info.output_tools[0].parameters_json_schema["properties"]
            if "stories" in props:
                return researcher()
            prompts.append(messages[-1].parts[-1].content)
            return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"segments": []})])
        return writers, FunctionModel(reply), prompts

    def written(self, researcher, early_failed=False):
        """The room written with `researcher`; the worker's log lines, or the error the room raised."""
        import asyncio
        from concurrent.futures import Future
        from pydantic_ai.usage import RunUsage
        self.skeleton()
        lines = []
        self.deps.log = lines.append
        if early_failed:   # the researcher started as the brief was saved, and failed
            job = Future()
            job.set_exception(RuntimeError("504"))
            self.deps.content_job, self.deps.content_for = job, self.DRAFT
        writers, model, _ = self.room(researcher)
        patch, calls = self.fake()
        with patch:
            asyncio.run(writers.write(self.deps, model, RunUsage(), self.DRAFT, name="Workout A", coach="Coach Freya"))
        return lines

    def test_a_refused_key_a_quota_or_a_usage_limit_stops_the_turn(self):
        from pydantic_ai.exceptions import ModelHTTPError, UsageLimitExceeded
        rows = [(ModelHTTPError, (status, "google/gemini", body))
                for status, body in ((401, {"error": "bad key"}), (403, {"error": "no"}),
                                     (429, {"error": "you exceeded your current quota"}),
                                     (400, {"error": "billing hard limit reached"}))]
        rows.append((UsageLimitExceeded, ("too many requests",)))
        for kind, args in rows:
            def refused(kind=kind, args=args):
                raise kind(*args)
            with self.subTest(error=kind.__name__, args=args), self.assertRaises(kind):
                self.written(refused)

    def test_stop_still_stops_the_room_while_research_is_written(self):
        import asyncio
        from pydantic_ai.usage import RunUsage
        self.skeleton()

        def stopped():
            raise asyncio.CancelledError()
        writers, model, _ = self.room(stopped)
        patch, _ = self.fake()
        with patch, self.assertRaises(asyncio.CancelledError):
            asyncio.run(writers.write(self.deps, model, RunUsage(), self.DRAFT, name="Workout A", coach="Coach Freya"))


class Faster(DraftCase):
    """0.48.0: fewer round trips and smaller fixes on the way to a priced script."""

    BUILD = ["build", "me/workouts/a/a.draft.txt", "Workout A", "--coach", "Coach Ruby"]

    def test_the_lint_s_own_count_prices_the_script(self):
        self.draft()
        patch, calls = self.fake()
        with patch:
            r = tools.run(self.deps, list(self.BUILD))
        self.assertIn("Not recorded yet", r.output)
        self.assertEqual(self.deps.offer["chars"], 3000)
        self.assertFalse(any("--max-chars" in a for a in calls))   # one lint, then the price, nothing more
        self.assertEqual(len(counted(calls)), 2)

    def turn_that_builds(self):
        def script(messages, info):
            if not parts(messages, ToolReturnPart):
                return ModelResponse(parts=[ToolCallPart("run", {"args": list(self.BUILD)}, tool_call_id="b1")])
            return ModelResponse(parts=[TextPart("ready")])
        return script

    def test_record_without_asking_records_once_priced(self):
        self.draft()
        reserved = []
        self.deps.auto_record = True
        self.deps.reserve = lambda chars: reserved.append(chars) or True
        patch, calls = self.fake()
        with patch:
            out = agent.run_turn(FunctionModel(self.turn_that_builds()), self.deps, None, "go")
        self.assertEqual(reserved, [3000])
        self.assertEqual(self.deps.recorded, self.DRAFT)
        self.assertIsNone(self.deps.offer)   # no Record button
        self.assertEqual(calls[-1][-2:], ["--max-chars", "3000"])   # within the price
        self.assertIn(agent.AUTO_RECORDED, out.history_json.replace("\\n", "\n"))

    LATER = {"at": "2026-11-04T12:00:00+00:00", "local": "2026-11-04 Wednesday 07:00", "offset": -300}

    def test_a_workout_for_later_records_on_its_own_only_within_its_ceiling(self):
        for ceiling in (4000, 2500):
            with self.subTest(ceiling=ceiling):
                self.deps = self.fresh_deps()
                self.draft()
                reserved = []
                self.deps.later, self.deps.scheduled_run = dict(self.LATER), True
                self.deps.auto_record, self.deps.ceiling = True, ceiling
                self.deps.reserve = lambda chars: reserved.append(chars) or True
                patch, calls = self.fake()
                with patch:
                    out = agent.run_turn(FunctionModel(self.turn_that_builds()), self.deps, None, "go")
                if ceiling == 4000:
                    self.assertEqual((reserved, self.deps.recorded), ([3000], self.DRAFT))
                    self.assertIn(agent.SCHEDULED_RECORDED, out.history_json.replace("\\n", "\n"))
                else:
                    self.assertEqual((reserved, self.deps.recorded), ([], None))
                    self.assertEqual(self.deps.offer["chars"], 3000)   # the Record button, with its real price
                    self.assertIn("longer than the listener approved", out.history_json)

    def test_record_without_asking_past_the_allowance_waits_for_record(self):
        self.draft()
        self.deps.auto_record = True
        self.deps.reserve = lambda chars: False
        patch, calls = self.fake()
        with patch:
            agent.run_turn(FunctionModel(self.turn_that_builds()), self.deps, None, "go")
        self.assertIsNone(self.deps.recorded)
        self.assertEqual(self.deps.offer["chars"], 3000)   # the Record button, which says why
        self.assertFalse(any(a[0] == "build" and "--lint-only" not in a for a in calls))


class ScheduledClosing(AgentCase):
    """A check-in for later ends in code once it's priced, on the plan as the agent gave it (its limits among it); the
    model still closes it for a new listener, or where a script has never gone to the voice service."""

    PLAN = "A 30-minute strength workout at home with your dumbbells, easy on your left knee."

    def run_check_in(self, sent=3, quick=False, words=None, plan=PLAN):
        self.deps = self.fresh_deps()
        self.deps.later = {"at": "2026-11-04T12:00:00+00:00", "local": "2026-11-04 Wednesday 07:00", "offset": -300}
        settings = os.path.join(self.home, "settings.toml")
        with open(settings, "w", encoding="utf-8") as f:
            f.write(f'setup = "{"quick" if quick else "full"}"\n')

        def engine_run(root, home, argv, **kw):
            if argv[:2] == ["get", "web-builds"]:
                return tools.engine.Result(0, json.dumps({"web_builds": sent}), "")
            return tools.engine.Result(0, json.dumps({"usd": 0.05}), "")

        def script(messages, info):
            if parts(messages, ToolReturnPart):
                return ModelResponse(parts=[TextPart("The model's closing.")])
            call = ToolCallPart("schedule_workout", {"minutes": 30, "coach": "Coach Mike", "plan": plan}, tool_call_id="s1")
            return ModelResponse(parts=([TextPart(words)] if words else []) + [call])
        with mock.patch.object(tools.engine, "run", side_effect=engine_run):
            return agent.run_turn(FunctionModel(script), self.deps, None, "a 30-minute workout, at 7:00 AM")

    def test_it_ends_on_the_plan_with_no_second_request(self):
        out = self.run_check_in()
        self.assertTrue(out.reply.startswith(self.PLAN), out.reply)
        self.assertIn("Wednesday at 07:00", out.reply)
        self.assertEqual(out.usage["requests"], 1)
        self.assertEqual(self.deps.schedule["minutes"], 30)
        # the turn that writes it reads this history: the call answered, and the plan said
        history = agent.ModelMessagesTypeAdapter.validate_json(out.history_json)
        self.assertEqual(len(parts(history, ToolReturnPart)), 1)
        self.assertEqual(parts(history, TextPart)[-1].content, out.reply)

    def test_the_model_closes_it_when_something_is_left_to_say(self):
        for name, over in (("never sent a script before", {"sent": 0}), ("a new listener", {"quick": True}),
                           ("words beside the call", {"words": "Is that the left knee?"}), ("no plan", {"plan": " "})):
            with self.subTest(name):
                out = self.run_check_in(**over)
                self.assertEqual((out.reply, out.usage["requests"]), ("The model's closing.", 2))


class StoppedRecording(DraftCase):
    """A recording that stops on a line of the script is mended there: the clips already paid for are kept, and no
    second brief, plan or script is written for it (2026-12-22: eight minutes and $0.14)."""
    COACH = "Coach Ruby"
    BUILD = ["build", DraftCase.DRAFT, "Workout A", "--coach", COACH]
    LOST = ('1 line(s) lost a cue word in every take (4 each):\n  "Squat now."\n    heard: "Squat." (missing: now)\n'
            "    #2 Squats\nReword each one and rerun.\nkind: RenderStopped\n")

    def setUp(self):
        super().setUp()
        self.draft()
        self.ctx = types.SimpleNamespace(deps=self.deps)

    def edit(self, number, text):
        return agent.edit_segments(self.ctx, self.DRAFT, [{"number": number, "text": text}], "Workout A", self.COACH)

    def test_only_the_line_it_named_is_reworded_and_it_records(self):
        self.deps.auto_record, self.deps.reserve = True, lambda chars: True
        self.deps.voice_warmed = True   # as the writers started
        patch, calls = self.fake(stops=[self.LOST])
        with patch, mock.patch.object(agent, "_warm_voice") as warm:
            stopped = agent.run(self.ctx, list(self.BUILD))
            self.assertEqual((stopped.code, self.deps.recorded, self.deps.fixable), (1, None, {2}))
            self.assertIn("Squat now.", stopped.output)   # the segment to fix, with no file to read for it
            self.assertNotIn("kind:", stopped.error)
            sent = len(calls)
            for refused in (tools.run(self.deps, ["brief", "--goal", "strength", "--minutes", "20"]),
                            tools.plan_skeleton(self.deps, self.DRAFT, []),
                            tools.write_file(self.deps, self.DRAFT, self.TEXT),
                            asyncio.run(agent.write_script(self.ctx, self.DRAFT)),
                            self.edit(1, "@@ 30 | Welcome\nA new welcome.")):
                self.assertTrue(refused.refused, refused)
            self.assertEqual(len(calls), sent)   # nothing ran for any of them
            self.assertFalse(self.deps.voice_warmed)   # so the fix warms the voice again
            warm.assert_not_called()
            fixed = self.edit(2, "@@ 60 | Squats\nNow squat, slow and steady.\n[hold]")
            warm.assert_called_once()
        self.assertEqual((fixed.code, self.deps.recorded, self.deps.stopped), (0, self.DRAFT, None))
        self.assertIn("Hello there.", self.draft_text())

    def test_a_segment_the_check_names_after_it_may_be_fixed_too(self):
        self.deps.stopped, self.deps.fixable = self.DRAFT, {2}
        agent._fixable(self.deps, "  #3 Close: 12s of silence")
        self.assertEqual(self.deps.fixable, {2, 3})
        agent._fixable(self.deps, "12:40 of 14:00  <-- too short: add words")   # the words may go anywhere
        self.assertIsNone(self.deps.fixable)

    def test_after_a_record_press_the_new_offer_keeps_the_log_and_the_stories(self):
        log = ["log-session", "--draft", self.DRAFT, "--coach", self.COACH]
        self.deps.approved = {"draft": self.DRAFT, "name": "Workout A", "coach": self.COACH, "chars": 3000,
                              "log": log, "told": ["a story"]}
        patch, calls = self.fake(stops=[self.LOST])
        with patch, mock.patch.object(agent, "_warm_voice"):
            agent.run(self.ctx, list(self.BUILD))
            self.edit(2, "@@ 60 | Squats\nNow squat, slow and steady.\n[hold]")
        self.assertIsNone(self.deps.recorded)   # one approval, one recording: this one waits for its own
        self.assertEqual((self.deps.offer["log"], self.deps.offer["told"]), (log, ["a story"]))

    def test_a_stop_that_isnt_the_scripts_leaves_the_brief_open(self):
        # a menu from another day needs a new brief: only a recording under way (RENDER_STOPPED) holds the turn to a fix
        self.deps.approved = {"draft": self.DRAFT, "name": "Workout A", "coach": self.COACH, "chars": 3000}
        patch, calls = self.fake(stops=["1 menu issue(s). Fix and rerun. Nothing exported.\n"])
        with patch:
            r = agent.run(self.ctx, list(self.BUILD))
            self.assertEqual((r.code, self.deps.stopped), (1, None))
            self.assertEqual(tools.run(self.deps, ["brief", "--goal", "strength", "--minutes", "20"]).code, 0)


class Closes(DraftCase):
    """The turn closes at the price in code: the page shows the plan and the price, so no model request is spent
    only to say the script is ready."""
    SKELETON = "movements: air-squat\n\n@@ 30 | Welcome\n\n@@ 60 | Squats\n[hold]\n\n@@ 30 | Close\n"
    FIELDS = tools.LogFields(format="circuit", topics="Jazz", loads="push-up = bodyweight")
    COACH = "Coach Freya"

    def write(self, tid, content, **extra):
        return ModelResponse(parts=[ToolCallPart("write_file", {
            "path": self.DRAFT, "content": content, "build_name": "Workout A", "coach": self.COACH, **extra},
            tool_call_id=tid)])

    def turn(self, log=True, after=None):
        """The skeleton (with the log's fields when `log`), then the words, built and priced. A request after the
        price fails the test, unless `after` gives its reply."""
        def script(messages, info):
            returns = parts(messages, ToolReturnPart)
            if not returns:
                return self.write("w1", self.SKELETON, **({"log": self.FIELDS.model_dump()} if log else {}))
            if len(returns) == 1:
                return self.write("w2", self.TEXT)
            if after is None:
                raise AssertionError("a model request after the price")
            return ModelResponse(parts=[TextPart(after)])
        return script

    def test_a_scheduled_price_over_the_ceiling_says_it_waits(self):
        self.deps.later = {"at": "2026-11-04T12:00:00+00:00", "local": "2026-11-04 Wednesday 07:00", "offset": -300}
        self.deps.scheduled_run, self.deps.auto_record, self.deps.ceiling = True, True, 2500
        self.deps.reserve = lambda chars: True
        patch, calls = self.fake()
        with patch:
            out = agent.run_turn(FunctionModel(self.turn()), self.deps, None, "go")
        self.assertIsNone(self.deps.recorded)
        self.assertEqual(out.reply, "Your script is written and checked, but it came out longer than planned, so it "
                                    "waits for your Record.")
        self.assertEqual(out.usage["requests"], 2)

    def test_a_recorded_and_logged_turn_ends_with_no_more_requests(self):
        # recorded without asking, and logged by the site: the request that would only say it's ready read the whole
        # turn again, cold after the render, for a line (2026-12-19), so the turn ends in code
        settings = os.path.join(self.deps.home, "settings.toml")   # past the quick start, whose closing is the model's
        with open(settings, encoding="utf-8") as f:
            text = f.read().replace('setup = "quick"', 'setup = "full"')
        with open(settings, "w", encoding="utf-8") as f:
            f.write(text)
        self.deps.auto_record = True
        self.deps.reserve = lambda chars: True
        patch, calls = self.fake()
        with patch:
            out = agent.run_turn(FunctionModel(self.turn()), self.deps, None, "go")
        self.assertEqual((self.deps.recorded, self.deps.logged), (self.DRAFT, self.DRAFT))
        self.assertTrue(out.reply.endswith(f"Your workout with {self.COACH} is ready: play it below."), out.reply)
        self.assertEqual(out.usage["requests"], 2)

    def test_record_runs_the_approved_build_with_no_model_request(self):
        # the request that only called the build read the whole conversation again, cold, to repeat what the offer
        # holds whole: a Record press runs it in code, and a recording that's logged ends the turn there too
        settings = os.path.join(self.deps.home, "settings.toml")
        with open(settings, encoding="utf-8") as f:
            text = f.read().replace('setup = "quick"', 'setup = "full"')
        with open(settings, "w", encoding="utf-8") as f:
            f.write(text)
        patch, calls = self.fake()
        with patch:
            priced = agent.run_turn(FunctionModel(self.turn()), self.deps, None, "go")
        offer = self.deps.offer
        self.deps = self.fresh_deps()
        self.deps.approved = offer

        def none(messages, info):
            raise AssertionError("a model request on a Record press")
        with patch:
            out = agent.run_turn(FunctionModel(none), self.deps, priced.history_json, "Yes, record it.")
        self.assertEqual((self.deps.recorded, self.deps.logged), (self.DRAFT, self.DRAFT))
        self.assertEqual(calls[-2][:3], ["build", calls[-2][1], "Workout A"])   # the build, then its log
        self.assertEqual(out.reply, f"Your workout with {self.COACH} is ready: play it below.")
        self.assertEqual(out.usage["requests"], 0)
        self.assertIn("Yes, record it.", out.history_json)   # the history reads as the agent's own turn
        self.assertTrue(agent._usable(agent.ModelMessagesTypeAdapter.validate_json(out.history_json)))   # and goes on


class Instructions(AgentCase):
    def test_the_web_wording_names_no_key_file(self):
        with open(os.path.join(ROOT, "web/webapp/agent/instructions.md"), encoding="utf-8") as f:
            lines = [line for line in f if ".env" in line]
        self.assertEqual(len(lines), 1)   # only the rule never to read or write it
        self.assertIn("Never read or write `me/.env`", lines[0])
        self.assertIn("it can mention their injuries", agent.PREAMBLE)

    def test_a_draft_to_fix_brings_the_writing_rules(self):
        # a lean turn plans without script.md and tts-rules.md; whenever the agent may edit a draft's words, they come
        d = self.deps
        d.lean, d.writers = True, "three"
        self.assertFalse(agent.needs_writing(d))   # planning
        handed = tools.ToolResult(code=1, output="2 issue(s) in #4.")
        self.assertIn("knowledge/tts-rules.md", agent.with_writing(d, handed).output)   # handed back to fix
        d.offer = {"draft": "me/workouts/x/x.draft.txt"}
        self.assertNotIn("knowledge/tts-rules.md", agent.with_writing(d, handed).output)   # priced: nothing to fix
        d.offer, d.drafted = None, True
        self.assertTrue(agent.needs_writing(d))    # a later turn on a draft already made
        d.lean, d.drafted = False, False
        self.assertTrue(agent.needs_writing(d))    # outside the lean harness the agent writes
        self.assertIn("knowledge/tts-rules.md", agent.skill_text(ROOT, False, False, "three", False, False, True))
        self.assertNotIn("knowledge/tts-rules.md", agent.skill_text(ROOT, False, False, "three", False, False, False))

    def test_a_turn_with_photos_or_a_new_listener_gets_their_rules(self):
        # the photo rules (looked at, never kept, read back before written) and the quick start come when needed
        root = os.path.join(ROOT)
        self.deps.setup, self.deps.topics, self.deps.later = False, False, None
        plain = agent.wants(self.deps, "I'd like a 20-minute workout", None)
        self.assertNotIn("name=\"Kits from photos\"", agent.skill_text(root, False, False, "three", False, "photos" in plain))
        self.deps.photos = True
        sent = agent.wants(self.deps, "Here's my gym", None)
        self.assertIn("name=\"Kits from photos\"", agent.skill_text(root, False, False, "three", False, "photos" in sent))
        self.deps.photos, self.deps.setup = False, True
        self.assertIn("A new listener", agent.preamble("three", agent.wants(self.deps, "Set me up", None)))
        self.assertIn("A new listener", agent.preamble("three"))   # with nothing named, every passage

    def test_a_workout_turn_carries_no_web_search_and_one_that_looks_things_up_does(self):
        # money: OpenRouter ignores the cache mark on a Gemini request that carries web search
        self.deps.lean = True
        ask, answer = "30 minutes, strength", "dumbbells, nothing hurts"
        # a first message as it's saved: the clock and step 1's files, whose words aren't the listener's
        saved = [ModelRequest(parts=[UserPromptPart(content=f"{agent.clock(self.deps)}\n\nadd new topics\n\n---\n\n"
                                                            f"{agent.LISTENER_SAYS}{ask}")])]
        with mock.patch.object(agent, "native_tools", return_value=["search"]):
            def search(line, history=None):
                return agent.planner_search(self.deps, None, agent.listener_lines(line, history))
            self.assertEqual(search(ask), [])
            self.assertEqual(search(answer, saved), [])
            for line in ("Lately I enjoyed a show at the Bell House", "add a topic: F1", "what's on tonight?"):
                self.assertEqual(search(line), ["search"], line)
            self.assertEqual(search("add a topic: F1", saved), ["search"])
            self.deps.setup = True
            self.assertEqual(search(ask), ["search"])

    def test_every_request_of_a_turn_is_marked_for_the_cache(self):
        # money: with one instruction made by a function pydantic-ai drops the mark, and each request pays in full
        import httpx
        from openai import AsyncOpenAI
        from pydantic_ai.models.openrouter import OpenRouterModel
        from pydantic_ai.providers.openrouter import OpenRouterProvider
        sent = []

        def answer(request):
            sent.append(json.loads(request.content))
            say = ({"content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {
                "name": "read_file", "arguments": json.dumps({"path": "me/log.md"})}}]}
                if len(sent) == 1 else {"content": "ok"})
            return httpx.Response(200, json={
                "id": "x", "object": "chat.completion", "created": 1, "model": "google/gemini-3.8-flash",
                "provider": "Google", "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                "choices": [{"index": 0, "finish_reason": "stop", "native_finish_reason": "stop",
                             "message": {"role": "assistant", **say}}]})
        client = AsyncOpenAI(api_key="none", base_url="https://openrouter.ai/api/v1",
                             http_client=httpx.AsyncClient(transport=httpx.MockTransport(answer)))
        model = OpenRouterModel("google/gemini-3.8-flash", provider=OpenRouterProvider(openai_client=client))
        agent.run_turn(model, self.deps, None, "30 minutes, strength")
        self.assertEqual(len(sent), 2)
        system = [[m["content"] for m in body["messages"] if m["role"] == "system"] for body in sent]
        self.assertEqual(system[0], system[1])
        self.assertEqual({t["type"] for body in sent for t in body["tools"]}, {"function"})   # no web search
        self.assertEqual(len(system[0]), 1)
        text = system[0][0]
        self.assertTrue(text[-1].get("cache_control"))
        self.assertTrue(text[-1]["text"].endswith(agent.HOSTED_NOTE))   # said last, so it wins
        self.assertNotIn(self.deps.now, text[-1]["text"])   # the clock would change the cached text every minute
        self.assertIn(self.deps.now, json.dumps([m for m in sent[0]["messages"] if m["role"] == "user"]))


class Lean(DraftCase):
    """The lean harness (writers.LEAN): the agent plans, code lays out the skeleton, and the room's result is a line,
    not the draft. Off, the site's instructions are as they were."""

    def test_lean_off_preamble_unchanged(self):
        for writers in ("one", "three"):
            with self.subTest(writers=writers):
                self.assertEqual(agent.preamble(writers), agent.preamble(writers, lean=False))
                for lean in (False, True):
                    self.assertNotIn("lean:", agent.preamble(writers, lean=lean))
                self.assertNotIn("plan_workout", agent.preamble(writers))
        self.assertIn("plan_workout", agent.preamble("three", lean=True))

    def offered(self, lean):
        names = []

        def script(messages, info):
            names.extend(t.name for t in info.function_tools)
            return ModelResponse(parts=[TextPart("ok")])
        from webapp.agent import writers
        self.deps = self.fresh_deps()
        with mock.patch.object(writers, "LEAN", lean):   # run_turn sets deps.lean from the switch
            agent.run_turn(FunctionModel(script), self.deps, None, "go")
        return names

    def test_plan_workout_offered_only_when_lean(self):
        self.assertNotIn("plan_workout", self.offered(False))
        self.assertIn("plan_workout", self.offered(True))

    def test_a_refused_plan_logs_its_kind_and_never_its_words(self):
        # privacy: a movement off the menu can say what a listener's body won't do
        lines = []
        self.deps.log = lines.append
        said = "not on today's menu: marmalade-squat.\nkind: OffMenu\n"
        with mock.patch.object(tools.engine, "run", return_value=tools.engine.Result(1, "", said)):
            result = tools.plan_skeleton(self.deps, self.DRAFT, [])
        self.assertEqual(lines, ["plan refused: OffMenu"])
        self.assertIn("marmalade-squat", result.error)   # the planner still reads what to change
        self.assertNotIn("kind:", result.error)

    def test_a_plan_refused_for_its_length_logs_the_seconds(self):
        """Read from the engine's own words, so a change to them there fails here."""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import skeleton
        for want, logged in ((1700, "plan refused: TooLong, 100 s over, 100 s once settled"),
                             (3000, "plan refused: TooShort, 1200 s short, 930 s once settled")):
            lines = []
            self.deps.log = lines.append
            with self.assertRaises(skeleton.Refused) as caught:
                skeleton._settle([("work", 1800, "Set", "", 1800)], want)
            said = f"{caught.exception}\nkind: {type(caught.exception).__name__}\n"
            with mock.patch.object(tools.engine, "run", return_value=tools.engine.Result(1, "", said)):
                tools.plan_skeleton(self.deps, self.DRAFT, [])
            self.assertEqual(lines, [logged])

    def test_a_few_seconds_over_never_come_out_of_the_rests(self):
        from webapp.agent import drafttext
        text = "@@ 1755 | Set\n\n@@ 60 | Rest\n"
        self.assertEqual(drafttext.settle_clock(text, 1800), (text, ""))
        self.assertEqual(drafttext.hold_clock(text, None, 1800), (text, ""))
        self.assertIn("Not built", drafttext.hold_clock(text, None, 1790)[1])

    def filled(self, lean, lint=0):
        """_fill's result over a room faked to hand back a draft with words no instruction holds."""
        import asyncio
        import types
        from pydantic_ai.usage import RunUsage
        from webapp.agent import writers
        draft = ("movements: air-squat\n\n@@ 30 | Welcome\nMarmalade welcome words.\n\n@@ 60 | Squats\n"
                 "[count 3 go]\nTangerine squat words.\n[hold]\n\n@@ 30 | Close\nQuince closing words.\n")
        self.deps.lean = lean
        ctx = types.SimpleNamespace(deps=self.deps, model=FunctionModel(lambda m, i: None), usage=RunUsage())
        patch, _ = self.fake()
        room = mock.patch.object(writers, "write", side_effect=lambda *a, **k: (draft, "The room wrote it."))
        with patch, room:
            out = asyncio.run(agent._fill(ctx, self.DRAFT, "Workout A", "Coach Freya"))
        return out.output, draft

    def test_lean_result_has_no_draft(self):
        out, draft = self.filled(True)
        for line in draft.splitlines():
            if line.strip() and not line.startswith(("@@", "movements", "[")):
                self.assertNotIn(line, out)
        self.assertIn("Marmalade", self.filled(False)[0])   # off, the draft comes back as before

    def test_lean_result_of_a_stopped_block_draft(self):
        """A build that stops hands the agent the issue and the block it names, not a crash or the whole table."""
        text = ("movements: air-squat\nclock: blocks\n\n@@ 30 | talk | Welcome\nMarmalade welcome.\n\n"
                "@@ 18 | rest air-squat 1 | Rest\nTangerine words.\n")
        report = ("1 issue(s). Fix and rerun. Nothing exported.\n  #  secs words least  most close  talk  room  label\n"
                  "  1    30     2     0    70     0   1.0  29.7  Welcome\n"
                  "  2    18    56    24    35     0  16.1  14.7  Rest\n"
                  "  #2 Rest: its talk runs 2.3 s over what fits; cut about 8 words\n"
                  "  warning: #1 Welcome: more quiet than suits it\n")
        out = agent.lean_result("The room wrote it.", tools.ToolResult(code=1, output=report), text)
        self.assertIn("cut about 8 words", out)
        self.assertIn("Tangerine", out)
        self.assertNotIn("Marmalade", out)
        self.assertNotIn("14.7", out)
        self.assertNotIn("more quiet", out)

    def test_the_brief_is_a_stub_once_a_plan_is_laid_out(self):
        import types
        from pydantic_ai.messages import ModelRequest
        brief = tools.ToolResult(code=0, output="# Brief\nthe whole menu " * 50)
        messages = [ModelResponse(parts=[ToolCallPart("run", {"args": ["brief", "--save", self.DRAFT]}, tool_call_id="b")]),
                    ModelRequest(parts=[ToolReturnPart("run", brief, tool_call_id="b")])]
        ctx = types.SimpleNamespace(deps=self.deps)
        kept = agent.stub_brief(ctx, messages)
        self.assertEqual(parts(kept, ToolReturnPart)[0].content, brief)   # before the plan, the brief as it came
        self.deps.planned = self.DRAFT
        stubbed = parts(agent.stub_brief(ctx, messages), ToolReturnPart)[0].content
        self.assertNotIn("the whole menu", stubbed.output)
        self.assertIn("me/workouts/a/a.brief.md", stubbed.output)

    def test_step_one_without_what_the_writers_read(self):
        log = ("+++\nschema = 6\n+++\n# Workout log\n\n## Sessions\n"
               + "".join(f"- 2026-10-{d:02d} | 20 min\n" for d in range(1, 9)) + "\n## Feedback\n- knee sore after lunges\n")
        plan = ("# Content plan, 30 minutes\n\nThe session touches about 3 of the listener's topics. Pick each item's "
                "format.\n\n## Topics due (never told first)\n- Formula 1: the title fight (never told)\n- Jazz (last "
                "told 2026-10-01)\n\n## Formats\n- quiz: a question\n")
        got = dict(agent.lean_step1([("read me/log.md", tools.ToolResult(code=0, output=log)),
                                     ("./harmonicfitness content plan --minutes 30", tools.ToolResult(code=0, output=plan))]))
        trimmed = got["read me/log.md"].output
        self.assertNotIn("2026-10-03", trimmed)
        self.assertIn("2026-10-08", trimmed)
        self.assertIn("knee sore", trimmed)   # feedback whole: pain there is raised at the check-in
        topics = got["./harmonicfitness content plan --minutes 30"].output
        self.assertIn("Formula 1; Jazz", topics)
        self.assertNotIn("quiz", topics)

    def test_the_agent_is_told_how_many_timed_sets_its_plan_is_held_to(self):
        # from the engine's own plan: without the count the agent planned blind and paid to plan again
        import datetime
        from webapp import enginelib
        content, context = enginelib.modules(ROOT, "content", "context")
        plan = "\n".join(content.plan(30, datetime.date(2026, 10, 28), profile=context.Profile({}, ""), items=[], pieces=[]))
        wanted = content.band(content.recipe(), 30).in_work
        self.assertIn(f"at least {wanted} working sets as timed ones", agent.topics_due(plan))

    def test_the_room_off_lean_reads_no_fill(self):
        from webapp.agent import writers
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(writers.__file__)))))
        for who, text in writers.guides(root).items():
            self.assertNotIn("[fill]", text, who)

    def test_a_menu_check_s_segment_is_named(self):
        from webapp.agent import writers
        text = "movements: a\n\n@@ 30 | Welcome\nHi there.\n\n@@ 60 | Lunge\nGo.\n"
        check = 'segment "Lunge" (line 6): sends the listener to the other side'
        self.assertEqual(writers.named_segments(check, text), [2])

    def test_a_plan_with_negative_seconds_is_refused(self):
        import pydantic
        from webapp.agent import tools as agent_tools
        for bad in ({"seconds": -45}, {"reps": 0}, {"rest": -10}):
            with self.assertRaises(pydantic.ValidationError):
                agent_tools.PlanItem(movement="air-squat", **bad)
        with self.assertRaises(pydantic.ValidationError):
            agent_tools.PlanPart(name="Work", rounds=0, items=[])

    def test_lean_starts_no_research_before_the_skeleton(self):
        deps = self.fresh_deps()
        deps.lean, deps.loop = True, mock.Mock()
        ctx = mock.Mock(deps=deps)
        with mock.patch.object(agent.writers, "stories") as stories:
            agent._start_stories(ctx, ["brief", "--save", self.DRAFT, "--minutes", "15"])
        stories.assert_not_called()
        self.assertIsNone(deps.content_job)

    def test_a_piece_written_for_a_place_is_told_there(self):
        from webapp.agent import writers

        def piece(n, lands):
            return writers.Told(number=n, topic="t", format="f", title=f"p{n}", source="s", text="x", lands=lands)
        rests, marked = {3: (20, 60), 5: (20, 60), 7: (20, 60)}, {5}
        # all three marked rest; piece 2 dropped as told before: place 5 gets the spare, never piece 3 moved up
        told = [piece(1, "rest"), piece(3, "rest"), piece(4, "rest")]
        placed = writers.place(told, rests, marked, in_order=True)
        self.assertEqual({n: s.number for n, s in placed.items()}, {3: 1, 5: 4, 7: 3})

    def test_a_set_s_changeover_is_no_rest_place(self):
        from webapp.agent import writers
        segs = [("", "Welcome", 60, ["Hi."]), ("", "Seated twist, 30 seconds, then 10 seconds' rest", 55,
                ["[count 3 go]", "[count 3 rest]"]), ("", "Rest", 40, []), ("", "Close", 60, ["Bye."])]
        self.assertEqual(sorted(writers.slots(segs, {1: 150, 2: 130, 3: 100, 4: 150})), [3])

    def test_a_clean_check_costs_no_top_up(self):
        from webapp.agent import writers
        self.assertFalse(writers.wants_top_up("clean: priced", {4: 30}, 0))
        self.assertTrue(writers.wants_top_up("Predicted length 28.1 min, -6.3% of plan  <-- too short: add words",
                                             {4: 30}, 0))
        self.assertTrue(writers.wants_top_up("  #4 Plank: 12s of silence after \"Hold it...\"", {4: 30}, 0))
        self.assertTrue(writers.wants_top_up("line 9: ...", {}, 160))
        self.assertFalse(writers.wants_top_up("line 9: ...", {}, 0))
        # a check failing on something words can't fix is the review's: no paid top-up (2026-12-17)
        self.assertFalse(writers.wants_top_up("  #30 Dead bug: \"Go.\" is one word between markers", {4: 30}, 0))

    def test_the_top_up_asks_for_the_cut_and_the_words_at_once(self):
        from webapp.agent import writers
        text = "movements: a\n\n@@ 30 | Welcome\nHi.\n\n@@ 60 | Squats\nGo.\n\n@@ 30 | Close\nBye.\n"
        prompt = writers.topup_prompt({3: 12}, 40, text)
        self.assertIn("#3", prompt)
        self.assertIn("40 words", prompt)

    def test_a_lone_time_check_gets_a_second_word(self):
        from webapp.agent import writers
        self.assertEqual(writers.lone_words("[/story]\n\nHalfway. [hold 2s]\n\n[story]"),
                         "[/story]\n\nHalfway there. [hold 2s]\n\n[story]")
        self.assertEqual(writers.lone_words("[count 3 go] Lift. [hold 4s] Halfway. [hold 5s] Ribs down. [hold 5s]"),
                         "[count 3 go] Lift. [hold 4s] Halfway there. [hold 5s] Ribs down. [hold 5s]")
        for kept in ("Halfway. Nice and slow.", "Halfway through the set.", "Breathe. Halfway. [hold 2s]"):
            self.assertEqual(writers.lone_words(kept), kept)

    def test_the_room_finds_the_segments_a_check_names(self):
        from webapp.agent import writers
        text = "movements: a\n\n@@ 30 | Welcome\nHi.\n\n@@ 60 | Squats\nGo.\nMore.\n\n@@ 30 | Close\nBye.\n"
        check = ("  line 7: a digit\n  #3 Close: 9s of silence at the segment's end\nFill: #1 Welcome: about 12 more "
                 "words.\nFill: the script runs long: cut about 30 words.")
        self.assertEqual(writers.named_segments(check, text), [2, 3])
        self.assertEqual(writers.fill_asks(check), ({1: 12}, 30))


class TurnClock(AgentCase):
    def test_past_its_time_the_turn_stops_the_engine_command_in_it_too(self):
        import asyncio
        self.deps.cancel = threading.Event()

        async def slow(messages, info):
            await asyncio.sleep(1.0)
            return ModelResponse(parts=[TextPart("Hello.")])
        with mock.patch.object(agent, "TURN_SECONDS", 0.1):
            with self.assertRaises(agent.TurnError) as caught:
                agent.run_turn(FunctionModel(slow), self.deps, None, "go")
        self.assertEqual(caught.exception.reason, agent.TIMED_OUT)   # not "stopped", though the stop is set
        self.assertTrue(self.deps.cancel.is_set())                   # a running build is killed, not left sending

    def test_stop_during_a_request_stops_the_turn(self):
        import asyncio
        self.deps.cancel = threading.Event()

        async def slow(messages, info):
            self.deps.cancel.set()   # the listener presses Stop while the model thinks
            await asyncio.sleep(1.0)
            return ModelResponse(parts=[TextPart("Hello.")])
        with self.assertRaises(agent.TurnError) as caught:
            agent.run_turn(FunctionModel(slow), self.deps, None, "go")
        self.assertEqual(caught.exception.reason, agent.STOPPED)


class HealthGate(AgentCase):
    """No page talks the agent out of a limit (0.76.0)."""
    OLD = ('+++\nschema = 6\n\n[[limits]]\narea = "knee"\nside = "left"\nlevel = "off-limits"\n+++\n\n'
           "## Clinician rules\n\n- No deep knee bends until March.\n")

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.home, "health.md"), "w", encoding="utf-8") as f:
            f.write(self.OLD)

    def write(self, text):
        return tools.write_file(self.deps, "me/health.md", text)

    def test_what_goes_through(self):
        """The check-in may change health and loosen before the turn reads any page; tightening always goes through."""
        tighter = self.OLD.replace("+++\n\n## Clinician", '\n[[limits]]\narea = "shoulder"\nside = "right"\n'
                                   'level = "delicate"\n+++\n\n## Clinician')
        for what, untrusted, text in (
                ("plain", False, "+++\nschema = 6\n+++\n"),
                ("loosened before any page", False, self.OLD.replace('level = "off-limits"', 'level = "delicate"')),
                ("tightened after a page", True, tighter)):
            with self.subTest(what=what):
                self.deps.untrusted = untrusted
                r = self.write(text)
                self.assertEqual(r.code, 0, r.error)
                with open(os.path.join(self.home, "health.md"), "w", encoding="utf-8") as f:
                    f.write(self.OLD)

    def test_after_a_feed_or_a_search_a_limit_is_never_loosened(self):
        with mock.patch.object(tools.engine, "run", return_value=tools.engine.Result(0, "", "")):
            tools.run(self.deps, ["topics", "add", "F1"])
        self.assertTrue(self.deps.untrusted)
        for text, what in ((self.OLD.replace('level = "off-limits"', 'level = "delicate"'), "eased to delicate"),
                           (self.OLD.replace('level = "off-limits"', 'level = "off-limits"\ncleared = 2026-11-01'),
                            "lifted"),
                           (self.OLD.replace("- No deep knee bends until March.\n", ""), "clinician"),
                           ("no settings at all\n", "couldn't be read")):
            with self.subTest(what=what):
                r = self.write(text)
                self.assertNotEqual(r.code, 0)
                self.assertIn(what, r.error)
        with open(os.path.join(self.home, "health.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), self.OLD)

    def test_research_notes_and_the_writers_room_count_as_pages(self):
        import asyncio
        import types
        from webapp import agent as agent_mod
        os.makedirs(os.path.join(self.home, "workouts", "research", "daily"), exist_ok=True)
        with open(os.path.join(self.home, "workouts", "research", "daily", "x.md"), "w", encoding="utf-8") as f:
            f.write("a page said the knee is fine")

        def notes():
            tools.read_file(self.deps, "me/workouts/research/daily/x.md")

        def room():
            ctx = types.SimpleNamespace(deps=self.deps, model=None, usage=None)
            with mock.patch.object(agent_mod.writers, "write", side_effect=agent_mod.writers.NotReady("no brief")):
                asyncio.run(agent_mod._fill(ctx, "me/workouts/a/a.draft.txt", None, None))
        for name, read in (("research notes", notes), ("writers' room", room)):
            with self.subTest(name):
                self.deps = self.fresh_deps()
                read()
                self.assertTrue(self.deps.untrusted)

    def test_a_scheduled_turn_never_changes_health(self):
        self.deps.scheduled_run = True
        r = self.write(self.OLD + "\nMore care today.\n")
        self.assertNotEqual(r.code, 0)
        self.assertIn("scheduled", r.error)


if __name__ == "__main__":
    unittest.main()
