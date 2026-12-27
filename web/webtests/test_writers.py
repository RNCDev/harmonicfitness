"""The writers' room (the site's way since 0.51.0; researcher, host and review, with code's coaching sheets since 0.105.3): what code does
around the models, without them."""
import asyncio
import concurrent.futures
import json
import os
import sys
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import agent  # noqa: E402
from webapp.agent import blockwriter, tools, writers  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


class Switch(unittest.TestCase):
    def test_stop_ends_a_writers_room_a_clean_skeleton_started(self):
        import asyncio
        import threading
        import time
        from unittest import mock
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-11-01", now="2026-11-01 Sunday 08:00",
                          writers="three", cancel=threading.Event())
        deps.reports["me/x.draft.txt"] = "the budgets"
        ctx = type("Ctx", (), {"deps": deps})()
        cancelled = []

        async def fill(ctx_, path, name, coach):
            try:
                await asyncio.sleep(30)   # a room still writing
            except asyncio.CancelledError:
                cancelled.append(path)
                raise
        loop = asyncio.new_event_loop()
        threading.Thread(target=loop.run_forever, daemon=True).start()
        self.addCleanup(loop.call_soon_threadsafe, loop.stop)
        deps.loop = loop
        threading.Timer(0.2, deps.cancel.set).start()   # the listener presses Stop
        clean = tools.ToolResult(code=1, output="", error="A skeleton, no words yet")
        began = time.monotonic()
        with mock.patch.object(agent, "_fill", fill):
            out = agent._chain(ctx, "me/x.draft.txt", clean, "W", "Coach Freya")
        self.assertLess(time.monotonic() - began, 3)
        self.assertTrue(out.refused)
        time.sleep(0.1)
        self.assertEqual(cancelled, ["me/x.draft.txt"])   # the room's model calls stop with it


class Sheets(unittest.TestCase):
    """The one writer (writers.ONE_WRITER) gets each segment's coaching from code: a one-sided limit's flag must
    reach the set that names the movement, every time it's named, as the trainer's notes carried it before."""
    ABOUT = ("  single-arm row (standing, one side at a time):\n    Setup: Hinge forward.\n    Cues: Pull to the hip.\n"
             "    Faults: If you twist, square up.\n  glute bridge (lying):\n    Setup: Lie on your back.\n"
             "    Cues: Ribs down.\n")
    MENU = ("- **single-arm row** (`single-arm-row`): standing; dumbbell; load on today's limits: shoulder 1. "
            "(healthy side only)\n- **glute bridge** (`glute-bridge`): lying; bodyweight.\n"
            "Work the left side only: the right shoulder rests.")
    SEGS = [("", "Welcome", 40, []), ("", "Single-arm row, left arm, forty seconds", 60, []), ("", "Rest", 30, []),
            ("", "Glute bridge, forty seconds", 60, []), ("", "Single-arm row, left arm, again", 60, []),
            ("", "Close", 30, [])]

    def test_a_healthy_side_only_movement_is_flagged_wherever_its_set_is(self):
        notes = writers.sheets(self.SEGS, self.ABOUT, self.MENU)
        for n in (2, 5):
            self.assertIn("Healthy side only", notes[n])
            self.assertIn("Work the left side only", notes[n])
        self.assertNotIn("Healthy side only", notes[4])
        self.assertIn("First set of it", notes[2])
        self.assertIn("A later set of it", notes[5])

    def test_the_welcome_asks_for_the_sessions_rules(self):
        self.assertIn("rules this session needs", writers.sheets(self.SEGS, self.ABOUT, self.MENU)[1])


class MenuEntries(unittest.TestCase):
    def test_a_repeated_movement_keeps_its_limit(self):
        menu = ("### squat\n- **goblet squat** (`goblet-squat`, liked, in the last session, and 2 of the last 4): standing; "
                "load on today's limits: low-back 1; LIGHT ONLY today.\n- **air squat** (`air-squat`): standing.")
        self.assertIn("LIGHT ONLY", writers._menu_entries(menu, ["goblet-squat"]))
        self.assertNotIn("air squat", writers._menu_entries(menu, ["goblet-squat"]))


class Stock(unittest.TestCase):
    """The researcher is handed the stock's pieces from the engine's content plan, as tools.run returns it (0.76.0:
    the plan's paths are me/... by then, which the old pattern never matched)."""

    def setUp(self):
        import shutil
        import tempfile
        from webapp import folder
        root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
        self.home = tempfile.mkdtemp(prefix="hf-stock-")
        self.addCleanup(shutil.rmtree, self.home, True)
        folder.materialize(folder.seed(root), self.home)
        os.makedirs(os.path.join(self.home, "workouts", "research", "reserve"), exist_ok=True)
        with open(os.path.join(self.home, "workouts", "research", "reserve", "moon-dust.md"), "w",
                  encoding="utf-8") as f:
            f.write("# Moon dust\n- Topic: space\n- Format: one strange fact\n- Source: https://example.org/moon\n"
                    "- Good until: evergreen\n\nThe dust smells of spent gunpowder, the astronauts said.\n")
        self.deps = tools.Deps(engine_root=root, home=self.home, keys={}, today="2026-11-09",
                               now="2026-11-09 Monday 08:00")

    def test_a_stock_path_outside_the_folder_is_never_read(self):
        self.assertEqual(writers._stock(self.deps, "- space / fact: x (me/../../etc/passwd.md, slug x)"), "")

    def test_a_stock_piece_is_no_told_title(self):
        # on the never-again list, a stock piece the researcher is handed could never be told
        plan = ("## Told\n- 2026-12-01 space / number: Moon dust\n\n## Stock\n- space / explainer: Why Venus spins "
                "backwards (me/workouts/research/reserve/venus.md, slug venus)")
        self.assertEqual(writers.told_titles(plan), ["Moon dust"])


