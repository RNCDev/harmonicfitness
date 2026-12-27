"""The writers' room (the site's way since 0.51.0; researcher, host and review, with code's coaching sheets since 0.105.3): what code does
around the models, without them."""
import json
import os
import sys
import unittest

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import agent  # noqa: E402
from webapp.agent import tools, writers  # noqa: E402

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
    TOLD = [{"title": "Jacques Plante introduces the goalie face mask", "keys": []}]

    def story(self, n, title, text):
        return writers.Told(number=n, topic="USA Hockey", format="profile", title=title, source="-", text=text)

    def test_a_retelling_from_another_angle_is_caught(self):
        again = self.story(1, "The night a goalie refused to go back out", (
            "Why it's theirs: a lifelong hockey fan who follows the Devils and USA Hockey, and loves the old stories "
            "about how the game changed, the ones told between periods by the broadcasters, about the nights that "
            "changed what players wear and how they play.\nNovember 1959, the Rangers game: Andy Bathgate's "
            "backhand cut him.\n"
            "Jacques Plante came back only wearing his own fiberglass face mask; goalie masks were banned."))
        self.assertEqual(writers.retold(again, self.TOLD), self.TOLD[0]["title"])
        new = self.story(2, "BepiColombo reaches Mercury", "The probe entered orbit after nine flybys.")
        self.assertIsNone(writers.retold(new, self.TOLD))

    def test_the_listeners_interests_named_are_no_match(self):
        """A story's why-it's-theirs line names the listener's interests, which every story on that topic shares: a
        told title made of those words isn't matched by them, only by the story's own facts."""
        told = [{"title": "The Devils' hockey stories", "keys": []}]
        new = self.story(3, "A rookie's first shutout", (
            "Why it's theirs: a lifelong hockey fan who follows the Devils and USA Hockey, and loves the old stories.\n"
            "Martin Brodeur, nineteen ninety-two, a first win in net against Boston."))
        self.assertIsNone(writers.retold(new, told))
        self.assertNotIn("devil", writers.story_keys(new.title, new.text))   # nor logged as its key words
        again = self.story(4, "Back on the ice", new.text + "\nThe Devils' old hockey stories, told again.")
        self.assertEqual(writers.retold(again, told), told[0]["title"])   # in its facts, it's a match
        one = self.story(5, "The mask", "Why it's theirs: a hockey fan. Jacques Plante put on his goalie face mask.")
        self.assertEqual(writers.retold(one, self.TOLD), self.TOLD[0]["title"])   # notes in one line: read whole

    def test_news_of_a_new_event_is_no_retelling(self):
        """News about the same team, venue or squad is a new story when the event is new: matched by its words only
        against news told in the last few days (2026-12-17: every story dropped as retold on the real folder was a new
        game, show or roster). The same article is a repeat whenever it was told; a lasting piece is matched as
        before, and "Beat 1" is no match for "Beat 2"."""
        told = [{"title": "Sixers three straight wins, host the Bucks", "keys": [], "date": "2026-12-05",
                 "format": "quick_hit", "news": True,
                 "source": "https://www.inquirer.com/sixers/sixers-bucks-preview-20261205.html"},
                {"title": "The First Mask on the Ice (Beat 1)", "keys": [], "date": "2026-11-20", "format": "serial",
                 "news": False}]
        index = writers.ToldIndex(told, "2026-12-17")
        game = writers.Told(number=1, topic="Sixers", format="roundup", title="Sixers host the Mavericks tonight",
                            source="https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/phi/schedule",
                            text="Three straight wins before; tonight they host Dallas at home.")
        self.assertIsNone(writers.retold(game, index))
        self.assertEqual(writers.retold(game, writers.ToldIndex(told, "2026-12-06")), told[0]["title"])   # days on
        same = game.model_copy(update={"title": "A preview", "text": "Dallas.", "source": told[0]["source"] + "/"})
        self.assertEqual(writers.retold(same, index), told[0]["title"])   # the same article, months on
        beat = writers.Told(number=2, topic="Deep tech", format="serial", title="Carson's new faces (Beat 2)",
                            source="-", text="The first camp of the year on the ice in Carson.")
        self.assertIsNone(writers.retold(beat, index))
        self.assertEqual(writers.article("https://philadelphia.heliumcomedy.com/calendar?month=12"), "")
        self.assertEqual(writers.article("https://killingtonight.com/philadelphia"), "")
        # a feed's tracking parameters name no page: told with them or without, it's the one article
        self.assertEqual(writers.article("https://www.phillyvoice.com/mummers-route-2027/?utm_source=pv-rss&utm_medium=rss"),
                         writers.article("https://phillyvoice.com/mummers-route-2027/"))
        self.assertEqual(writers.still_told(index), ["The First Mask on the Ice (Beat 1)"])   # old news is no repeat

    def test_a_game_played_since_the_last_one_was_told_is_new(self):
        """News of an event later than the day an item was told is a new story (2026-12-26), unless its facts are
        nearly the same (the day given can be the article's); without such a day the words decide as before, and the
        same article or title is still a repeat."""
        link = "https://www.phillyvoice.com/sixers-rockets-recap-122326/"
        keys = ["sixer", "embiid", "maxey", "points", "rebound", "lead"]
        told = [{"title": "Sixers Slump Against Houston", "keys": keys, "date": "2026-12-24", "format": "quick_hit",
                 "news": True, "source": link}]
        index = writers.ToldIndex(told, "2026-12-26")
        game = writers.Told(number=6, topic="Sixers", format="quick_hit", title="Sixers Roll on Christmas Day",
                            source="-", text="Embiid and Maxey led in points and rebounds.", happened="2026-12-25")
        self.assertIsNone(writers.retold(game, index))
        for change in ({"happened": ""}, {"happened": "Christmas"}, {"happened": "2026-12-23"},
                       {"happened": "2026-12-24"}, {"happened": "2027-01-10"}, {"source": link},
                       {"title": told[0]["title"]}, {"text": "Embiid, Maxey: points, rebounds, lead. Sixers."}):
            self.assertEqual(writers.retold(game.model_copy(update=change), index), told[0]["title"], change)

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
        answers = iter([Answer(first), Answer(second)])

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


if __name__ == "__main__":
    unittest.main()
