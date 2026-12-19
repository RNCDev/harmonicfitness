"""build --fill holds a segment short of words to its seconds with code's own quiet (tools/fill.py). What it may never
do: make a silence a listener hears as a dropped earbud, put quiet inside a story or the opening's rules, or change a
word."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import draft  # noqa: E402
import fill  # noqa: E402
import tts_build  # noqa: E402

V = {"name": "x", "key": "x", "engine": "chatterbox", "model": "m"}
OPENING = ("@@ 30 | Welcome\nThis session was made by AI. Stop any move that pinches, and keep it easy on the left knee "
           "today.\n\n")
STORY = "[story] In nineteen sixty-nine the crew trained for weeks.\n\nThey practised every step by hand. [/story]"


def lint(segments):
    with mock.patch("voices.pace", return_value=(14.5, True)):
        return tts_build.lint(segments, V, headroom=False)


def words(text):
    return [w for w in draft.MARK_RE.sub(" ", text).split()]


class Filled(unittest.TestCase):
    def test_a_short_rest_is_held_to_its_seconds(self):
        text = (OPENING + "@@ 25 | Rest\nShake out the arms and breathe.\n\nRoll the shoulders back, slow and easy.\n\n"
                "Next is the glute bridge, so find the floor.\n\n@@ 20 | Close\nGood work today, all of it.\n")
        new, tally = fill.fill(text, lint)
        rows = lint(draft.parse(new)).rows
        self.assertEqual(draft.hold_mode(draft.parse(new)[1]), "fill")
        self.assertEqual(tally["filled"], 1)
        self.assertIn(3, tally["short"])   # one short line: quiet as long as it may be, and the words still wanted
        self.assertEqual(words(new), words(text))   # quiet only: not a word added, moved or taken out
        self.assertFalse(any(r.quiets for r in rows))

    def test_a_long_script_says_the_words_to_cut(self):
        long = " ".join(["Keep the hips level, breathe out as you press, and keep the ribs down."] * 12)
        text = OPENING + f"@@ 20 | Bridge\n[count 3 go]\n{long}\n\n[cue rest]\n\n@@ 20 | Close\n{long}\n"
        _, tally = fill.fill(text, lint)
        self.assertGreater(tally["long_words"], 0)
        self.assertIn("cut about", fill.said(tally))

    def test_a_script_on_plan_is_never_held_past_it(self):
        # each story rest a little long, each set after it held: the lateness a set used to pay back went to the total
        said = "Keep the hips level and breathe out slowly as you press up through the heels."
        told = "In nineteen sixty-nine the crew trained for weeks before the launch, practising every step by hand."
        text = OPENING.replace("@@ 30", "@@ 8")
        for k in range(8):
            text += f"@@ 25 | Rest\n[story] {told} {told} {told}\n\n{told} {told} {told} [/story]\n\nNext up, squats.\n\n"
            text += (f"@@ 50 | Squat set {k + 1}, 30 seconds\nFeet hip width. [count 3 go]\n{said} {said}\n\n"
                     f"Stay with it, breathe. {said}\n\nGood, nearly there. {said} {said}\n\n[count 3 rest]\n\n")
        text += f"@@ 20 | Close\n{said} {said}\n"
        before = lint(draft.parse(text))
        new, _ = fill.fill(text, lint)
        after = lint(draft.parse(new))
        self.assertFalse(before.total_off)
        self.assertFalse(after.total_off)
        self.assertLessEqual(after.drift, max(before.drift, fill.LONG))

    def test_a_late_close_is_never_held_past_the_plan(self):
        # sets a little long, then a close with too few places for its spare time: its fixed holds kept it its full
        # length, and the lateness it was paying back went to the total
        said = "Keep the hips level and breathe out slowly as you press up through the heels."
        text = OPENING.replace("@@ 30", "@@ 8")
        for k in range(6):
            text += (f"@@ 30 | Bridge set {k + 1}, 20 seconds\nFeet flat. [count 3 go]\n{' '.join([said] * 7)}\n\n"
                     "[count 3 rest]\n\n")
        text += "@@ 90 | Close\n" + "\n\n".join(["Good work today, really good."] * 5) + "\n"
        before = lint(draft.parse(text))
        new, _ = fill.fill(text, lint)
        after = lint(draft.parse(new))
        self.assertFalse(after.total_off)
        self.assertLessEqual(after.drift, max(before.drift, fill.LONG))

    def test_no_quiet_past_the_limit(self):
        text = OPENING + "@@ 90 | Rest\nShake out the arms and breathe.\n\nNext is the glute bridge.\n"
        new, _ = fill.fill(text, lint)
        self.assertFalse(any(r.quiets for r in lint(draft.parse(new)).rows))
        for bed in (False, True):
            with self.subTest(bed=bed):
                new, _ = fill.fill(text, lint, bed=bed)
                for m in draft.HOLD_RE.finditer(new):
                    self.assertLess(float(m.group(1) or 0), draft.max_silence(bed))

    def test_never_inside_a_story_or_the_opening(self):
        text = (OPENING.replace("today.\n\n", "today.\n\nBreathe in and settle.\n\n")
                + f"@@ 60 | Rest\n{STORY}\n\nShake it out.\n\n@@ 20 | Close\nGood work.\n")
        new, _ = fill.fill(text, lint)
        segs = draft.parse(new)
        self.assertEqual("\n".join(line for _, line in segs[0]["lines"]).strip(),
                         "\n".join(line for _, line in draft.parse(text)[0]["lines"]).strip())
        inside = new[new.index("[story]"):new.index("[/story]")]
        self.assertNotIn("[fill]", inside)
        self.assertNotIn("[hold", inside)

    def test_never_between_a_sets_setup_and_its_go(self):
        # quiet in the setup sounds like the go: the listener can't tell whether to start or wait
        text = (OPENING + "@@ 75 | Bench press set 1, 40 seconds\nLie back and plant your feet.\n\n"
                "On the go, you'll press up and lower slowly.\n\n[count 3 go]\n\nPress up with intent.\n\n"
                "Halfway. Feet planted.\n\n[count 3 rest]\n\n@@ 20 | Close\nGood work today, all of it.\n")
        new, _ = fill.fill(text, lint)
        setup = new[new.index("Bench press"):new.index("[count 3 go]")]
        self.assertNotIn("[hold", setup)
        self.assertIn("[hold", new[new.index("[count 3 go]"):new.index("[count 3 rest]")])

    def test_too_few_places_says_the_words_wanted(self):
        text = OPENING + "@@ 90 | Rest\nShake out the arms and breathe.\n"
        _, tally = fill.fill(text, lint)
        self.assertIn(2, tally["short"])
        self.assertGreater(tally["short"][2], 0)
        self.assertIn("#2 Rest: about", fill.said(tally))

    def test_uneven_sides_are_evened_with_quiet_only(self):
        """A set whose second side is cut short gets fixed holds on that side: the sides run about the same, not a
        word changes, and no quiet passes the silence limit."""
        said = "Sink straight down, keep the front knee over the laces, and breathe out as you rise."
        text = OPENING + (f"@@ 70 | Split squat, 30 seconds a side\nRight foot forward, left foot back. [count 3 go]\n"
                          f"{said}\n\n{said} Stay tall through the chest.\n\n{said}\n\nSwitch sides, and go.\n\n"
                          "Same again on this side.\n\n[count 3 rest]\n\n@@ 20 | Close\nGood work today, all of it.\n")
        uneven = [x for x in lint(draft.parse(text)).rows[1].soft if "the sides run" in x]
        self.assertTrue(uneven)
        new, tally = fill.fill(text, lint)
        row = lint(draft.parse(new)).rows[1]
        self.assertFalse([x for x in row.soft if "the sides run" in x])
        self.assertEqual(tally["sides"], 1)
        self.assertEqual(words(new), words(text))
        self.assertFalse(row.quiets)

    def test_a_skeleton_or_a_full_script_comes_back_as_it_is(self):
        skeleton = OPENING.split("\n")[0] + "\n@@ 50 | Plank\n[count 3 go] [hold] [count 5 rest]\n"
        self.assertEqual(fill.fill(skeleton, lint)[0], skeleton)
        full = OPENING + "@@ 6 | Rest\nShake out the arms and breathe, then roll the shoulders.\n"
        self.assertEqual(fill.fill(full, lint)[0], full)


class Build(unittest.TestCase):
    def test_without_the_flag_a_build_is_as_it_was(self):
        import build
        ap = build.parser() if hasattr(build, "parser") else None
        self.assertIsNotNone(ap)
        self.assertFalse(ap.parse_args(["d.draft.txt", "n", "--coach", "c"]).fill)
        self.assertTrue(ap.parse_args(["d.draft.txt", "n", "--coach", "c", "--fill"]).fill)


if __name__ == "__main__":
    unittest.main()