class Retold(unittest.TestCase):
    """A story told before doesn't come back: the Plante mask story, logged twice by title alone, came back a third
    time told from another angle, and the researcher's second pass was never checked (2026-11-30)."""
    TOLD = [{"title": "Jacques Plante introduces the goalie face mask", "date": "2026-11-02", "format": "history",
             "who": ["Jacques Plante"], "what": "A goalie cut by a shot came back wearing a mask.", "when": "1959"}]

    def story(self, n, title, text="-", **k):
        return writers.Told(**{"number": n, "topic": "USA Hockey", "format": "profile", "title": title, "source": "-",
                               "text": text, **k})

    def check(self, stories, told, verdicts=(), today="2026-12-27"):
        """(what retellings finds, the prompts its model was sent), the model answering `verdicts`."""
        asked = []

        async def ask(deps, who, agent, model, prompt, *a, **k):
            asked.append(prompt)
            if isinstance(verdicts, Exception):
                raise verdicts
            return SimpleNamespace(output=writers.Verdicts(stories=[writers.Verdict(number=n, repeats=r) for n, r in verdicts]))
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today=today, now=today + " 08:00")
        with mock.patch.object(writers, "_ask", ask):
            return asyncio.run(writers.retellings(deps, None, None, stories, writers.ToldIndex(told, today))), asked

    def test_the_same_article_or_title_is_a_repeat_with_no_model(self):
        """Settled by code. A venue's page and a news title come round, so for those the page never counts and the title
        only in its first days."""
        page = "https://library.example.org/calendar/speakers-2026"
        told = [{"title": "Kites slump", "date": "2026-12-20", "format": "quick_hit", "news": True,
                 "source": "https://www.example.com/kites-recap-1220/"},
                {"title": "Space talk", "date": "2026-12-26", "format": "whats_on", "news": True, "source": page}]
        got, asked = self.check([self.story(1, "Another day", source=told[0]["source"].rstrip("/")),
                                 self.story(2, "The Space Talk!"), self.story(3, "Kites slump"),
                                 self.story(4, "Ruth Okafor speaks", source=page)], told)
        self.assertEqual((got, asked), ({1: "Kites slump", 2: "Space talk"}, []))

    def test_shared_words_alone_never_make_a_repeat(self):
        """2026-12-27: a player's story was dropped for sharing "team" and "year" with a year-end round-up."""
        told = [{"title": "The team's year in review", "who": ["The Kites"], "what": "The team ended the year third.",
                 "date": "2026-12-20", "format": "roundup"}]
        got, asked = self.check([self.story(1, "Ada Quill's long year", "The team kept her on for a year.", about="Ada Quill")], told)
        self.assertEqual((got, asked), ({}, []))

    def test_a_shared_name_is_put_to_the_model_and_its_answer_stands(self):
        """The same person can be in another story: the model compares what happened. A name given in part, or only in the
        story's words with its fingerprint left empty, is still compared; one never compared can't be called a repeat."""
        again = self.story(1, "The night he refused", "Then Jacques Plante came back in a mask.")
        other = self.story(2, "Plante knits", about="Plante | -")
        new = self.story(3, "Mercury", about="BepiColombo")
        got, asked = self.check([again, other, new], self.TOLD, [(1, 1), (2, 0), (3, 1), (9, 1), (2, 7)])
        self.assertEqual((got, len(asked)), ({1: self.TOLD[0]["title"]}, 1))
        self.assertNotIn("Mercury", asked[0])

    def test_a_team_told_often_never_hides_the_storys_own_person(self):
        old = {"title": "Quill's long night", "date": "2026-10-20", "who": ["Ada Quill"]}
        told = [old, *({"title": f"Kites game {n}", "date": f"2026-12-{n}", "who": ["The Kites"]} for n in range(10, 24))]
        near = writers.near(self.story(1, "One night", about="Ada Quill; The Kites | 1959"), writers.ToldIndex(told))
        self.assertEqual((near[0]["title"], len(near)), (old["title"], writers.NEAR))

    def test_a_check_that_fails_drops_nothing(self):
        got, asked = self.check([self.story(1, "Plante's mask", about="Jacques Plante")], self.TOLD, RuntimeError("no"))
        self.assertEqual((got, len(asked)), ({}, 1))

    def test_old_news_is_off_the_never_again_list(self):
        told = [{"title": "Kites slump", "date": "2026-12-05", "news": True}, {"title": "The mask", "date": "2026-11-20"}]
        self.assertEqual(writers.still_told(writers.ToldIndex(told, "2026-12-17")), ["The mask"])
        self.assertEqual(writers.article("https://club.example.com/calendar?month=12"), "")
        self.assertEqual(writers.article("https://www.example.com/route-2027/?utm_source=rss"),
                         writers.article("https://example.com/route-2027/"))

    def test_an_older_item_is_described_once_and_a_failure_keeps_it(self):
        told = [dict(self.TOLD[0]), {"title": "An old one", "date": "2026-11-01", "keys": ["reed"]}]
        saved = []

        async def ask(*a, **k):
            return SimpleNamespace(output=writers.Prints(items=[
                writers.Print(number=1, about="Bo Reed | He won. | -"), writers.Print(number=8, about="No one")]))

        async def broken(*a, **k):
            raise RuntimeError("no")
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-12-27", now="2026-12-27 08:00")
        with mock.patch.object(writers, "_save_prints", lambda d, rows: saved.extend(rows)):
            with mock.patch.object(writers, "_ask", broken):
                self.assertEqual(asyncio.run(writers.described(deps, None, None, told)), told)
            with mock.patch.object(writers, "_ask", ask):
                asyncio.run(writers.described(deps, None, None, told))
                self.assertEqual(asyncio.run(writers.described(deps, None, None, told))[1]["who"], ["Bo Reed"])
        self.assertEqual(saved, [{"date": "2026-11-01", "title": "An old one", "who": ["Bo Reed"], "what": "He won.", "when": ""}])

    def test_a_told_list_that_cant_be_read_is_logged(self):
        """With no told list from content plan --json, the stories are checked against the plan's list alone, and
        the worker's log says so (never silently)."""
        from unittest import mock
        logged = []
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-11-30", now="2026-11-30 Monday 08:00",
                          log=logged.append)
        from webapp import engine
        with mock.patch.object(engine, "run", return_value=engine.Result(1, "", "no plan")):
            self.assertEqual(writers.checked_told(deps, 30), [])
        self.assertTrue(any("told check" in line for line in logged), logged)

    def test_a_long_told_list_is_read_whole(self):
        """A year of told stories makes the plan's JSON longer than a tool's output may be: the check still reads
        every title (cut there, the JSON couldn't be read and nothing was checked)."""
        from unittest import mock
        from webapp import engine
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-11-30", now="2026-11-30 Monday 08:00")
        many = [{"title": f"Story number {i} " + "x" * 60, "keys": ["k"]} for i in range(3000)]
        plan = json.dumps({"told_checked": many})
        self.assertGreater(len(plan), tools.LIMIT)
        with mock.patch.object(engine, "run", return_value=engine.Result(0, plan, "")):
            self.assertEqual(len(writers.checked_told(deps, 30)), 3000)

    def test_the_second_research_pass_is_checked_too(self):
        import asyncio
        from unittest import mock
        first = [self.story(1, "Plante's mask", "Jacques Plante, goalie, face mask, 1959."),
                 self.story(2, "Mercury orbit", "BepiColombo entered orbit.")]
        second = [self.story(1, "Plante again", "Jacques Plante put on his goalie face mask.")]

        class Answer:
            def __init__(self, stories):
                self.output = type("Out", (), {"stories": stories})()

            def all_messages(self):
                return []
        same = SimpleNamespace(output=writers.Verdicts(stories=[writers.Verdict(number=1, repeats=1)]))
        answers = iter([Answer(first), same, Answer(second), same])

        async def ask(*a, **k):
            return next(answers)
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-11-30", now="2026-11-30 Monday 08:00")
        quiet = tools.ToolResult(code=0, output="", error="")
        with mock.patch.object(writers, "_ask", ask), mock.patch.object(writers.tools, "run", lambda *a, **k: quiet), \
                mock.patch.object(writers, "checked_told", lambda *a, **k: self.TOLD), \
                mock.patch.object(writers.tools, "_mine", lambda *a, **k: (None, None)):
            got = asyncio.run(writers.stories(deps, None, None, "me/x.draft.txt", 20))
        self.assertEqual([s.title for s in got], ["Mercury orbit"])   # the retelling asked again came back: dropped


