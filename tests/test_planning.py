"""A computer's workouts are planned and written by the web app's own code (tools/planning.py, tools/hosting.py). What that
must never do: lay out a weight they don't own or a movement its page didn't offer, whatever it's told to keep;
or hand the coach a story that has no ending. (What the words may never say is test_safety's.)"""
import json
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import errors  # noqa: E402
import hosting  # noqa: E402
import planning  # noqa: E402

MENU = {"seconds": 600, "request": {"goal": "general"}, "weights": {"dumbbells": [20], "unit": "lb"}, "movements": [
    {"id": i, "name": i.replace("-", " "), "aliases": []} for i in ("glute-bridge", "air-squat", "dead-bug")]}


def plan(movement="glute-bridge", load="bodyweight"):
    return {"parts": [{"name": "Work", "rounds": 2, "items": [{"movement": movement, "seconds": 45, "load": load, "rest": 15}]}]}


class Checked(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.draft = os.path.join(folder.name, "one.draft.txt")
        for name, text in (("menu.json", json.dumps(MENU)), ("brief.md", "# Brief\n"),
                           ("hand.json", json.dumps({"asked": "", "changing": False, "out": ["air-squat"], "page": ""}))):
            with open(os.path.join(folder.name, "one." + name), "w", encoding="utf-8") as f:
                f.write(text)

    def test_a_movement_the_page_did_not_offer_is_refused_even_when_kept(self):
        for keep in (False, True):
            with self.assertRaises(errors.HarmonicFitnessError) as caught:
                planning.check(self.draft, plan("air-squat"), keep)
            self.assertIn("air-squat", str(caught.exception))
        self.assertFalse(os.path.exists(self.draft))

    def test_a_weight_they_do_not_own_is_refused_even_when_kept(self):
        for keep in (False, True):
            with self.assertRaises(errors.HarmonicFitnessError) as caught:
                planning.check(self.draft, plan(load="35 lb pair"), keep)
            self.assertIn("35", str(caught.exception))
        self.assertFalse(os.path.exists(self.draft))

    def test_a_movement_off_the_menu_is_refused_even_when_kept(self):
        with self.assertRaises(errors.HarmonicFitnessError):
            planning.check(self.draft, plan("burpee"), True)
        self.assertFalse(os.path.exists(self.draft))


class Material(unittest.TestCase):
    def read(self, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(list(rows), f)
            return hosting.read_material(path)

    def test_a_story_with_no_ending_is_left_out(self):
        kept = self.read({"kind": "fact", "title": "C", "material": "x"}, {"kind": "story", "title": "A", "material": "x"},
                         {"kind": "story", "title": "B", "material": "x", "ending": "They won."})
        self.assertEqual([(one.number, one.title) for one in kept], [(1, "B"), (2, "C")])

    def test_an_unknown_kind_is_refused(self):
        with self.assertRaises(errors.UsageError):
            self.read({"kind": "poem", "title": "A", "material": "x"})


class OneProcess(unittest.TestCase):
    def test_the_site_plans_and_hosts_with_these_functions(self):
        """The web's planner and writer keep no copy of their own of what's shared."""
        for name, shared in (("planner.py", planning), ("blockwriter.py", hosting)):
            with open(os.path.join(ROOT, "web", "webapp", "agent", name), encoding="utf-8") as f:
                text = f.read()
            for own in (n for n, v in vars(shared).items() if isinstance(v, types.FunctionType) and v.__module__ == shared.__name__
                        and n not in ("main", "page", "check", "put", "session", "bare", "guide", "beside")):
                self.assertNotIn(f"\ndef {own}(", text, f"{name} has its own {own}")


if __name__ == "__main__":
    unittest.main()
