"""build --names says a movement's short name in full (tools/shortnames.py). It may only make a name more exact: the
short name becomes the one declared movement it ends, never a movement the session doesn't do, and never where the
listener would hear something else (a story, a negation, two declared movements it could be)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import catalog  # noqa: E402
import shortnames  # noqa: E402

CAT = catalog.default()


def script(movements, body):
    return f"movements: {movements}\n@@ 60 | Set\n{body}\n"


class Names(unittest.TestCase):
    def test_the_article_before_a_name_fits_it(self):
        for movement, was, now in (("incline push-up", "It's a push-up with your hands raised.", "It's an incline push-up with"),
                                   ("kettlebell deadlift", "A deadlift, then.", "A kettlebell deadlift, then.")):
            for clock in ("", "clock: blocks\n"):
                text = script(movement, was).replace("\n@@ 60 |", f"\n{clock}@@ 60 |" + (" work |" if clock else ""))
                self.assertIn(now, shortnames.expand(CAT, text)[0])

    def test_a_short_name_becomes_the_one_declared_movement(self):
        new, n = shortnames.expand(CAT, script("incline push-up", "[count 3 go] Ten push-ups, slow and steady."))
        self.assertEqual(n, 1)
        self.assertIn("Ten incline push-ups", new)
        new, n = shortnames.expand(CAT, script("kettlebell deadlift", "Next up, our deadlifts."))
        self.assertIn("our kettlebell deadlifts", new)

    def test_the_full_name_already_said_is_left(self):
        text = script("incline push-up", "Ten incline push-ups, slow and steady.")
        self.assertEqual(shortnames.expand(CAT, text), (text, 0))

    def test_two_declared_movements_it_could_be_are_left_for_the_gate(self):
        text = script("kettlebell deadlift, romanian deadlift", "Next up, our deadlifts.")
        self.assertEqual(shortnames.expand(CAT, text), (text, 0))

    def test_of_two_the_one_the_segment_s_label_names(self):
        """Two declared movements a short name could be: the one the segment's label names, never the other."""
        text = ("movements: kettlebell deadlift, sumo deadlift\n@@ 60 | Kettlebell deadlift set 2, 45 seconds\n"
                "Our second set of deadlifts.\n@@ 60 | Sumo deadlift set 1\nWide stance for these deadlifts.\n")
        new, n = shortnames.expand(CAT, text)
        self.assertEqual(n, 2)
        self.assertIn("second set of kettlebell deadlifts", new)
        self.assertIn("these sumo kettlebell deadlifts", new)

    def test_the_start_of_a_longer_declared_name_is_left(self):
        """2026-12-26: one bare "glute bridge" turned every "glute bridge march" into "marching glute bridge march"."""
        new, _ = shortnames.expand(CAT, script("glute bridge march", "Glute bridge march, round two. One more glute bridge, then."))
        self.assertIn("Glute bridge march, round two.", new)
        self.assertIn("One more marching glute bridge, then.", new)

    def test_the_next_sentence_is_never_part_of_a_name(self):
        text = script("glute bridge march", "Lift into your glute bridge. March slowly.")
        self.assertIn("your marching glute bridge. March slowly.", shortnames.expand(CAT, text)[0])

    def test_a_name_missing_a_middle_word(self):
        new, n = shortnames.expand(CAT, script("single-arm band row", "Ten single-arm rows a side, slow."))
        self.assertEqual(n, 1)
        self.assertIn("Ten single-arm band rows a side", new)
        text = script("single-arm band row", "Next, single-arm presses.")   # another movement's last word: left
        self.assertEqual(shortnames.expand(CAT, text), (text, 0))

    def test_a_name_no_declared_movement_ends_is_left(self):
        text = script("incline push-up", "Later on you can progress to floor push-ups.")
        self.assertEqual(shortnames.expand(CAT, text), (text, 0))

    def test_never_in_a_story_a_label_or_after_a_negation(self):
        text = ("movements: incline push-up\n@@ 60 | Push-ups\n[story] The record is ten thousand push-ups in a day. "
                "[/story]\n\nNo push-ups on the floor today.\n")
        self.assertEqual(shortnames.expand(CAT, text), (text, 0))


if __name__ == "__main__":
    unittest.main()