class OwnModels(unittest.TestCase):
    """A writer may write with a model of its own (writers.MODELS): the turn makes it, so its cost is counted,
    and a call to it is paid for once."""

    def deps(self, made=None):
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-12-16", now="2026-12-16 Wednesday 08:00")
        if made is not None:
            deps.model_for = lambda model_id: made.setdefault(model_id, object())
        return deps

    def test_a_writer_with_no_model_of_its_own_writes_with_the_turns(self):
        from unittest import mock
        turn, made = object(), {}
        with mock.patch.dict(writers.MODELS, {"research": "a/cheap"}, clear=True):
            self.assertIs(writers.writer_model(self.deps(made), "host", turn), turn)
            self.assertIs(writers.writer_model(self.deps(), "research", turn), turn)   # nothing to make one with
            # a top-up goes on from the researcher's own conversation: never another model's
            deps = self.deps(made)
            self.assertIs(writers.writer_model(deps, "top-up", turn), writers.writer_model(deps, "research", turn))
        self.assertEqual(list(made), ["a/cheap"])

    def asked(self, model_id):
        """How often a writer's call is sent when the model answers 504 each time."""
        import asyncio
        from unittest import mock

        from pydantic_ai.exceptions import ModelHTTPError
        from webapp import providers
        model = providers.model_for("openrouter", "sk-or-test", model_id)
        sent = []

        async def request(self_, messages, settings, params):
            sent.append(settings)
            raise ModelHTTPError(504, model_id, "deadline exceeded")
        with mock.patch.object(type(model), "request", request), self.assertRaises(ModelHTTPError):
            asyncio.run(writers._ask(self.deps(), "host", writers.HOST, model, "write it", None, "MEDIUM"))
        return sent

    def test_only_a_gemini_model_is_asked_again(self):
        self.assertEqual(len(self.asked("google/gemini-3.8-flash")), 2)   # MEDIUM, then LOW
        sent = self.asked("anthropic/claude-haiku-5.5")
        self.assertEqual(len(sent), 1)   # a second ask would be paid for twice, on a patience never measured for it
        self.assertIn("openrouter_reasoning", sent[0])   # and it thinks as hard as the writer it replaced


