"""build --join speaks a lone sentence with the paragraph beside it (tools/rejoin.py). What it may never do: change,
add or move a word, take out the quiet a marker makes, join across a story's edge or into a counted set, or touch a
web coach's draft (every clip re-rendered there is billed)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import draft  # noqa: E402
import rejoin  # noqa: E402
import tts_build  # noqa: E402

V = {"name": "x", "key": "x", "engine": "phonon", "model": "m"}
OPENING = ("@@ 30 | Welcome\nThis session was made by AI. Stop any move that pinches, and keep it easy on the left knee "
           "today.\n\n")


def lint(segments):
    with mock.patch("voices.pace", return_value=(14.5, True)):
        return tts_build.lint(segments, V, headroom=False)


def fits(_clip):
    return True


def words(text):
    return draft.STORY_TAG_RE.sub(" ", text).split()


def clips(text):
    return [t for seg in draft.parse(text) for para in draft.plan(seg) for t, _ in para if draft.spoken(t)]


class Joined(unittest.TestCase):
    def test_a_lone_sentence_is_spoken_with_its_neighbour_and_no_word_changes(self):
        text = (OPENING + "@@ 6 | Bridge\nPress through the heels and lift the hips.\n\nSqueeze at the top.\n\n"
                "@@ 20 | Close\nGood work today, all of it.\n")
        new, n, _ = rejoin.rejoin(text, lint, fits, V)
        self.assertEqual(n, 1)
        self.assertIn("Press through the heels and lift the hips. Squeeze at the top.", clips(new))
        self.assertEqual(words(new), words(text))

    def test_never_across_a_marker_a_story_or_into_a_counted_set(self):
        text = (OPENING + "@@ 30 | Bridge\n[count 3 go] [reps 8]\nPress through the heels and lift the hips.\n\n"
                "Squeeze at the top.\n\n[hold 3s]\n\nKeep the ribs down.\n\n"
                "[story] In nineteen sixty-nine the crew trained for weeks. [/story]\n\nBreathe out.\n\n[hold]\n\n"
                "@@ 20 | Close\nGood work today, all of it.\n")
        new, *_ = rejoin.rejoin(text, lint, fits, V)
        for lone in ("Squeeze at the top.", "Keep the ribs down.", "Breathe out."):
            self.assertIn(lone, clips(new))   # still its own clip: each sits beside a marker, a story or a set
        self.assertEqual(words(new), words(text))

    def test_a_web_coachs_draft_is_left_as_written(self):
        text = (OPENING + "@@ 6 | Bridge\nPress through the heels and lift the hips.\n\nSqueeze at the top.\n\n"
                "@@ 20 | Close\nGood work today, all of it.\n")
        self.assertEqual(rejoin.rejoin(text, lint, fits, dict(V, backend="cloud")), (text, 0, 0))


if __name__ == "__main__":
    unittest.main()
