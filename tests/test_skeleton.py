"""`skeleton` lays out an agent's plan as a skeleton draft (tools/skeleton.py). What it must never do: lay out a
movement that isn't on today's menu, leave a one-sided movement on one side, or miss the request's length."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import catalog  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402
import skeleton  # noqa: E402
import tts_build  # noqa: E402

CAT = catalog.load()
MENU = {"seconds": 1800, "movements": [{"id": i, "name": CAT.movements[i].name, "aliases": []} for i in (
    "cat-cow", "bird-dog", "glute-bridge", "band-row", "wall-push-up", "dead-bug", "side-plank", "reverse-lunge",
    "air-squat", "childs-pose")]}
PLAN = {"parts": [
    {"name": "Warm-up", "rounds": 1, "items": [
        {"movement": "cat-cow", "seconds": 45, "rest": 0}, {"movement": "bird-dog", "reps": 8, "rest": 0}]},
    {"name": "Circuit", "rounds": 2, "rest_after": 60, "items": [
        {"movement": "glute-bridge", "seconds": 45, "load": "bodyweight", "rest": 15},
        {"movement": "band-row", "reps": 12, "load": "light band", "rest": 15},
        {"movement": "side-plank", "seconds": 25, "load": "bodyweight", "rest": 15},
        {"movement": "reverse-lunge", "reps": 8, "load": "bodyweight", "rest": 15},
        {"movement": "wall-push-up", "seconds": 45, "load": "bodyweight", "rest": 15}]},
    {"name": "Second circuit", "rounds": 2, "rest_after": 60, "transition": 30, "items": [
        {"movement": "air-squat", "seconds": 45, "load": "bodyweight", "rest": 15},
        {"movement": "dead-bug", "seconds": 45, "load": "bodyweight", "rest": 15},
        {"movement": "bird-dog", "reps": 8, "load": "bodyweight", "rest": 15}]},
    {"name": "Cool-down", "rounds": 1, "items": [{"movement": "childs-pose", "seconds": 60, "rest": 0}]}]}


def lay(plan=PLAN, seconds=1600, in_work=0):
    return skeleton.lay_out(plan, MENU, CAT, seconds, in_work)


class LaidOut(unittest.TestCase):
    def test_off_menu_is_refused(self):
        plan = {"parts": [{"name": "Work", "rounds": 1, "items": [{"movement": "burpee", "reps": 10, "rest": 0}]}]}
        with self.assertRaises(errors.HarmonicFitnessError) as caught:
            lay(plan)
        self.assertIn("burpee", str(caught.exception))

    def test_a_one_sided_movement_switches(self):
        segs = draft.parse(lay())
        for seg in segs:
            if seg["label"].lower().startswith(("side plank", "reverse lunge")):
                body = "\n".join(line for _, line in seg["lines"])
                self.assertIn("[cue switch]", body, seg["label"])

    def test_a_movement_the_menu_allows_on_one_side_never_switches(self):
        menu = dict(MENU, movements=MENU["movements"] + [
            {"id": "lateral-lunge", "name": "lateral lunge", "aliases": [], "side": "right"}])
        plan = {"parts": [{"name": "Work", "rounds": 2, "items": [
            {"movement": "lateral-lunge", "reps": 6, "rest": 20}, {"movement": "glute-bridge", "seconds": 45, "rest": 20}]}]}
        text = skeleton.lay_out(plan, menu, CAT, 360)
        for seg in draft.parse(text):
            if seg["label"].lower().startswith("lateral lunge"):
                body = "\n".join(line for _, line in seg["lines"])
                self.assertNotIn("switch", body)
                self.assertIn("right side only", seg["label"])

    def test_a_timed_movement_given_reps_is_laid_out_timed(self):
        menu = dict(MENU, movements=MENU["movements"] + [{"id": "inchworm", "name": "inchworm", "aliases": []}])
        plan = {"parts": [{"name": "Warm-up", "rounds": 1, "items": [{"movement": "inchworm", "reps": 5, "rest": 0}]},
                          {"name": "Work", "rounds": 2, "items": [{"movement": "glute-bridge", "seconds": 45, "rest": 20}]}]}
        text = skeleton.lay_out(plan, menu, CAT, 300)
        inchworm = next(s for s in draft.parse(text) if "Inchworm" in s["label"])
        self.assertNotIn("[reps", "\n".join(line for _, line in inchworm["lines"]))

    def test_a_short_rest_is_the_set_s_changeover_not_a_segment(self):
        plan = {"parts": [{"name": "Work", "rounds": 2, "rest_after": 60, "items": [
            {"movement": "glute-bridge", "seconds": 45, "rest": 10}, {"movement": "air-squat", "seconds": 45, "rest": 10}]}]}
        segs = draft.parse(lay(plan, 450))
        rests = [s["seconds"] for s in segs if s["label"] == "Rest"]
        self.assertTrue(rests)
        self.assertTrue(all(r >= skeleton.REST_SEGMENT for r in rests), rests)

    def test_about_half_the_steady_sets_carry_a_story(self):
        plan = {"parts": [{"name": "Work", "rounds": 2, "rest_after": 60, "items": [
            {"movement": "glute-bridge", "seconds": 45, "rest": 20}, {"movement": "air-squat", "seconds": 45, "rest": 20},
            {"movement": "wall-push-up", "seconds": 45, "rest": 20}, {"movement": "dead-bug", "seconds": 45, "rest": 20},
            {"movement": "cat-cow", "seconds": 45, "rest": 20}, {"movement": "childs-pose", "seconds": 45, "rest": 20}]}]}
        places = lay(plan, 1200, in_work=3).count("[story] [/story]")
        self.assertEqual(places, 6)   # twelve steady sets: half carry a piece, at least the plan's In the work
        for seg in draft.parse(lay(plan, 1200, in_work=3)):   # the later sets carry them: the first is the lesson
            if "[story]" in "\n".join(line for _, line in seg["lines"]):
                self.assertIn("set 2", seg["label"])
        self.assertEqual(lay(plan, 1200, in_work=8).count("[story] [/story]"), 8)

    def test_a_stretch_session_s_holds_carry_its_stories(self):
        # a part named for mobility or stretching is the session's work, not a warm-up: a lean 15-minute stretch
        # laid out none of its holds for a story, and lost every judgment (2026-12-16)
        for name in ("Mobility flow", "Stretch"):
            plan = {"parts": [{"name": name, "rounds": 1, "items": [
                {"movement": "cat-cow", "seconds": 45, "rest": 20}, {"movement": "childs-pose", "seconds": 45, "rest": 20},
                {"movement": "side-plank", "seconds": 30, "rest": 20}]}]}
            with self.subTest(name=name):
                self.assertGreater(lay(plan, 420).count("[story] [/story]"), 0)

    def test_no_movement_in_more_than_three_working_sets(self):
        plan = {"parts": [{"name": "Warm-up", "rounds": 1, "items": [{"movement": "air-squat", "seconds": 30}]},
                          {"name": "Work", "rounds": 4, "items": [{"movement": "air-squat", "seconds": 45, "rest": 30}]}]}
        with self.assertRaises(errors.HarmonicFitnessError) as caught:
            lay(plan, 540)
        self.assertIn("air squat", str(caught.exception).lower())
        plan["parts"][1]["rounds"] = 3   # a warm-up's rehearsal of it isn't a working set
        lay(plan, 450)

    def test_the_listener_s_max_sets_is_the_cap(self):
        # the listener asked for each movement at most twice: a third set is refused, as a fourth always is
        plan = {"parts": [{"name": "Work", "rounds": 3, "items": [{"movement": "air-squat", "seconds": 45, "rest": 30}]}]}
        menu = dict(MENU, request={"max_sets": 2})
        with self.assertRaises(errors.HarmonicFitnessError) as caught:
            skeleton.lay_out(plan, menu, CAT, 360)
        self.assertIn("2 working sets", str(caught.exception))
        plan["parts"][0]["rounds"] = 2
        skeleton.lay_out(plan, menu, CAT, 300)

    def test_a_rest_the_plan_set_is_never_shortened(self):
        # sprints at a rest of four times the work, a plan a little long: the rest stays as planned
        menu = dict(MENU, movements=MENU["movements"] + [{"id": "high-knees", "name": "high knees", "aliases": []},
                                                         {"id": "jumping-jacks", "name": "jumping jacks", "aliases": []}])
        plan = {"parts": [{"name": "Sprints", "rounds": 2, "items": [
            {"movement": m, "seconds": 20, "rest": 80} for m in ("high-knees", "jumping-jacks", "air-squat")]}]}
        text = skeleton.lay_out(plan, menu, CAT, 740)   # the plan comes to 810
        rests = [s["seconds"] for s in draft.parse(text) if s["label"] == "Rest"]
        self.assertTrue(rests and all(r >= 80 for r in rests), rests)

    def test_a_short_rest_is_named_in_its_set(self):
        plan = {"parts": [{"name": "Work", "rounds": 2, "rest_after": 60, "items": [
            {"movement": "glute-bridge", "seconds": 45, "rest": 10}, {"movement": "air-squat", "seconds": 45, "rest": 10}]}]}
        labels = [s["label"] for s in draft.parse(lay(plan, 450)) if s["label"].startswith("Glute bridge")]
        self.assertTrue(all("10 seconds' rest" in label for label in labels), labels)

    def test_the_total_is_the_request(self):
        for seconds in (1500, 1600, 1650):
            with self.subTest(seconds=seconds):
                self.assertEqual(sum(s["seconds"] for s in draft.parse(lay(seconds=seconds))), seconds)

    def test_a_plan_far_from_the_request_is_refused(self):
        with self.assertRaises(errors.HarmonicFitnessError) as caught:
            lay(seconds=3600)
        self.assertIn("seconds", str(caught.exception))

    def test_a_few_seconds_over_is_laid_out_and_more_is_refused(self):
        segs = [("work", 1800, "Set", "", 1800)]   # nothing to settle
        for want, ok in ((1800, True), (1785, True), (1780, False)):
            with self.subTest(want=want):
                if ok:
                    self.assertEqual(skeleton._settle(segs, want)[0][1], 1800)
                else:
                    self.assertRaises(skeleton.Refused, skeleton._settle, segs, want)
        self.assertRaises(skeleton.TooLong, skeleton._settle, [("work", 615, "Set", "", 615)], 600)   # 1% of ten minutes
        self.assertFalse(draft.over_ok(1795, 1800))   # never short

    def test_in_the_work_is_a_floor(self):
        plan = {"parts": [{"name": "Work", "rounds": 2, "items": [
            {"movement": "glute-bridge", "seconds": 30, "rest": 20}, {"movement": "air-squat", "seconds": 30, "rest": 20},
            {"movement": "dead-bug", "seconds": 30, "rest": 20}]}]}
        places = lambda text: text.count("[story] [/story]")
        self.assertEqual(places(lay(plan, 540)), 0)
        self.assertEqual(places(lay(plan, 540, in_work=2)), 2)

    def test_it_lints_as_a_clean_skeleton(self):
        text = lay()
        with mock.patch("voices.pace", return_value=(14.5, True)):
            report = tts_build.lint(draft.parse(text), {"name": "x", "key": "x", "engine": "chatterbox", "model": "m"},
                                    headroom=False)
        self.assertEqual([i for r in report.rows for i in r.clip_issues + r.line_issues], [])
        self.assertTrue(text.startswith("movements: "))


if __name__ == "__main__":
    unittest.main()