class BlockWriter(unittest.TestCase):
    """A block draft (blockwriter): code keeps the clock and the host is asked once for the whole session. The build
    makes what it writes ready to record (tools/mend.py), so nothing goes back to it."""
    PATH = "me/workouts/2026-12-26-strength-30/2026-12-26-strength-30.draft.txt"
    SKELETON = ("movements: glute-bridge, step-up\nclock: blocks\n\n@@ 60 | talk | Welcome\n\n"
                "@@ 30 | rest step-up 1 | Rest\n\n@@ 40 | work step-up 1 right | Step-up set 1, 40 seconds, right side only\n\n"
                "@@ 90 | rest glute-bridge 1 | Rest\n[story] [/story]\n\n@@ 45 | work glute-bridge 1 | Glute bridge\n\n"
                "@@ 5 | rest | Rest\n\n@@ 30 | talk | Close\n")
    WORDS = [dict(least=a, most=b, closing=c) for a, b, c in
             ((130, 145, 0), (50, 57, 0), (60, 66, 12), (170, 190, 0), (70, 78, 12), (0, 0, 0), (50, 60, 0))]
    LIMIT = ("- **knee delicate, left side**: light loads only on the left knee.\n"
             "  - Opening (say it in the opening, in your words): \"Your left knee stays light today.\"\n"
             "  - Stop that movement on: a pinch at the front of the knee; the knee catching.\n\n"
             "Clinician rules (say them in the clinician's words):\n- No kneeling until the surgeon clears it.\n")
    BRIEF = ("# Today's brief: strength, 30 minutes\n\n## The listener\n- Name: Jo\n- Level: novice, in their words.\n\n"
             "## Today's limits\n" + LIMIT + "\n"
             "## Safe menu\n### hinge\n- **glute bridge** (`glute-bridge`): lying; bodyweight.\n\n### Healthy side only\n"
             "Only the named side works.\n- **step-up** (`step-up`): standing, right side only; chair.\n\n"
             "## Equipment notes\nA chair.\n")
    ABOUT = ("  step-up (standing, one side at a time):\n    Setup: Foot flat on the chair.\n"
             "    Rep: Stand up on it, then step down. Count reps on each side.\n  glute bridge (lying):\n"
             "    Setup: Lie on your back.\n")
    PROFILE = ("+++\nname = \"Jo\"\n+++\n## Basics\n- Neighborhood: Elm Street\n- Training background and current fitness: Two years of "
               "kettlebells.\n- Goals right now:\n## Listening setup\n- Delivery wanted: Calm, a little dry.\n")
    CLEAN = "  #  secs words least  most  talk  room  label\n  1    60   140   130   145  50.0  55.0  Welcome\n  warning: #1 Welcome: a note"
    AI, KNEE, HEART = ("An AI made this session, not a human trainer.",
                       "Your left knee stays light, and a pinch or a catch in it means stop that move.",
                       "Sharp pain means leave that move. Chest pain or feeling faint means stop and get help.")
    WELCOME = "\n\n".join(("Hello, Jo.", AI, KNEE, HEART, "Let's begin."))

    TOLD_FACT = "Venus spins backwards slower than walking pace"

    def script(self, **changed):
        said = {1: self.WELCOME, 2: "Step-up next.", 3: "Up you come.",
                4: "Good.\n\n[story]\nArmstrong and Collins argued.\n[/story]\n\nGlute bridge next.",
                5: "Lift, and breathe.", 7: "That's us."}
        said.update({int(n[1:]): text for n, text in changed.items()})
        return blockwriter.Script(blocks=[blockwriter.BlockTalk(number=n, text=text) for n, text in said.items()])

    def write(self, scripts, checks, tales=True, short=()):
        """blockwriter's draft, with the host's answers and the build's checks given in turn, and what was asked."""
        import asyncio
        import shutil
        import tempfile
        from unittest import mock
        home = tempfile.mkdtemp(prefix="hf-blocks-")
        self.addCleanup(shutil.rmtree, home, True)
        deps = tools.Deps(engine_root=ROOT, home=home, keys={}, today="2026-12-26", now="2026-12-26 Saturday 08:00",
                          writers="three", lean=True, brief_coach="Coach Mike")
        full, _ = tools._mine(deps, self.PATH)
        os.makedirs(os.path.dirname(full))
        for name, text in ((full, self.SKELETON), (full[:-len(".draft.txt")] + ".brief.md", self.BRIEF),
                           (os.path.join(home, "profile.md"), self.PROFILE)):
            with open(name, "w", encoding="utf-8") as f:
                f.write(text)
        asked, checks, scripts = [], list(checks), list(scripts)

        async def ask(deps_, who, agent_, model, prompt, usage, level, capabilities=(), history=None, **more):
            asked.append((who, prompt))
            out = (blockwriter.Tales(stories=[blockwriter.Tale(
                number=1, topic="Space", title="Moon dust", source="-", surprise="It smelled of gunpowder.", ending="They agreed on wet ashes.",
                material="Neil Armstrong and Michael Collins argued over the dust.")] * tales + list(short)) if who == "research" else scripts.pop(0))
            return type("R", (), {"output": out, "all_messages": lambda self: []})()

        def run(deps_, argv, *a, **k):
            if argv[0] == "build":
                code, text = checks.pop(0)
                return tools.ToolResult(code=code, output=text)
            return tools.ToolResult(code=0, output=self.ABOUT if argv[0] == "movements" else "")
        with mock.patch.object(writers, "_ask", ask), mock.patch.object(tools, "run", run), \
                mock.patch.object(tools, "block_words", lambda *a: self.WORDS):
            draft, self.note = asyncio.run(writers.write(deps, None, None, self.PATH))
        return draft, [p for who, p in asked if who == "host"], deps

    def test_a_clean_script_is_one_request_that_leaves_the_clock_to_code(self):
        draft, hosts, deps = self.write([self.script()], [(0, self.CLEAN)])
        self.assertEqual(len(hosts), 1)   # a warning is no reason to ask again
        for said in ("5 | Work, 45 s | 78 words, and in `last`, once the clock has said ten seconds are left, up to 12", "It smelled of gunpowder", "always told: They agreed on wet ashes", "Name: Jo"):
            self.assertIn(said, hosts[0])
        for marker in ("[hold", "[count", "[cue", "[reps"):
            self.assertNotIn(marker, hosts[0] + draft)
        self.assertEqual([ln for ln in draft.split("\n") if ln.startswith("@@")],
                         [ln for ln in self.SKELETON.split("\n") if ln.startswith("@@")])
        self.assertEqual(len(deps.told["items"]), 1)

    def test_the_host_reads_who_they_are_and_what_is_limited_today(self):
        _, hosts, _ = self.write([self.script()], [(0, self.CLEAN)])
        for said in ("Two years of kettlebells.", "Calm, a little dry.", "a pinch at the front of the knee",
                     "in your own words: Your left knee stays light today.", "in the clinician's words", "until the surgeon clears it"):
            self.assertIn(said, hosts[0])
        self.assertNotIn("Elm Street", hosts[0])
        self.assertNotIn("Goals right now", hosts[0])   # left blank

    def test_a_one_sided_movement_s_notes_never_mention_the_other_side(self):
        _, hosts, _ = self.write([self.script()], [(0, self.CLEAN)])
        self.assertIn("Stand up on it, then step down.", hosts[0])
        self.assertIn("the right side only", hosts[0])
        self.assertNotIn("each side", hosts[0])

    def test_the_host_is_asked_once_whatever_the_check_says(self):
        bad = (1, "1 lint issue(s).\n  #  secs words\n  5    45    99    70    78  50.0  40.0  Glute bridge\n  #5 Glute bridge: its talk runs 9.0 s over\n")
        _, hosts, _ = self.write([self.script()], [bad])
        self.assertEqual(len(hosts), 1)
        self.assertIn("the build says what's left", self.note)

    def test_a_block_the_host_missed_never_holds_up_the_rest(self):
        script = self.script()
        script.blocks = [b for b in script.blocks if b.number not in (4, 5)]
        draft, _, _ = self.write([script], [(0, self.CLEAN)])
        self.assertIn("Next is the glute bridge.", draft)
        self.assertEqual(tools.empty_segments(draft)[1], 0)

    def test_a_limit_from_the_check_in_is_checked_like_any_other(self):
        row = self.LIMIT.replace("side**:", "side** (today only, from the check-in):")
        self.assertEqual(blockwriter.todays_limits(row), blockwriter.todays_limits(self.LIMIT))
        self.assertEqual(len(blockwriter.todays_limits(row)), 1)

    def test_every_story_has_the_room_and_no_counted_or_hard_set_has_one(self):
        rows = [("talk", 90, "", 0, "", 0, "", 200), ("rest", 30, "march", 1, "", 0, "", 55), ("work", 45, "march", 1, "", 0, "easy", 70)]
        for r in (1, 2, 3):   # three rounds of five, a long rest between them
            for move, work, reps in (("squat", "steady", 0), ("press", "steady", 10), ("climber", "hard", 0), ("lunge", "steady", 0),
                                     ("bridge", "steady", 0)):
                long = r > 1 and move == "squat"
                rows += [("rest", 92 if long else 40, move, r, "", 0, "", 180 if long else 60), ("work", 60, move, r, "", reps, work, 75)]
        rows += [("rest", 30, "stretch", 1, "", 0, "", 55), ("work", 60, "stretch", 1, "", 0, "easy", 75), ("talk", 90, "", 0, "", 0, "", 200)]
        blocks = [blockwriter.Block(n, kind, secs, "", move, r, side, reps, 40, most, 0, work)
                  for n, (kind, secs, move, r, side, reps, work, most) in enumerate(rows, 1)]
        places = blockwriter.story_places(blocks)
        self.assertEqual([[b.kind for b in run] for run in places], [["rest"], ["rest"], ["rest", "work", "rest"]])
        for run in places:
            self.assertGreaterEqual(sum(b.room for b in run), blockwriter.STORY_ROOM)
            self.assertFalse(any(b.reps or b.work == "hard" or b.set < 2 for b in run))
        short = [replace(b, most=min(b.most, 45)) for b in blocks]
        self.assertEqual(blockwriter.story_places(short), [])   # a gap, sooner than a squeezed story

    def test_the_last_story_ends_in_the_cool_down(self):
        rows = [("rest", 60, "squat", 2, "", "", 130), ("work", 45, "squat", 2, "", "steady", 80), ("rest", 20, "row", 2, "", "", 30),
                ("work", 45, "row", 2, "", "steady", 80), ("work", 45, "climber", 2, "", "hard", 60), ("rest", 25, "fold", 1, "", "", 40),
                ("work", 30, "fold", 1, "Cool-down: Fold", "easy", 48), ("work", 60, "breath", 1, "Cool-down: Breath", "breathing", 80)]
        blocks = [blockwriter.Block(n, kind, secs, label, move, r, "", 0, 20, most, 0, work)
                  for n, (kind, secs, move, r, label, work, most) in enumerate(rows, 1)]
        numbers = lambda places: [[b.number for b in run] for run in places]   # noqa: E731
        self.assertEqual(numbers(blockwriter.with_closing(blocks, [])), [[1, 2, 3, 4, 7]])   # none in a hard set, a lesson or breathing
        self.assertEqual(numbers(blockwriter.with_closing(blocks, [blocks[:2]])), [[1, 2], [3, 4, 7]])
        self.assertEqual(numbers(blockwriter.with_closing(blocks, [blocks[:4]])), [[1, 2, 3, 4, 7]])   # too little left: carried on
        self.assertEqual(numbers(blockwriter.with_closing(blocks[:6], [blocks[:2]])), [[1, 2, 3, 4]])   # nothing held: the last sets

    def test_a_story_opens_a_session_whose_first_comes_late(self):
        rows = [("talk", 60, "", 0, "Welcome", "", 200), ("rest", 20, "roll", 1, "", "", 40), ("work", 40, "roll", 1, "Warm-up: Roll", "easy", 90),
                ("rest", 20, "march", 1, "", "", 40), ("work", 40, "march", 1, "Warm-up: March", "easy", 90),
                ("work", 200, "squat", 1, "Squat", "steady", 400), ("rest", 60, "squat", 2, "", "", 180)]
        blocks = [blockwriter.Block(n, kind, secs, label, move, r, "", 0, 20, most, 0, work)
                  for n, (kind, secs, move, r, label, work, most) in enumerate(rows, 1)]
        late = [[blocks[6]]]
        self.assertEqual([[b.number for b in run] for run in blockwriter.with_opening(blocks, late)], [[3, 5], [7]])
        self.assertEqual(blockwriter.with_opening(blocks, [[blocks[2]]]), [[blocks[2]]])   # one is told early already
        hard = [replace(b, work="hard") if b.work == "easy" else b for b in blocks]
        self.assertEqual(blockwriter.with_opening(hard, late), late)

    def test_a_storys_ending_left_out_is_taken_from_its_own_words(self):
        """Four whole stories were thrown away for an empty field (2026-12-27), and one nobody would retell is told last."""
        made = blockwriter.Tales(stories=[blockwriter.Tale(number=n, title=f"T{n}", topic="-", source="s", material="word " * 260) for n in (1, 2)])
        read = blockwriter.Fit(missing=[], flat=[1], endings=[blockwriter.Ending(number=n, ending="They won it by a single late goal.") for n in (1, 2)])
        flat = set()

        async def ask(*a, **k):
            return SimpleNamespace(output=read)

        async def go():
            wanted = concurrent.futures.Future()
            wanted.set_result([])
            check = blockwriter.teller(SimpleNamespace(log=None), None, None, 2, wanted, flat)._output_validators[0].function
            for _ in range(2):   # sent back twice at most
                with self.assertRaises(blockwriter.ModelRetry):
                    await check(made)
            return await check(made)
        with mock.patch.object(writers, "_ask", ask), mock.patch.object(writers, "logline", lambda *a: None):
            got = asyncio.run(go())
        self.assertTrue(all(s.ending for s in got.stories))
        self.assertEqual(flat, {"T1"})

    def test_a_light_warm_up_set_is_not_counted_as_one_of_its_sets(self):
        rows = [("talk", "", 0, "Welcome")] + [(kind, "press", r, label) for r, label in enumerate(
            ("Warm-up: Press, 8 reps", "Press set 1", "Press set 2"), 1) for kind in ("rest", "work")] + [("talk", "", 0, "Goodbye")]
        blocks = [blockwriter.Block(n, kind, 45, label, move, r, "", 0, 20, 80)
                  for n, (kind, move, r, label) in enumerate(rows, 1)]
        order = blockwriter.running_order(blocks, {}, {}, set(), [])
        self.assertIn("press, its light warm-up set", order[2])
        self.assertIn("press, set 1 of 2", order[4])
        self.assertIn("press, set 2 of 2", order[6])

    def test_a_repeated_movement_keeps_its_notes_and_its_limit(self):
        menu = "- **goblet squat** (`goblet-squat`, liked, in the last session, and 2 of the last 4): standing; load on today's limits: low-back 1; LIGHT ONLY today."
        self.assertIn("LIGHT ONLY", writers._menu_entries("### squat\n" + menu, ["goblet-squat"]))
        self.assertIn("touches today's limit", blockwriter.notes("", menu, {}, "novice", {"goblet-squat"}))

    def test_last_time_is_set_beside_today_for_a_kept_movement(self):
        block = blockwriter.Block(1, "work", 45, "Overhead press set 1, 45 seconds, 50 lb pair, slow lowering", "overhead-press", 1, "", 0, 20, 80)
        brief = ("# B\n\n## Today in the week\n- Last session: 2026-12-25, 2 days ago, 20 min.\n- Last loads (for a movement you keep): "
                 "overhead press: 50 lb pair, aim for ten (2026-12-25); goblet squat: 15 lb (2026-12-25).\n")
        got = blockwriter.since_last(brief, [block], {"overhead-press": "overhead press"})
        self.assertIn("overhead press: last time 50 lb pair, aim for ten; today Overhead press set 1", got)
        self.assertNotIn("goblet", got)
        self.assertEqual(blockwriter.since_last("# B\n\n## Today in the week\n- No sessions logged yet.\n", [block], {}), "")

    def test_a_story_without_its_ending_is_never_started(self):
        from unittest import mock
        with mock.patch.object(blockwriter.Tale, "__init__", lambda self, _init=blockwriter.Tale.__init__, **kw: _init(self, **{**kw, "ending": ""})):
            hosts = self.write([self.script()], [(0, self.CLEAN)])[1]
        self.assertIn("None today: tell no stories", hosts[0])

    def test_a_set_s_last_line_comes_after_all_else_it_says(self):
        script = self.script()
        script.blocks[4].last = "Lower it down. " + "And stay there with me a moment longer than you would like to, breathing."
        draft, _, _ = self.write([script], [(0, self.CLEAN)])
        self.assertIn("Lift, and breathe.\n\n" + script.blocks[4].last + "\n", draft)   # whole, a long one too

    def test_code_leaves_a_block_draft_s_own_speech_alone(self):
        said = "@@ 60 | {}Welcome\nThe box here is your chair, and that is how hard it is by then.\n"
        block = "movements: step-up\nclock: blocks\n\n" + said.format("talk | ")
        self.assertEqual(tools.contract(block), (block, 0))
        self.assertGreater(tools.contract("movements: step-up\n\n" + said.format(""))[1], 0)

    def test_a_spare_in_the_welcome_that_holds_its_safety_is_always_heard(self):
        told = [("story", "Collins had chest pain."), ("extra", self.AI), ("", "Sharp pain means stop.")]
        self.assertIn(("safety", self.AI), blockwriter.with_safety(told, [], True))

    def test_a_block_returned_twice_keeps_both(self):
        twice = self.script()
        twice.blocks.append(blockwriter.BlockTalk(number=1, text="Off we go now."))
        draft, _, _ = self.write([twice], [(0, self.CLEAN)])
        self.assertIn(self.AI, draft)
        self.assertIn("Off we go now.", draft)

    def test_nothing_the_host_marks_can_fail_the_whole_draft(self):
        for said, kept in (("In. [pause three seconds] Out.", "In. Out."), ("In now [pause 4 seconds] out now", "In now [pause 4s] out now"),
                           ("In] and [out", "In and out"), ("In [pause a while] out [bell]", "In out"),
                           ("[story]\nDr. Erd\u0151s sat.\n[extra]\nHe stood.", "[story]\nDoctor Erdos sat.\n[/story]\n\n[extra]\nHe stood.\n[/extra]")):
            self.assertEqual(blockwriter.draft_text(blockwriter.paragraphs(said)), kept)

    def test_a_story_nobody_researched_is_taken_out(self):
        draft, prompts, _ = self.write([self.script()], [(0, self.CLEAN)], tales=False)
        self.assertNotIn("a story here", prompts[0])   # nor asked for
        self.assertIn("a story here", self.write([self.script()], [(0, self.CLEAN)])[1][0])
        self.assertNotIn("Armstrong", draft)
        self.assertIn("Glute bridge next.", draft)

    def test_a_short_item_said_is_logged_and_one_left_out_is_not(self):
        """Or a small fact would come back tomorrow; the host has them, and they are never taken for a story."""
        short = [blockwriter.Tale(number=n, topic="Space", title=title, source="-", kind=kind, material=text)
                 for n, title, kind, text in ((2, "Moon talk", "on", "A talk on moon rocks, Friday, at the library."),
                                              (3, "Slow Venus", "fact", "A day on Venus outlasts its year."))]
        script = self.script(b2="A day on Venus outlasts its year.\n\nStep-up next.")
        script.used = [3]
        draft, prompts, deps = self.write([script], [(0, self.CLEAN)], short=short)
        self.assertIn("- 2 (on near them): A talk on moon rocks", prompts[0])
        self.assertIn("[setup]\nStep-up next.", draft)
        told = " ".join(deps.told["items"])
        self.assertIn("Slow Venus", told)
        self.assertNotIn("Moon talk", told)
        draft, prompts, _ = self.write([script], [(0, self.CLEAN)], tales=False, short=short)
        self.assertNotIn("a story here", prompts[0])
        self.assertNotIn("Armstrong", draft)

    def test_a_short_item_told_before_is_dropped_with_no_second_request(self):
        import asyncio
        from unittest import mock
        first = self.TOLD_FACT
        found = blockwriter.Tales(stories=[
            blockwriter.Tale(number=1, topic="Space", title="Moon dust", source="-", material="Armstrong and Collins argued."),
            blockwriter.Tale(number=2, topic="Space", title=first, source="-", kind="fact", material=first + ".")])
        asked = []

        async def ask(*a, **k):
            asked.append(a)
            return type("R", (), {"output": found, "all_messages": lambda self: []})()
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-12-26", now="2026-12-26 Saturday 08:00")
        quiet = tools.ToolResult(code=0, output="", error="")
        with mock.patch.object(writers, "_ask", ask), mock.patch.object(writers.tools, "run", lambda *a, **k: quiet), \
                mock.patch.object(writers, "checked_told", lambda *a, **k: [{"title": first, "keys": []}]), \
                mock.patch.object(writers.tools, "_mine", lambda *a, **k: (None, None)):
            got = asyncio.run(writers.stories(deps, None, None, "me/x.draft.txt", 20, brief_for=writers.Brief(
                agent=blockwriter.TELLER, guide="find", ask="", count=3)))
        self.assertEqual(([s.title for s in got], len(asked)), (["Moon dust"], 1))

    def test_a_storys_opening_line_is_never_cut_from_a_full_rest(self):
        """The writer named her in an 18-second rest, the check cut that line to fit, and the set went on about "she"
        (2026-12-27): a rest too full gives its story's line to the set that goes on with it."""
        rest = blockwriter.Block(1, "rest", 18, "Rest", "goblet-squat", 2, "", 0, 5, 12)
        work = blockwriter.Block(2, "work", 45, "Squat", "goblet-squat", 2, "", 0, 60, 90)
        opening = "[story]\nAda Quill spent seventeen years on one idea.\n[/story]\n\nSquats next, {}."
        for setup, moved in (("set two, with the forty pound bell", True), ("set two", False)):
            said = blockwriter.written([rest, work], [
                blockwriter.BlockTalk(number=1, text=opening.format(setup)),
                blockwriter.BlockTalk(number=2, text="[story]\nShe never gave up.\n[/story]")], [], [mock.Mock()])
            self.assertEqual(["Ada" in para for _, para in said[2]], [True, False] if moved else [False], setup)
            self.assertEqual(any("Ada" in para for _, para in said[1]), not moved)

    def test_long_forms_are_said_as_people_say_them(self):
        """Never where it would change what's said: a sentence's end, a quote, or "he let us go"."""
        for long, short in (("I am Ada. We are here, and it is not far.", "I'm Ada. We're here, and it isn't far."),
                            ("Let us begin. Do not rush; you will not need to.", "Let's begin. Don't rush; you won't need to."),
                            ("He cannot stay.", "He can't stay.")):
            self.assertEqual(blockwriter.contracted(long), short)
        for same in ("Stay where you are.", "That's what it is about.", "He let us go home.", 'She said "I am not done" and ran.',
                     "As strong as you are today.", "See how far you are from it.", "Whatever it is that hurts.", "Let us know."):
            self.assertEqual(blockwriter.contracted(same), same)

    def test_an_item_cut_from_the_script_isnt_logged_as_told(self):
        talk, chip = (blockwriter.Tale(number=n, topic=k, title=k, source="-", material=m) for n, k, m in (
            (1, "on", "A talk at Marlowe House on Thursday."), (2, "news", "A new chip, the Vanguard, is due.")))
        self.assertEqual((talk.kind, talk.topic, chip.kind), ("on", "-", "news"))   # a kind given as its topic
        script = "clock: blocks\n\n@@ 20 | rest | Rest\nThere's a chip coming called Vanguard.\n"
        self.assertEqual(list(blockwriter.told_in(script, [talk, chip], [1, 2])), [2])

    def test_a_block_that_needs_no_words_holds_nothing_back(self):
        draft, _, _ = self.write([self.script()], [(0, self.CLEAN)])
        self.assertEqual(tools.empty_segments(draft)[1], 0)
        self.assertEqual(tools.empty_segments(draft.replace("Lift, and breathe.", ""))[1], 1)
        self.assertTrue(tools.is_skeleton(self.SKELETON))

    def test_a_story_mark_left_in_a_silent_block_never_reads_as_unwritten(self):
        with_mark = self.SKELETON.replace("@@ 5 | rest | Rest\n", "@@ 5 | rest | Rest\n[story] [/story]\n")
        self.assertNotEqual(with_mark, self.SKELETON)
        self.SKELETON = with_mark
        draft, _, _ = self.write([self.script()], [(0, self.CLEAN)])
        self.assertEqual(tools.empty_segments(draft)[1], 0)

    def test_a_passage_is_spoken_in_one_go(self):
        passage = ("The dust got everywhere, into the seals and the suits and the coffee. When they took their helmets off, "
                   "the whole cabin smelled like a fireworks show had just finished. Nobody had thought to warn them "
                   "about that part of the trip.")
        self.assertGreater(len(passage), tools.SPLIT_OVER)
        self.assertEqual(tools.split_long("clock: blocks\n@@ 60 | talk | Welcome\n" + passage)[1], 0)
        self.assertGreater(tools.split_long("@@ 60 | Welcome\n" + passage)[1], 0)


if __name__ == "__main__":
    unittest.main()
