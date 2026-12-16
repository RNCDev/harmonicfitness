"""The writers' room (the site's way since 0.51.0; trainer, researcher, host and review since 0.55.0): what code does
around the models, without them."""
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


if __name__ == "__main__":
    unittest.main()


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

    def test_a_told_list_that_cant_be_read_is_logged(self):
        """With no told list from content plan --json, the stories are checked against the plan's list alone, and
        the worker's log says so (never silently)."""
        from unittest import mock
        logged = []
        deps = tools.Deps(engine_root=ROOT, home=ROOT, keys={}, today="2026-11-30", now="2026-11-30 Monday 08:00",
                          log=logged.append)
        with mock.patch.object(tools, "run", return_value=tools.ToolResult(code=1, error="no plan")):
            self.assertEqual(writers.checked_told(deps, 30), [])
        self.assertTrue(any("told check" in line for line in logged), logged)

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


class Banked(unittest.TestCase):
    """The site's stock: lasting pieces a session had no place for are kept for the next, never news, and a stock
    piece told is logged by its slug, which is what takes it out of the stock."""

    FACTS = {"formats": [{"id": "quick_hit", "research": "news"}, {"id": "explainer", "research": "evergreen"},
                         {"id": "profile", "research": "either"}, {"id": "callback", "research": "none"},
                         {"id": "quiz", "research": "evergreen", "across": True},
                         {"id": "inside_the_move", "research": "evergreen"}],
             "reserve": [{"slug": "moon-dust", "title": "Moon dust", "topic": "space", "format": "explainer"}]}

    def setUp(self):
        import shutil
        import tempfile
        self.home = tempfile.mkdtemp(prefix="hf-banked-")
        self.addCleanup(shutil.rmtree, self.home, True)
        self.deps = tools.Deps(engine_root=ROOT, home=self.home, keys={}, today="2026-12-16",
                               now="2026-12-16 Wednesday 08:00")

    def story(self, n, title, fmt="explainer", until="evergreen", stock="", text=None):
        return writers.Kept(number=n, topic="space", format=fmt, title=title, source="https://example.org",
                            text=text or f"Why it's theirs: they follow space.\n{title}: the facts.", lands="rest",
                            stock=stock, good_until=until)

    def kept(self):
        folder = os.path.join(self.home, "workouts", "research", "reserve")
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def test_only_a_lasting_piece_nobody_heard_is_kept(self):
        told = [self.story(1, "Saturn's hexagon storm"),                          # told today
                self.story(2, "Kraken beat the Canucks", fmt="quick_hit"),        # a news format, whatever it claims
                self.story(3, "A launch this Friday", until=""),                  # the researcher called it news
                self.story(4, "The comet next week", until="2026-12-18"),         # stale before it would be told
                self.story(5, "Moon dust smells of gunpowder", stock="moon-dust"),  # the stock's own, unplaced
                self.story(6, "Moon dust", text="Moon dust, again."),             # the stock holds it already
                self.story(7, "How Voyager still phones home", fmt="profile", until="2027-06-01"),
                self.story(8, "Why Venus spins backwards"),
                self.story(9, "Saturn's hexagon storm, the answer"),              # retells one told today
                self.story(10, "What a plank asks of the trunk", fmt="inside_the_move"),   # about today's movements
                self.story(11, "Which planet has rings", fmt="quiz"),             # one part of an item in parts,
                self.story(12, "The ringed planet is named", fmt="quiz")]         # and its other part
        self.assertEqual(writers.bank(self.deps, told, {2: told[0]}, self.FACTS), 2)
        self.assertEqual(self.kept(), ["how-voyager-still-phones-home.md", "why-venus-spins-backwards.md"])
        with open(os.path.join(self.home, "workouts", "research", "reserve", "how-voyager-still-phones-home.md"),
                  encoding="utf-8") as f:
            text = f.read()
        self.assertIn("- Format: profile\n", text)
        self.assertIn("- Good until: 2027-06-01\n", text)
        # kept once: a second session that writes the same piece adds nothing
        self.assertEqual(writers.bank(self.deps, told, {2: told[0]}, self.FACTS), 0)

    def test_nothing_is_kept_past_the_stocks_room_or_without_the_plan(self):
        from unittest import mock
        told = [self.story(n, f"Lasting piece number {word}") for n, word in enumerate(("one", "two", "three"), 1)]
        self.assertEqual(writers.bank(self.deps, told, {}, None), 0)   # the plan couldn't be read: formats unknown
        with mock.patch.object(writers, "STOCK_MOST", 2):              # one unused piece held, room for one more
            self.assertEqual(writers.bank(self.deps, told, {}, self.FACTS), 1)
        self.assertEqual(len(self.kept()), 1)

    def test_a_stock_piece_told_since_is_taken_out(self):
        folder = os.path.join(self.home, "workouts", "research", "reserve")
        os.makedirs(folder)
        for slug, title in (("plante-mask", "Jacques Plante's goalie mask"), ("venus", "Why Venus spins backwards")):
            with open(os.path.join(folder, f"{slug}.md"), "w", encoding="utf-8") as f:
                f.write(f"# {title}\n- Topic: space\n- Format: explainer\n- Good until: evergreen\n\n{title}: the facts.\n")
        plan = ("## Stock\n- hockey / explainer: Jacques Plante's goalie mask (me/workouts/research/reserve/plante-mask.md, "
                "slug plante-mask)\n- space / explainer: Why Venus spins backwards (me/workouts/research/reserve/venus.md, "
                "slug venus)\n- space / explainer: elsewhere (me/../../etc/passwd.md, slug x)")
        told = writers.ToldIndex(["Jacques Plante introduces the goalie face mask"])
        left, gone = writers.retire_retold(self.deps, plan, told)
        self.assertEqual((gone, self.kept()), (1, ["venus.md"]))   # heard since it was kept: never offered again
        self.assertNotIn("plante-mask", left)
        self.assertIn("slug venus", left)
        self.assertTrue(os.path.exists("/etc/passwd"))             # a path that leaves the folder is never touched

    def test_the_room_tells_a_kept_piece_itself_from_its_sheet(self):
        told = [self.story(1, "Why Venus spins backwards")]
        self.assertEqual(writers.bank(self.deps, told, {}, self.FACTS), 1)
        plan = ("## Stock\n- space / explainer: Why Venus spins backwards "
                "(me/workouts/research/reserve/why-venus-spins-backwards.md, slug why-venus-spins-backwards)\n"
                "- space / explainer: elsewhere (me/../../etc/passwd.md, slug x)")
        got = writers.stock_stories(self.deps, plan, 5)
        self.assertEqual([(s.title, s.stock, s.format) for s in got],
                         [("Why Venus spins backwards", "why-venus-spins-backwards", "explainer")])
        self.assertIn("the facts", got[0].text)          # its notes, as the researcher wrote them
        self.assertEqual(writers.stock_stories(self.deps, plan, 0), [])   # never more than the session's share
        # the plan's stock is no told title: on the never-again list a kept piece could never be told
        self.assertEqual(writers.told_titles("## Told\n- 2026-12-01 space / number: Moon dust\n\n" + plan), ["Moon dust"])
        new = [self.story(1, "Saturn's hexagon storm")]
        self.assertEqual([(s.number, s.title) for s in writers.with_stock(got, new)],
                         [(1, "Why Venus spins backwards"), (2, "Saturn's hexagon storm")])   # the stock is placed first

    def test_with_no_stock_kept_the_researcher_is_asked_as_before(self):
        self.assertFalse(writers.KEEP_STOCK)   # off until the bench's gate passes it
        self.assertIs(writers.researcher(), writers.RESEARCHER)
        self.assertNotIn("stock", writers.Told.model_fields)
        self.assertNotIn("good_until", writers.Told.model_fields)
        # and a story with no stock behind it is logged with an empty slug, as before
        plain = writers.Told(number=1, topic="space", format="explainer", title="Saturn", source="s", text="t")
        self.assertEqual(writers.stock_slug(plain, None), "")

    def test_a_stock_piece_told_is_logged_by_its_slug(self):
        self.assertEqual(writers.stock_slug(self.story(1, "Moon dust, retitled", stock="moon-dust"), self.FACTS),
                         "moon-dust")
        self.assertEqual(writers.stock_slug(self.story(1, "Moon Dust"), self.FACTS), "moon-dust")   # unmarked: its title
        self.assertEqual(writers.stock_slug(self.story(1, "Moonlight"), self.FACTS), "")
        self.assertEqual(writers.stock_slug(self.story(1, "Saturn", stock="no-such-piece"), self.FACTS), "")
        self.assertEqual(writers.stock_slug(self.story(1, "Saturn", stock="moon-dust"), None), "")
