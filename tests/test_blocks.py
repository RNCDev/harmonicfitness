"""The block draft (tools/draft.py, tools/blocks.py): each segment says what kind of block it is and which movement it
belongs to, and each paragraph what it is for. The safety checks and the render both read these, so a block that
can't be read is refused, and an old draft is read as before."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import blocks  # noqa: E402
import catalog  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402
import sessions  # noqa: E402
import skeleton  # noqa: E402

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


CAT = catalog.load()
MENU = {"seconds": 900, "request": {"level": "novice"}, "movements": [
    {"id": i, "name": CAT.movements[i].name, "aliases": []}
    for i in ("cat-cow", "glute-bridge", "air-squat", "side-plank", "reverse-lunge", "childs-pose")]
    + [{"id": "lateral-lunge", "name": "lateral lunge", "aliases": [], "side": "right"}]}


def menu(level="novice", **request):
    return dict(MENU, request=dict(request, level=level))


def timed(movement, seconds, rest=0):
    return {"movement": movement, "seconds": seconds, "rest": rest}


def part(*items, name="Work", **more):
    return dict(more, name=name, items=list(items))


def lay(parts, seconds, level="novice", in_work=0):
    """The plan's blocks, read back as the build will read them."""
    text = skeleton.lay_out_blocks({"parts": parts}, menu(level), CAT, seconds, in_work)
    assert blocks.is_blocks(text)
    return draft.parse(text)


def natural(parts, level="novice"):
    """What a plan comes to before settling."""
    return sum(row[1] for row in skeleton._blocks({"parts": parts}, menu(level), CAT, level, sessions.load().rep_pace))


def kinds(segs, kind):
    return [s for s in segs if s["kind"] == kind]


def total(segs):
    return sum(s["seconds"] for s in segs)


def has_story(seg):
    return any("[story]" in line for _, line in seg["lines"])


