"""The block draft (tools/draft.py, tools/blocks.py): each segment says what kind of block it is and which movement it
belongs to, and each paragraph what it is for. The safety checks and the render both read these, so a block that
can't be read is refused, and an old draft is read as before."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import blocks  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402

HEAD = "movements: cat-cow, single-arm-row\nclock: blocks\n\n"
SAMPLE = HEAD + """@@ 60 | talk | Welcome
[safety] Sharp pain means stop that movement. [/safety]

@@ 30 | rest cat-cow 1 | Rest
[setup] Down onto hands and knees, hands under your shoulders. [/setup]

@@ 40 | work cat-cow 1 | Cat-cow, 40 seconds
Breathe in, and let the belly drop.
[extra] Slow is good here. [/extra]
"""


def one(spec, body="Breathe in, and let the belly drop.\n"):
    return draft.parse(f"{HEAD}@@ 40 | {spec} | A block\n{body}")[0]


class Blocks(unittest.TestCase):
    def test_a_block_header_is_read(self):
        segs = draft.parse(SAMPLE)
        self.assertTrue(blocks.is_blocks(SAMPLE))
        self.assertEqual([s["kind"] for s in segs], ["talk", "rest", "work"])
        last = segs[-1]
        self.assertEqual((last["movement"], last["set"], last["label"]), ("cat-cow", 1, "Cat-cow, 40 seconds"))
        self.assertEqual((segs[0]["movement"], segs[0]["set"], segs[0]["side"], segs[0]["reps"]), ("", 0, "", None))
        self.assertEqual(draft.declared(SAMPLE), ["cat-cow", "single-arm-row"])
        sided = one("work single-arm-row 2 left reps=10")
        self.assertEqual((sided["movement"], sided["set"], sided["side"], sided["reps"]),
                         ("single-arm-row", 2, "left", 10))

    def test_roles(self):
        lines = blocks.lines(draft.parse(SAMPLE)[-1])
        self.assertEqual([x.role for x in lines], ["cue", "extra"])
        self.assertFalse([x.text for x in lines if "[" in x.text])
        seg = one("work cat-cow 1", "[story] [/story]\n[after]\nThat was steady.\n\nShake it out.\n[/after]\n")
        self.assertEqual([x.role for x in blocks.lines(seg)], ["after", "after"])   # an unwritten story is no line

    def test_other_roles_are_coaching_and_only_a_story_is_a_story(self):
        """The safety checks read past a story's words, so no other role may be taken for one."""
        seg = one("rest cat-cow 1", "[setup] Hands under your shoulders. [/setup]\n[story] A lighthouse. [/story]\n")
        coaching, stories, problems = draft.story_split(seg)
        self.assertEqual(problems, [])
        self.assertIn("Hands under your shoulders.", coaching)
        self.assertNotIn("[", coaching)
        self.assertEqual([s.strip() for s in stories], ["A lighthouse."])
        said = " ".join(draft.paragraphs(seg["lines"]))
        self.assertNotIn("[", said)

    def test_an_old_draft_parses_as_before(self):
        with open(os.path.join(ROOT, "knowledge", "smoke-test.draft.txt"), encoding="utf-8") as f:
            text = f.read()
        self.assertFalse(blocks.is_blocks(text))
        self.assertFalse([s for s in draft.parse(text) if "kind" in s])
        self.assertEqual(draft.parse("@@ 20 | work | Rows\nPull.\n")[0]["label"], "work | Rows")

    def test_an_old_draft_with_a_role_tag_still_stops(self):
        """Only a block draft has roles: anywhere else the tag would be stripped unseen, so it's refused."""
        for tag in ("[safety]", "[/setup]", "[ After ]", "[extra]"):
            with self.subTest(tag=tag):
                with self.assertRaisesRegex(errors.DraftError, "Line 3"):
                    draft.parse(f"@@ 20 | Rows\nPull.\n{tag} Hands down.\n")
        draft.parse("@@ 20 | Rows\n[story] A lighthouse. [/story]\n")

    def test_bad_blocks_are_refused(self):
        spec = "@@ 40 | {} | A block\n"
        work = spec.format("work cat-cow 1")
        bad = [spec.format("sprint cat-cow 1"), spec.format("work"), spec.format("change"), spec.format("work 1"), spec.format("work left"),
               spec.format("work cat-cow left 1"), spec.format("work cat-cow 1 reps=ten"), "@@ 40 | A block\n",
               work + "[setup] Hands down.\n", work + "Hands down. [/setup]\n",
               work + "[setup] Hands down. [/after]\n", work + "[story] [setup] Down. [/setup] [/story]\n",
               work + "[stetup] Hands down. [/stetup]\n"]
        bad += [work + f"Breathe. {m}\n" for m in ("[count 3 go]", "[hold]", "[fill]", "[chime]")]
        for text in bad:
            with self.subTest(text=text):
                with self.assertRaisesRegex(errors.DraftError, r"Line \d+"):
                    draft.parse(HEAD + text)
        with self.assertRaisesRegex(errors.DraftError, "Line 5"):
            draft.parse(HEAD + work + "[hold]\n")
        with self.assertRaisesRegex(errors.DraftError, "Line 5"):   # the line that opened it, not the last
            draft.parse(HEAD + work + "[setup] Hands down.\nAnd knees.\n")
        with self.assertRaisesRegex(errors.DraftError, "Line 1"):
            draft.parse("clock: blcoks\n@@ 40 | A block\nBreathe.\n")
        one("work cat-cow 1", "Breathe in. [pause 3s] And out.\n")


if __name__ == "__main__":
    unittest.main()