class LaidOutAsBlocks(unittest.TestCase):
    def test_setup_follows_level_and_set(self):
        squat = CAT.movements["air-squat"]
        first = [skeleton.setup_seconds(squat, level, 1, False) for level in catalog.LEVELS]
        self.assertTrue(first[0] > first[1] > first[2], first)
        self.assertEqual([skeleton.setup_seconds(squat, level, 3, False) for level in catalog.LEVELS], [15, 10, 8])
        self.assertEqual(skeleton.setup_seconds(squat, "novice", 5, True), 15)
        # the one reminder a limited movement gets at its first set has time of its own
        self.assertEqual(skeleton.setup_seconds(squat, "novice", 1, True), first[0] + 5)
        plan = {"parts": [part(timed("air-squat", 45))]}
        limited = draft.parse(skeleton.lay_out_blocks(plan, menu(limits=["knee=delicate:left"]), CAT, 200))
        self.assertEqual(kinds(limited, "rest")[0]["seconds"], first[0] + 5)

    def test_a_setup_rest_leads_into_its_movement(self):
        parts = [part(timed("glute-bridge", 45, 30), timed("air-squat", 45, 20))]
        segs = lay(parts, natural(parts))
        self.assertEqual([(s["kind"], s["movement"]) for s in segs], [
            ("talk", ""), ("rest", "glute-bridge"), ("work", "glute-bridge"), ("rest", "air-squat"),
            ("work", "air-squat"), ("rest", ""), ("talk", "")])
        self.assertGreaterEqual(segs[3]["seconds"], 30)   # the rest planned after the set before it

    def test_work_is_never_settled(self):
        parts = [part(timed("glute-bridge", 45, 40), timed("air-squat", 45, 40), rounds=2)]
        want = natural(parts) + 60
        segs = lay(parts, want)
        self.assertEqual([s["seconds"] for s in kinds(segs, "work")], [45] * 4)
        self.assertEqual(total(segs), want)
        further = lay(parts, want + 41)   # past what talk can take, the rests grow, never past half
        self.assertEqual([s["seconds"] for s in kinds(further, "work")], [45] * 4)
        self.assertEqual(total(further), want + 41)
        rests = list(zip(kinds(segs, "rest"), kinds(further, "rest")))
        self.assertTrue(all(a["seconds"] <= b["seconds"] <= a["seconds"] * 1.5 for a, b in rests))

    def test_a_shorter_request_never_shortens_a_rest(self):
        parts = [part(timed("glute-bridge", 45, 40), timed("air-squat", 45, 40))]
        want = natural(parts)
        segs = lay(parts, want - 30)
        self.assertEqual([s["seconds"] for s in kinds(segs, "rest")], [s["seconds"] for s in
                                                                      kinds(lay(parts, want), "rest")])
        self.assertEqual(total(segs), want - 30)

    def test_a_longer_planned_rest_wins(self):
        parts = [part(timed("air-squat", 45, 60), rounds=3)]
        want = natural(parts, "advanced") - 20
        third = [s for s in lay(parts, want, "advanced") if s["kind"] == "rest" and s["set"] == 3]
        self.assertGreaterEqual(third[0]["seconds"], 60)

    def test_fixed_rests_keep_the_dose(self):
        names = ("glute-bridge", "air-squat", "cat-cow")
        parts = [part(*(timed(m, 20, 10) for m in names), name="Tabata", rounds=2, fixed=True),
                 part(timed("childs-pose", 60), name="Cool-down")]
        segs = lay(parts, natural(parts) + 40)
        work = [i for i, s in enumerate(segs) if s["kind"] == "work" and s["movement"] in names]
        inside = segs[work[0]:work[-1] + 1]
        self.assertEqual([s["seconds"] for s in kinds(inside, "rest")], [10] * 5)
        lesson = [s for s in segs if s["label"] == "Learn the moves"]
        self.assertEqual([s["kind"] for s in lesson], ["talk"])
        self.assertIs(segs[work[0] - 1], lesson[0])
        self.assertGreaterEqual(lesson[0]["seconds"],
                                sum(skeleton.setup_seconds(CAT.movements[m], "novice", 1, False) for m in names))
        out = segs[work[-1] + 1]   # leaving the method, the next movement still gets its setup
        self.assertEqual((out["kind"], out["movement"]), ("rest", "childs-pose"))
        self.assertGreaterEqual(out["seconds"], skeleton.setup_seconds(CAT.movements["childs-pose"], "novice", 1,
                                                                       False))

    def test_a_long_fixed_rest_needs_no_lesson_and_never_grows(self):
        parts = [part(timed("glute-bridge", 20, 80), timed("air-squat", 20, 80), name="Sprints", fixed=True)]
        segs = lay(parts, natural(parts) + 50)
        self.assertNotIn("Learn the moves", [s["label"] for s in segs])
        between = [s for s in kinds(segs, "rest") if s["movement"] == "air-squat"]
        self.assertEqual([s["seconds"] for s in between], [80])

    def test_no_two_work_blocks_are_ever_adjacent(self):
        """Every set has a "rest" to "go" or a change before it, whatever rests the plan leaves out: a layout that
        can't give one is refused."""
        pair = (timed("glute-bridge", 20), timed("air-squat", 20))
        for name, parts, want in (
                ("ordinary", [part(*pair, rounds=2), part(timed("side-plank", 20))], 365),
                ("fixed", [part(*pair, fixed=True, rest_after=60)], 260),
                ("fixed, then another", [part(*pair, fixed=True), part(*pair, fixed=True)], 320)):
            with self.subTest(name):
                try:
                    segs = lay(parts, want)
                except skeleton.Refused as e:
                    self.assertNotIsInstance(e, (skeleton.TooShort, skeleton.TooLong))
                    continue
                made = [s["kind"] for s in segs]
                self.assertNotIn(("work", "work"), list(zip(made, made[1:])))

    def test_a_fixed_part_without_its_rests_is_refused(self):
        """A fixed rest is never raised in silence, and with none there'd be no "rest" and no next movement."""
        items = (timed("glute-bridge", 20), timed("air-squat", 20))
        rested = (timed("glute-bridge", 20, 10), timed("air-squat", 20, 10))
        for name, fixed in (("between items", part(*items, name="Tabata", fixed=True, rest_after=60)),
                            ("too short", part(timed("glute-bridge", 20, 4), timed("air-squat", 20), name="Tabata",
                                               fixed=True)),
                            ("between rounds", part(timed("glute-bridge", 20), name="Tabata", rounds=2, fixed=True)),
                            ("rest_after too short", part(*rested, name="Tabata", rounds=2, rest_after=3,
                                                          fixed=True))):
            with self.subTest(name), self.assertRaisesRegex(skeleton.ShortRest, "Tabata"):
                lay([fixed], 600)
        last = [part(timed("glute-bridge", 20, 5), timed("air-squat", 20), name="Tabata", fixed=True)]
        lay(last, natural(last))   # the rest after the part's last set isn't the method's to need

    def test_two_sides_are_equal(self):
        parts = [part({"movement": "reverse-lunge", "reps": 8, "rest": 30}, timed("side-plank", 25, 30))]
        segs = lay(parts, natural(parts))
        for movement, reps in (("reverse-lunge", 8), ("side-plank", None)):
            with self.subTest(movement=movement):
                mine = [s for s in segs if s["movement"] == movement and s["kind"] != "rest"]
                self.assertEqual([(s["kind"], s["side"]) for s in mine],
                                 [("work", "first"), ("change", ""), ("work", "second")])
                self.assertEqual(mine[1]["seconds"], 5)
                self.assertEqual(mine[0]["seconds"], mine[2]["seconds"])
                self.assertEqual([mine[0]["reps"], mine[2]["reps"]], [reps, reps])
        asked = [part(dict(timed("side-plank", 25), change=8))]
        self.assertEqual(kinds(lay(asked, natural(asked)), "change")[0]["seconds"], 8)
        only = [part({"movement": "lateral-lunge", "reps": 6, "rest": 30})]
        segs = lay(only, natural(only))
        self.assertEqual([s["side"] for s in kinds(segs, "work")], ["right"])
        self.assertEqual(kinds(segs, "change"), [])

    def test_story_places(self):
        parts = [part(timed("side-plank", 40, 60), timed("air-squat", 45, 60), timed("glute-bridge", 25, 60),
                      {"movement": "reverse-lunge", "reps": 20, "rest": 60}, rounds=2),
                 part(timed("cat-cow", 45), name="Cool-down")]
        segs = lay(parts, natural(parts), in_work=4)
        work = [s for s in kinds(segs, "work") if has_story(s)]
        self.assertEqual(len(work), 4)
        self.assertNotIn("cat-cow", [s["movement"] for s in work])   # a warm-up or cool-down carries none
        stretch = [part(timed("cat-cow", 45), name="Stretch")]   # but a stretch session's holds are its work
        self.assertTrue(has_story(kinds(lay(stretch, natural(stretch)), "work")[0]))
        self.assertFalse([s for s in work if s["reps"] or s["seconds"] < 30 or s["side"] == "second"])
        for seg in kinds(segs, "rest"):
            setup = skeleton.setup_seconds(CAT.movements[seg["movement"]], "novice", seg["set"], False) \
                if seg["movement"] else 0
            self.assertEqual(has_story(seg), seg["seconds"] - setup >= 20, seg)

    def test_off_menu_is_refused(self):
        with self.assertRaises(skeleton.OffMenu):
            lay([part({"movement": "burpee", "reps": 10})], 300)

    def test_too_long_is_refused(self):
        with self.assertRaises(skeleton.TooLong):
            lay([part(timed("air-squat", 45, 60), rounds=3)], 200)
        with self.assertRaises(skeleton.TooShort):
            lay([part(timed("air-squat", 45, 60), rounds=3)], 1800)

    def test_only_the_switch_lays_out_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.draft.txt")
            with open(draft.menu_path(path), "w", encoding="utf-8") as f:
                json.dump(dict(MENU, seconds=200), f)
            with open(os.path.join(tmp, "plan.json"), "w", encoding="utf-8") as f:
                json.dump({"parts": [part(timed("air-squat", 45))]}, f)
            for switch in ("", "1"):
                with self.subTest(switch=switch), mock.patch.dict(os.environ, {"HARMONICFITNESS_BLOCKS": switch}), \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    skeleton.main([path, "--plan", os.path.join(tmp, "plan.json"), "--json", "--in-work", "0"])
                    said = json.loads(out.getvalue())
                    self.assertEqual(blocks.is_blocks(said["draft"]), bool(switch))
                    if switch:
                        self.assertEqual([(b["n"], b["kind"], b["movement"], b["seconds"]) for b in said["blocks"]],
                                         [(n, s["kind"], s["movement"], s["seconds"])
                                          for n, s in enumerate(draft.parse(said["draft"]), 1)])
                    else:
                        self.assertNotIn("blocks", said)


if __name__ == "__main__":
    unittest.main()
