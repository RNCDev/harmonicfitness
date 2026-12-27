"""The block draft (tools/draft.py, tools/blocks.py): each segment says what kind of block it is and which movement it
belongs to, and each paragraph what it is for. The safety checks and the render both read these, so a block that
can't be read is refused, and an old draft is read as before."""
import contextlib
import io
import json
import math
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import audio  # noqa: E402
import blocks  # noqa: E402
import build  # noqa: E402
import catalog  # noqa: E402
import cli  # noqa: E402
import cloud  # noqa: E402
import counts  # noqa: E402
import draft  # noqa: E402
import engines  # noqa: E402
import errors  # noqa: E402
import helpers  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402
import rejoin  # noqa: E402
import render  # noqa: E402
import repeats  # noqa: E402
import routes  # noqa: E402
import sessions  # noqa: E402
import skeleton  # noqa: E402
import timeline  # noqa: E402
import voices  # noqa: E402
from engines import SR  # noqa: E402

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
        limited = draft.parse(skeleton.lay_out_blocks(plan, menu(limits=["knee=delicate:left"]), CAT, 170))
        self.assertEqual(kinds(limited, "rest")[0]["seconds"], first[0] + 5)

    def test_a_setup_rest_leads_into_its_movement(self):
        parts = [part(timed("glute-bridge", 45, 30), timed("air-squat", 45, 20))]
        segs = lay(parts, natural(parts))
        self.assertEqual([(s["kind"], s["movement"]) for s in segs], [
            ("talk", ""), ("rest", "glute-bridge"), ("work", "glute-bridge"), ("rest", "air-squat"),
            ("work", "air-squat"), ("rest", ""), ("talk", "")])
        self.assertGreaterEqual(segs[3]["seconds"], 30)   # the rest planned after the set before it

    def test_reps_to_aim_for_fit_the_set(self):
        def label(**item):
            parts = [part(dict(movement="air-squat", **item))]
            return next(s for s in lay(parts, natural(parts)) if s["kind"] == "work")
        self.assertIn("aim for ten", label(seconds=45, load="aim for ten")["label"])
        slow = label(seconds=40, load="20 lb, three-second lowering, aim for twelve")["label"]
        self.assertIn("three-second lowering, aim for ", slow)
        self.assertNotIn("twelve", slow)
        self.assertGreater(label(reps=8, load="three-second lowering")["seconds"], label(reps=8)["seconds"])

    def test_reps_are_raised_to_fill_a_set_but_never_under_a_limit_or_for_a_beginner(self):
        squat = CAT.movements["air-squat"]
        item = {"movement": "air-squat", "seconds": 60, "load": "aim for twelve"}
        self.assertIn("aim for sixteen", skeleton.Set(squat, item, None, 0.75, True).load)   # a third more, no further
        plan = {"parts": [part(dict(item))]}
        for the_menu in (menu("experienced", limits=["knee=delicate"]), menu("novice")):
            work = next(s for s in draft.parse(skeleton.lay_out_blocks(plan, the_menu, CAT, 200)) if s["kind"] == "work")
            self.assertIn("aim for twelve", work["label"])

    def test_work_is_never_settled(self):
        parts = [part(timed("glute-bridge", 45, 40), timed("air-squat", 45, 40), rounds=2)]
        want = natural(parts) + 60
        segs = lay(parts, want)
        self.assertEqual([s["seconds"] for s in kinds(segs, "work")], [45] * 4)
        self.assertEqual(total(segs), want)
        further = lay(parts, want + 41)   # what both can take, the rests never past half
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
        want = natural(parts, "advanced")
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

    def test_a_method_s_rest_long_enough_teaches_the_next_move_itself(self):
        parts = [part(timed("glute-bridge", 40, 20), timed("air-squat", 40, 20), name="Intervals", rounds=2, fixed=True)]
        segs = lay(parts, natural(parts, "experienced"), "experienced")
        self.assertNotIn("Learn the moves", [s["label"] for s in segs])
        self.assertTrue(all(s["seconds"] >= 20 for s in kinds(segs, "rest")[1:] if s["movement"]))   # the first leads in

    def test_someone_experienced_gets_a_shorter_welcome(self):
        parts = [part(timed("glute-bridge", 45, 20), timed("air-squat", 45, 20), rounds=2)]
        talk = {level: kinds(lay(parts, natural(parts, level), level), "talk")[0]["seconds"] for level in catalog.LEVELS}
        self.assertGreater(talk["novice"], talk["experienced"])
        self.assertEqual(talk["experienced"], talk["advanced"])

    def test_a_plan_a_minute_off_is_mended_at_its_ends_and_a_far_one_refused(self):
        def parts(extra):
            return [part(timed("cat-cow", 60, 10), timed("air-squat", 60, 10), timed("glute-bridge", 60, 10), name="Warm-up"),
                    part(timed("air-squat", 45, 40), timed("glute-bridge", 45, 40), rounds=3),
                    part(timed("childs-pose", 60 + extra), name="Cool-down")]
        want = natural(parts(0), "experienced")
        segs = lay(parts(100), want, "experienced")
        self.assertTrue(draft.over_ok(total(segs), want))
        main = [s["seconds"] for s in kinds(segs, "work") if s["label"].startswith(("Air squat", "Glute bridge"))]
        self.assertEqual(main, [45] * 6)   # the main sets are never code's to change
        with self.assertRaises(skeleton.TooLong):
            lay(parts(0), want - 400, "experienced")
        with self.assertRaises(skeleton.TooShort):
            lay(parts(0), want + 400, "experienced")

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

    def test_too_long_says_what_the_warm_up_and_cool_down_took(self):
        with self.assertRaises(skeleton.TooLong) as e:
            lay([part(timed("cat-cow", 45), name="Warm-up"), part(timed("air-squat", 45, 60), rounds=3)], 200)
        self.assertRegex(str(e.exception), r"the warm-up \d+ seconds of it: shorten those first")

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


def length(text):
    """A fake voice: 0.4 seconds a word, and only words."""
    assert text.strip() and "[" not in text, text
    return 0.4 * len(text.split())


def say(n, word="steady"):
    return " ".join([word] * n) + "."


def tag(role, *paragraphs):
    return f"[{role}]\n" + "\n\n".join(paragraphs) + f"\n[/{role}]"


def block(seconds, spec, *paragraphs):
    return draft.parse(f"{HEAD}@@ {seconds} | {spec} | A block\n" + "\n\n".join(paragraphs) + "\n")[0]


WORK, REST, CHANGE = "work cat-cow 1", "rest cat-cow 1", "change cat-cow 1"
A_WORK, A_REST, A_TALK = block(40, WORK), block(30, REST), block(60, "talk")


def place(seg, before=A_REST, after=A_REST, limit=8, nth=0):
    return blocks.place(seg, before, after, length, limit, nth)


def of(placed, kind):
    return [i for i in placed.items if i.kind == kind]


def gaps(placed):
    """(seconds, the item before, the item after) between what is heard."""
    return [(b.at - (a.at + a.seconds), a, b) for a, b in zip(placed.items, placed.items[1:])]


class Placed(unittest.TestCase):
    def test_cues_are_on_the_beat(self):
        for talk in ([], [say(5)], [say(30), say(25)], [say(20)] * 6, [tag("story", say(90))]):
            with self.subTest(talk=talk):
                placed = place(block(40, WORK, *talk))
                self.assertEqual([(i.at, i.text) for i in of(placed, "count")],
                                 [(37.0, "three"), (38.0, "two"), (39.0, "one")])
                self.assertEqual([i.at for i in of(placed, "time")], [30.0])
                self.assertEqual([(i.at, i.text) for i in of(placed, "cue")], [(0.0, "go")])

    def test_what_opens_a_block_and_what_counts_it_out(self):
        counted = block(40, WORK + " reps=10", say(5))
        for name, seg, before, after, opens, counts in (
                ("a rest after work", A_REST, A_WORK, A_WORK, ["rest", draft.CHIME], True),
                ("talk after work", A_TALK, A_WORK, A_REST, ["rest", draft.CHIME], False),
                ("a rest after talk", A_REST, A_TALK, A_WORK, [], True),
                ("the first block", A_TALK, None, A_REST, [], False),
                ("a change", block(5, CHANGE), A_WORK, A_WORK, ["switch"], True),
                ("counted work", counted, A_REST, A_REST, ["go"], False),
                ("the last block", A_REST, A_WORK, None, ["rest", draft.CHIME], False)):
            with self.subTest(name):
                placed = place(seg, before, after)
                self.assertEqual([i.text for i in placed.items if i.kind in ("cue", "chime")], opens)
                self.assertEqual(len(of(placed, "count")), 3 if counts else 0)
        self.assertEqual(place(block(5, CHANGE), A_WORK, A_WORK).over, 0)
        self.assertEqual(of(place(counted), "time"), [])   # nobody knows when a counted set has ten seconds left

    def test_time_is_said_only_in_longer_timed_work(self):
        def times(seg):
            return [i.at for i in of(place(seg), "time")]
        self.assertEqual(times(block(29, WORK, say(20))), [])
        self.assertEqual(times(block(30, WORK, say(20))), [20.0])
        self.assertEqual(times(block(59, WORK, say(20))), [49.0])
        self.assertEqual(times(block(60, WORK, say(40), say(40))), [30.0, 50.0])
        self.assertEqual(times(block(60, WORK, tag("story", say(20)))), [50.0])
        self.assertEqual(times(block(60, REST, say(20))), [])
        for pool in (blocks.TIME_LEFT, blocks.HALFWAY):
            self.assertGreaterEqual(len(set(pool)), 3)
            self.assertTrue(all(len(said.split()) >= 2 for said in pool))
        first, second = (of(place(block(40, WORK), nth=n), "time")[0].text for n in (0, 1))
        self.assertNotEqual(first, second)

    def test_nothing_overlaps(self):
        for seconds in (8, 10, 15, 30, 40, 60):
            for spec, before, after in ((WORK, A_REST, A_REST), (REST, A_WORK, A_WORK), (REST, A_TALK, A_WORK),
                                        (WORK + " reps=8", A_REST, A_REST), ("talk", None, A_REST)):
                for fill in (0, 0.5, 0.9, 1.3):
                    words = round(seconds * fill / 0.4)
                    for parts in (1, 3):
                        with self.subTest(seconds=seconds, spec=spec, fill=fill, parts=parts):
                            placed = place(block(seconds, spec, *([say(words // parts)] * parts if words else [])),
                                           before, after)
                            if fill == 1.3 and parts == 1:
                                self.assertGreater(placed.over, 0)
                            if not placed.over:
                                self.assertGreaterEqual(min([g for g, _, _ in gaps(placed)], default=0), 0)
                                last = placed.items[-1] if placed.items else None
                                self.assertTrue(not last or last.at + last.seconds <= seconds)

    def test_short_rest_fits_a_name(self):
        placed = place(block(8, REST, tag("setup", "Goblet squats, last set.")), A_WORK, A_WORK)
        self.assertEqual(placed.over, 0)
        self.assertEqual(len(of(placed, "line")), 1)

    def test_quiet_is_not_spread_evenly(self):
        placed = place(block(45, WORK, *[say(14)] * 4))   # 22.4 s of talk
        between = [g for g, a, b in gaps(placed) if a.kind == b.kind == "line"]
        self.assertGreater(between[0], blocks.GAP)   # after the opening cue, and then the talk runs on
        self.assertTrue(all(g <= blocks.GAP + 1e-6 for g in between[1:]))
        self.assertLessEqual(placed.quiet, 8)

    def test_quiet_goes_before_the_time_check_first(self):
        placed = place(block(40, WORK, say(32), say(32)))
        wide = [(a.kind, b.kind) for g, a, b in gaps(placed) if g > blocks.GAP + 1e-6 and b.kind != "count"]
        self.assertEqual(wide, [("line", "time")])

    def test_setup_is_unbroken_and_last(self):
        setup = tag("setup", say(8, "hands"), say(6, "knees"))
        for seconds in (20, 30, 40):
            for talk in ([setup], [setup, tag("story", say(20))], [say(5), setup, tag("after", say(6, "done"))]):
                with self.subTest(seconds=seconds, talk=talk):
                    placed = place(block(seconds, REST, *talk), A_WORK, A_WORK)
                    self.assertEqual(placed.over, 0)
                    said = of(placed, "line")
                    self.assertEqual([i.text.split()[0].strip(".") for i in said[-2:]], ["hands", "knees"])
                    if "[after]" in talk[-1]:
                        self.assertTrue(said[0].text.startswith("done"))
                    inside, count = [g for g, a, b in gaps(placed) if a in said[-2:]]
                    self.assertLessEqual(inside, blocks.GAP + 1e-6)
                    self.assertLessEqual(count, blocks.BREATH + 1e-6)   # a moment to get into place

    def test_what_gives_way(self):
        story, safety = tag("story", say(25, "lighthouse")), tag("safety", say(5, "sharp"))
        seg = block(40, WORK, say(8, "first"), safety, story, say(14, "second"), say(22, "third"),
                    say(12, "fourth"))
        placed = place(seg)
        self.assertEqual(placed.over, 0)
        spoken = [i.text.split()[0].strip(".") for i in of(placed, "line")]
        self.assertEqual([x.text.split()[0] for x in placed.dropped], ["fourth", "third"])   # and no more than it takes
        self.assertEqual(spoken, ["first", "sharp", "lighthouse", "second"])
        worse = place(block(40, WORK, say(8, "first"), safety, tag("story", say(80, "lighthouse"))))
        self.assertGreater(worse.over, 0)
        self.assertEqual(worse.dropped, [])
        self.assertEqual(len(of(worse, "line")), 3)

    def test_same_words_twice_drop_only_one(self):
        placed = place(block(20, WORK, say(23), say(23)))
        self.assertEqual((placed.over, len(placed.dropped), len(of(placed, "line"))), (0, 1, 1))

    def test_a_story_is_whole_and_before_the_time_check(self):
        placed = place(block(40, WORK, say(6, "first"), tag("story", say(20, "story"), say(20, "story")),
                             say(8, "last")))
        self.assertEqual(placed.over, 0)
        check = of(placed, "time")[0].at
        story = [i for i in placed.items if i.text.startswith("story")]
        self.assertLessEqual(story[-1].at + story[-1].seconds, check)
        self.assertLessEqual(story[1].at - (story[0].at + story[0].seconds), blocks.GAP + 1e-6)

    def test_extras_fill_a_long_quiet(self):
        seg = block(29, WORK, say(26), tag("extra", say(16, "one")), tag("extra", say(16, "two")))
        self.assertEqual(place(seg, limit=20).added, [])
        placed = place(seg)
        self.assertEqual([x.text.split()[0] for x in placed.added], ["one"])
        self.assertLessEqual(placed.quiet, 8)
        self.assertGreater(place(block(29, WORK, say(10))).quiet, 8)

    def test_a_steady_set_takes_an_extra_sooner(self):
        """Than a hard one, which has room to breathe, or breathing work, where quiet is right; none is crowded in."""
        def used(movement, talk=40, extra=8):
            seg = block(40, f"work {movement} 1", say(talk), tag("extra", say(extra, "one")))
            return len(place(seg).added)
        self.assertEqual([used(m) for m in ("cat-cow", "burpee", "belly-breathing")], [1, 0, 0])
        self.assertEqual(used("cat-cow", extra=40), 0)

    def test_the_last_ten_seconds_hold_one_cue(self):
        """The last, never a story, a setup, a safety line or the set's only one, and no mark moves for it."""
        def after(*lines, movement="cat-cow"):
            placed = place(block(40, f"work {movement} 1", *lines))
            check = of(placed, "time")[0]
            self.assertEqual((check.at, [i.at for i in of(placed, "count")]), (30.0, [37.0, 38.0, 39.0]))
            self.assertEqual((placed.dropped, placed.over), ([], 0))
            tail = [g for g, a, b in gaps(placed) if a.at >= 30 and "line" in (a.kind, b.kind)]
            self.assertTrue(all(g >= blocks.GAP - 1e-6 for g in tail))
            return [i.text.split()[0].strip(".") for i in of(placed, "line") if i.at > check.at]
        self.assertEqual(after(say(30, "one"), say(10, "two"), say(8, "three")), ["three"])
        self.assertEqual(after(say(30, "one"), say(14, "two")), [])   # too long for a breath either side
        self.assertEqual(after(say(8)), [])
        for role in ("story", "setup", "safety"):
            for talk in (30, 53):
                self.assertEqual(after(say(talk, "one"), tag(role, say(8, "two"))), [], role)
            full = place(block(40, WORK, say(68, "one"), tag(role, say(8, "two"))))   # not even to fit
            self.assertGreater(full.over, 0)
        self.assertEqual(after(say(30, "one"), say(8, "two"), movement="belly-breathing"), [])

    def test_a_pause_is_kept_and_counts_as_quiet(self):
        placed = place(block(29, WORK, f"{say(4, 'in')} [pause 5s] {say(4, 'out')}", say(30)))
        breath = of(placed, "line")[:2]
        self.assertAlmostEqual(breath[1].at - (breath[0].at + breath[0].seconds), 5.0)
        self.assertGreater(place(block(29, WORK, f"{say(4)} [pause 9s] {say(30)}")).quiet, 8.9)

    def test_talk_written_to_its_limit_fits(self):
        for seconds, spec, before, after in ((8, REST, A_WORK, A_WORK), (30, REST, A_WORK, A_WORK),
                                             (45, WORK, A_REST, A_REST), (60, "talk", None, A_REST)):
            with self.subTest(seconds=seconds, spec=spec):
                least, n = blocks.word_range(block(seconds, spec), before, after, 2.5, length)
                self.assertLessEqual(least, n)
                self.assertGreater(n, 0)
                self.assertEqual(place(block(seconds, spec, say(n)), before, after).over, 0)
        self.assertEqual(blocks.word_range(block(5, CHANGE), A_WORK, A_WORK, 2.5, length), (0, 0))

    def test_the_fewest_words_suit_the_block(self):
        def least(spec, seconds=45, *lines):
            return blocks.word_range(block(seconds, spec, *lines), A_WORK, A_WORK, 2.5, length)[0]
        self.assertGreater(least(WORK), least("work burpee 1"))
        self.assertGreater(least("work burpee 1"), 0)
        self.assertEqual([least("work belly-breathing 1"), least(REST, 8)], [0, 0])
        self.assertGreater(least(WORK), least(WORK, 45, "[story] [/story]"))

    def test_long_work_written_to_its_limit_loses_nothing(self):
        for seconds in (60, 75, 90, 120):
            n = blocks.word_range(block(seconds, WORK), A_REST, A_REST, 2.5, length)[1]
            for parts in range(2, 7):
                with self.subTest(seconds=seconds, parts=parts):
                    talk = [say(n // parts + (k < n % parts)) for k in range(parts)]
                    placed = place(block(seconds, WORK, *talk))
                    self.assertEqual((placed.dropped, placed.over), ([], 0))
                    self.assertLessEqual(placed.quiet, 8)

    def test_a_long_welcome_written_to_its_limit_is_not_too_quiet(self):
        for seconds in (45, 60, 75, 90):
            n = blocks.word_range(block(seconds, "talk"), None, A_REST, 2.5, length)[1]
            for parts in range(3, 9):
                with self.subTest(seconds=seconds, parts=parts):
                    talk = [say(n // parts + (k < n % parts)) for k in range(parts)]
                    placed = place(block(seconds, "talk", *talk), None, A_REST)
                    self.assertEqual((placed.over, placed.dropped), (0, []))
                    self.assertLessEqual(placed.quiet, 8)

    def test_talk_breathes_between_paragraphs_and_a_set_does_not(self):
        """Never between two safety, setup or story lines."""
        def wide(seg, before):
            return [g for g, a, b in gaps(place(seg, before)) if a.kind == b.kind == "line" and g > blocks.GAP + 1e-6]
        cues = [say(20)] * 3
        breaths = wide(block(30, "talk", *cues), None)
        self.assertTrue(breaths)
        self.assertLessEqual(max(breaths), blocks.BREATH + 1e-6)
        self.assertLessEqual(len(wide(block(60, WORK, *cues), A_REST)), 1)   # in a set, only after its opening cue
        for role in ("safety", "setup", "story"):
            self.assertEqual(wide(block(60, "talk", tag(role, *cues)), None), [], role)

    def test_a_rest_has_no_long_hole(self):
        """Its spare seconds are shared among its breaks, and a spare line is used before any runs past a breath."""
        placed = place(block(30, REST, say(20), say(20), tag("setup", say(14, "hands"))), A_WORK, A_WORK)
        self.assertGreater(30 - sum(i.seconds for i in placed.items), 5)
        self.assertLessEqual(placed.quiet, blocks.BREATH + 1e-6)
        bare = block(30, REST, say(20), tag("setup", say(14, "hands")))
        spare = block(30, REST, say(20), tag("extra", say(16, "fact")), tag("setup", say(14, "hands")))
        self.assertGreater(place(bare, A_WORK, A_WORK).quiet, blocks.BREATH)
        self.assertEqual(len(place(spare, A_WORK, A_WORK).added), 1)

    def test_halfway_gives_way(self):
        """Before a cue is dropped or an extra added; the other marks never do."""
        def times(placed):
            return [i.at for i in of(placed, "time")]
        self.assertEqual(times(place(block(60, WORK, say(40), say(40)))), [30.0, 50.0])
        across = place(block(60, WORK, say(30), say(45), say(30)))   # the middle one runs past thirty seconds
        self.assertEqual((times(across), across.dropped, len(of(across, "line"))), ([50.0], [], 3))
        quiet = place(block(60, WORK, say(20), tag("extra", say(40)), tag("extra", say(20))))
        self.assertEqual(times(quiet), [50.0])
        self.assertTrue(quiet.added)


def tones(*words):
    """PCM: each number that many seconds of a tone, a break of 0.3 s between them."""
    def tone(seconds):
        return b"".join(struct.pack("<h", int(6000 * math.sin(math.pi * i / 60))) for i in range(round(seconds * SR)))
    return bytes(2 * round(0.3 * SR)).join(tone(w) for w in words)


WORDS = {word: tones(0.4) for word in counts.WORDS}
SESSION = HEAD + "\n\n".join((
    "@@ 20 | talk | Welcome\n" + say(30, "welcome"),
    "@@ 20 | rest cat-cow 1 | Rest\n" + tag("setup", say(30, "hands")),
    "@@ 40 | work cat-cow 1 | Cat-cow\n" + say(50, "slow") + "\n\n" + tag("extra", say(14, "spare")),
    "@@ 20 | rest | Rest\n" + say(20, "easy"),
    "@@ 15 | talk | Close\n" + say(20, "done"))) + "\n"


class LaidOut(unittest.TestCase):
    """A whole session on real clips, and every silence in it, those across the seam between two blocks too."""

    def test_blocks_add_up(self):
        segs = draft.parse(SESSION)
        pcm, rows = audio.assemble_blocks(segs, lambda text: tones(length(text)), WORDS, 8)
        self.assertLessEqual(abs(len(pcm) / 2 - 115 * SR), len(segs))
        self.assertEqual([(r["n"], r["kind"], r["label"], r["movement"]) for r in rows],
                         [(n, s["kind"], s["label"], s["movement"]) for n, s in enumerate(segs, 1)])
        for row, seg in zip(rows, segs):
            self.assertEqual(row["planned"], seg["seconds"])
            self.assertAlmostEqual(row["actual"], seg["seconds"], delta=0.001)
        first = 2 * round(rows[2]["at"] * SR)   # "go" opens the work, and "three" is heard three seconds before it
        self.assertEqual(pcm[first:first + len(WORDS["go"])], WORDS["go"])
        three = first - 2 * 3 * SR
        self.assertEqual(pcm[three:three + len(WORDS["three"])], WORDS["three"])

    def test_overlapping_talk_is_never_mixed(self):
        segs = draft.parse(HEAD + "@@ 10 | talk | Welcome\n" + say(40) + "\n")
        with self.assertRaisesRegex(errors.RenderStopped, "#1 Welcome"):
            audio.assemble_blocks(segs, lambda text: tones(length(text)), WORDS, 8)

    def seam(self, *more):
        """A welcome that ends in quiet, into a rest that opens on it: no cue is heard between them."""
        segs = draft.parse(HEAD + "@@ 20 | talk | Welcome\n" + say(35) + "\n\n@@ 20 | rest cat-cow 1 | Rest\n"
                           + "\n\n".join([*more, tag("setup", say(26, "hands"))]) + "\n\n@@ 20 | work cat-cow 1 | Go\n"
                           + say(40) + "\n")
        return segs, blocks.place_all(segs, length, 8)

    def test_a_silence_across_a_seam_is_found_and_filled(self):
        segs, placed = self.seam()
        self.assertTrue(all(p.quiet <= 8 for p in placed))   # each block passes on its own
        found = blocks.long_silences(segs, placed, 8)
        self.assertEqual([(q.first, q.last) for q in found], [(0, 1)])
        self.assertGreater(found[0].seconds, 8)
        self.assertEqual(blocks.long_silences(segs, placed, 20), [])
        segs, placed = self.seam(tag("extra", say(6, "one")), tag("extra", say(6, "two")))
        self.assertEqual(blocks.long_silences(segs, placed, 8), [])
        self.assertEqual([x.text.split()[0] for x in placed[1].added], ["one", "two"])   # down to a breath, in a rest

    def test_time_checks_differ_from_one_set_to_the_next(self):
        work = "@@ {} | work cat-cow 1 | Go\n" + say(20) + "\n\n@@ 20 | rest cat-cow 1 | Rest\n" + say(20) + "\n\n"
        segs = draft.parse(HEAD + work.format(30) + work.format(20) + work.format(30))
        said = [i.text for p in blocks.place_all(segs, length, 8) for i in of(p, "time")]
        self.assertEqual((len(said), len(set(said))), (2, 2))


class Recorded(unittest.TestCase):
    """render.run with a block draft and a stand-in web voice, billed by the character: what is spoken, what is paid for
    and what is written down. The encode is stood in for, so no ffmpeg."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.home = stack.enter_context(helpers.home(tmp.name))
        self.slower, self.asked, self.run_together, self.pcm = 1.0, [], {}, None   # run_together: {take: how many}
        self.beside = {}   # {line: (the text sent as before it, as after it)}
        self.slow = ()   # lines opening on one of these words run a tenth long, whatever the rest do
        for name, value in (("preflight", "ffmpeg"), ("encode", None), ("clip_seconds", None)):
            stack.enter_context(mock.patch.object(render, name, return_value=value))
        render.encode.side_effect = lambda pcm, out, title: setattr(self, "pcm", bytes(pcm))
        render.clip_seconds.side_effect = lambda text, voice, rate=None: length(text)
        stack.enter_context(mock.patch.object(engines, "speaker", return_value=self.speak))
        stack.enter_context(mock.patch.object(engines, "can_listen", return_value=False))
        self.voice = {"name": "Coach Test", "key": "k", "engine": "fish", "backend": "cloud", "service": "fish",
                      "route": "fish", "model": "s2.1-pro", "revision": None, "concurrency": 1, "max_chars": 0,
                      "pace_file": os.path.join(self.home, "pace.json")}

    def speak(self, text, seed, **context):
        self.asked.append(text)
        self.beside.setdefault(text, []).append((context.get("previous_text"), context.get("next_text")))
        if text in counts.TAKES.values():
            if self.asked.count(text) <= self.run_together.get(text, 0):
                return tones(1.5)
            return tones(0.4, 0.4, 0.4, 0.4)
        return tones(length(text) * (1.1 if text.split()[0] in self.slow else self.slower))

    def render(self, text, **options):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            render.run(draft.parse(text), self.voice, os.path.join(self.home, "x.mp3"), "x.draft.txt", "sha", **options)
        with open(os.path.join(self.home, "x.build.json"), encoding="utf-8") as f:
            return json.load(f), out.getvalue()

    def builds(self):
        return list(records.build_records())

    def words(self):
        return [t.split()[0] for t in self.asked if t.split()[0] in ("spare", "more", "last")]

    def test_a_slow_voice_never_moves_a_set(self):
        self.slower = 1.1
        segs = draft.parse(SESSION)
        rec, _ = self.render(SESSION)
        self.assertEqual([r["at"] for r in rec["blocks"]],
                         [sum(s["seconds"] for s in segs[:n]) for n in range(len(segs))])
        self.assertEqual([r["at"] for r in rec["timeline"]], [r["at"] for r in rec["blocks"]])
        self.assertAlmostEqual(rec["drift"], 0, places=3)
        go = 2 * round(rec["blocks"][2]["at"] * SR)
        self.assertEqual(self.pcm[go - 200:go], bytes(200))
        self.assertGreater(audio.speech_level(self.pcm[go:go + SR // 2]), -40)

    QUIET = HEAD + "\n\n".join((
        "@@ 20 | talk | Welcome\n" + say(35),
        "@@ 29 | work cat-cow 1 | Cat-cow\n" + "\n\n".join(
            [say(46, "slow"), *(tag("extra", say(9, word)) for word in ("spare", "more", "last"))]),
        "@@ 15 | talk | Close\n" + say(24, "done"))) + "\n"

    def test_talk_that_cannot_fit_stops(self):
        text = self.QUIET.replace(say(35), say(42, "welcome")).replace(say(24, "done"), say(34, "done"))
        self.slower, self.slow = 0.8, ("welcome", "done")   # both fit as predicted, neither as spoken
        with self.assertRaises(errors.RenderStopped) as got:
            self.render(text)
        said = str(got.exception)
        self.assertRegex(said, r"(?m)^\s+#1 Welcome: .*1\.7 seconds")
        self.assertRegex(said, r"(?m)^\s+#3 Close: .*1\.3 seconds")   # every one of them at once
        self.assertNotIn("#2", said)
        self.assertIsNone(self.pcm)
        self.assertEqual(self.words(), [])   # the work wants an extra, but none is paid for in a build that stops
        failed = self.builds()
        self.assertEqual([r["kind"] for r in failed], ["failed"])   # it was paid for, so it's on record, once
        self.assertEqual(failed[0]["chars_sent"], sum(map(len, self.asked)))

    def test_talk_the_voice_says_too_slowly_loses_a_sentence(self):
        """The welcome fits as predicted and not as spoken: it's trimmed and recorded, never refused."""
        text = self.QUIET.replace(say(35), say(30, "welcome")[:-1] + ". " + say(11, "welcome")[:-1] + ".")
        self.slower, self.slow = 0.8, ("welcome",)
        rec, out = self.render(text)
        self.assertIn("#1: taken out to fit its time", out)
        self.assertEqual([r["actual"] for r in rec["blocks"]], [r["planned"] for r in rec["blocks"]])

    def test_an_extra_is_recorded_only_when_needed(self):
        self.render(self.QUIET)
        self.assertEqual(self.words(), [])
        self.asked.clear()
        self.voice["key"] = "quicker"
        self.slower = 0.8   # the work comes out too quiet
        rec, _ = self.render(self.QUIET)
        self.assertEqual(self.words(), ["spare"])
        self.assertEqual(self.asked[-1].split()[0], "spare")   # after everything else had been heard
        self.assertNotIn("long_silences", rec)
        self.assertEqual(rec["chars_sent"], sum(map(len, self.asked)))   # both rounds are in the cost
        self.assertAlmostEqual(rec["usd_estimate"], cloud.estimate("fish", "s2.1-pro", self.asked)[1], places=4)
        self.asked.clear()
        rec, _ = self.render(self.QUIET)
        self.assertEqual((self.asked, rec["chars_sent"]), ([], 0))   # built again: nothing is paid for twice

    def test_the_allowance_covers_all_a_build_may_send(self):
        """The figure the lint prices is enough for the whole recording, however many extras it comes to need, and one
        character less stops the build before anything is sent."""
        segs = draft.parse(self.QUIET)
        priced = sum(map(len, set(counts.block_speech(segs, self.voice))))
        self.slower = 0.6
        with self.assertRaises(errors.RenderStopped):
            self.render(self.QUIET, max_chars=priced - 1)
        self.assertEqual((self.asked, self.builds()), ([], []))
        self.render(self.QUIET, max_chars=priced)
        self.assertGreater(len(self.words()), 1)
        self.assertLessEqual(sum(map(len, self.asked)), priced)

    def test_a_line_said_again_shorter_fits_the_approved_figure(self):
        """The lint prices a margin for it: without one, a slow voice stopped a recording once nearly all of it was paid for."""
        import tts_build
        text = self.QUIET.replace(say(35), say(30, "welcome")[:-1] + ". " + say(11, "welcome")[:-1] + ".")
        report = tts_build.Report([], False, 150.0, voice=dict(self.voice, backend="cloud"))
        report.price(counts.block_speech(draft.parse(text), self.voice), None, counts.AGAIN)
        self.slower, self.slow = 0.8, ("welcome",)
        self.render(text, max_chars=report.sent)
        self.assertLessEqual(sum(map(len, self.asked)), report.sent)

    def test_takes_made_again_count_toward_the_allowance_too(self):
        priced = sum(map(len, set(counts.block_speech(draft.parse(self.QUIET), self.voice))))
        self.run_together = dict.fromkeys(counts.TAKES.values(), 3)
        with self.assertRaises(errors.RenderStopped):
            self.render(self.QUIET, max_chars=priced)
        self.assertLessEqual(sum(map(len, self.asked)), priced)
        self.assertEqual(self.builds()[-1]["chars_sent"], sum(map(len, self.asked)))

    def test_a_count_take_that_wont_split_is_paid_for_and_kept(self):
        self.run_together = dict.fromkeys(counts.TAKES.values(), 1)
        rec, _ = self.render(self.QUIET)
        takes = [t for t in self.asked if t in counts.TAKES.values()]
        self.assertEqual(len(takes), 2 * len(counts.TAKES))
        self.assertEqual(rec["chars_sent"], sum(map(len, self.asked)))
        self.asked.clear()
        self.render(self.QUIET)
        self.assertEqual(self.asked, [])

    def test_a_count_refused_every_time_is_spoken_afresh_by_the_next_build(self):
        go = counts.TAKES["go"]
        self.run_together = {go: len(counts.SEEDS)}
        with self.assertRaisesRegex(errors.CoachError, "(?s)Coach Test.*separate words.*[Bb]uild again"):
            self.render(self.QUIET)
        self.assertEqual(self.asked.count(go), len(counts.SEEDS))   # and no more are paid for in the build that stops
        self.assertEqual(self.builds()[-1]["chars_sent"], sum(map(len, self.asked)))
        self.asked.clear()
        self.run_together = {}
        self.render(self.QUIET)
        self.assertEqual(self.asked, [go])   # only the refused takes went: every other clip is still there

    def test_each_line_is_sent_with_its_real_neighbors(self):
        """A service that joins paragraphs hears the ones placed beside a line, never the code's own words."""
        first, slow, spare, done = say(35), say(46, "slow"), say(9, "spare"), say(24, "done")
        self.slower, self.run_together = 0.8, {counts.TAKES["go"]: 1}
        self.render(self.QUIET)
        self.assertEqual({t: self.beside[t] for t in (first, slow, spare, done)},
                         {first: [(None, slow)], slow: [(first, done)], done: [(slow, None)], spare: [(slow, done)]})
        self.assertEqual(self.beside[counts.TAKES["go"]], [(None, None)] * 2)
        self.voice["key"] = "another"
        self.render(SESSION)
        for text in (*counts.TAKES.values(), blocks.TIME_LEFT[0]):
            self.assertEqual(set(self.beside[text]), {(None, None)}, text)

    def test_a_silence_no_extra_can_fill_is_warned_of(self):
        quiet = []
        self.slower = 0.6
        text = self.QUIET.replace("extra]", "setup]").replace(say(35), say(12))
        rec, _ = self.render(text, quiet=quiet)
        self.assertEqual(quiet[0][:2], (1, "Welcome"))
        self.assertGreater(quiet[0][2], 8)
        self.assertEqual(rec["long_silences"][0]["segment"], 1)

    def test_the_codes_own_words_are_never_the_writers_to_reword(self):
        """The take check hears a count and a time check like any line, but losing one never stops the build: a count
        has other takes tried, and a time check keeps its best."""
        heard = {}
        self.voice.update(backend=None, engine="phonon", route="local")
        speak = self.speak

        def say_it(text, seed):
            pcm = speak(text, seed) + bytes(2 * len(self.asked))   # each take its own length, to know it by
            lost = text == counts.TAKES["go"] and self.asked.count(text) <= render.CHECK_TAKES
            heard[pcm] = text.replace("go", "") if lost else "" if text in blocks.TIME_LEFT else text
            return pcm
        with mock.patch.object(engines, "speaker", return_value=say_it), \
                mock.patch.object(engines, "listener", return_value=lambda pcm: heard[pcm]):
            rec, _ = self.render(SESSION)
        self.assertEqual(self.asked.count(counts.TAKES["go"]), render.CHECK_TAKES + 1)
        self.assertEqual(self.asked.count(blocks.TIME_LEFT[0]), render.CHECK_TAKES)
        self.assertIn(blocks.TIME_LEFT[0], rec["check"]["unclear"])
        self.assertEqual(rec["check"]["lines"], len(set(self.asked)) + 1)   # both rounds: the count's second take too

    def test_speaking_ahead_is_refused(self):
        """Which lines are spoken is known only once the clips are, so nothing can be spoken ahead."""
        path = os.path.join(self.home, "x.draft.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(SESSION)
        with open(paths.PROFILE, "w", encoding="utf-8") as f:
            f.write("+++\nschema = 6\n+++\n")
        for flag in ("--follow", "--clips-only"):
            with self.subTest(flag=flag), contextlib.redirect_stderr(io.StringIO()) as err, \
                    mock.patch.object(routes, "usable", lambda *a, **k: (True, "")):   # with no local engine too
                self.assertEqual(cli.run(lambda: build.main([path, "x", flag, "--coach", "Coach Mike"])), cli.USAGE)
                self.assertIn(flag, err.getvalue())
        self.assertEqual(self.asked, [])


class Checked(unittest.TestCase):
    """What stops a block draft before it's recorded (blocks.check), at a pace of 0.4 seconds a word."""
    VOICE = {"name": "Coach Test", "key": "k", "engine": "phonon", "backend": None, "route": "local", "model": "m"}

    def setUp(self):
        for name, value in (("pace", lambda *a, **k: (14.0, True)), ("clip_seconds", lambda text, v, rate=None: length(text))):
            patched = mock.patch.object(voices, name, value)
            patched.start()
            self.addCleanup(patched.stop)

    def check(self, text, bed=False):
        """The issues, and the notes as `self.notes`."""
        found, self.notes = blocks.check(draft.parse(text), self.VOICE, bed)
        return found

    def work(self, *paragraphs, spec=WORK, seconds=40):
        """The issues of one block between two that pass."""
        return self.check(f"{HEAD}@@ 20 | talk | Welcome\n{say(35)}\n\n@@ {seconds} | {spec} | It\n"
                          + "\n\n".join(paragraphs) + f"\n\n@@ 15 | talk | Close\n{say(24)}\n")

    def test_talk_fits_and_quiet_stays_inside_the_limit(self):
        self.assertEqual(self.work(say(45)), [])
        for spec in (WORK, WORK + " reps=10"):
            with self.subTest(spec=spec):
                self.assertEqual([n for n, _ in self.work(say(52), tag("safety", say(51)), spec=spec)], [2])
                self.assertEqual(self.work(say(20), spec=spec), [])   # a long quiet is told, never a stop
        self.assertEqual(self.work(*[say(24)] * 4), [])   # it fits with a cue left out, as a recording would leave it
        self.assertIn("left out", "".join(text for n, text in self.notes if n == 2))
        self.assertTrue(self.work(say(24), tag("safety", say(24)), tag("story", say(24)), tag("setup", say(24))))
        self.assertEqual(self.work(say(24), tag("extra", say(12)), tag("extra", say(12))), [])   # every extra is counted

    def test_words_written_to_the_range_always_pass(self):
        """A set's `most` in even lines and its closing line, in coaching of the usual weight, with nothing left out."""
        a_second = 0.91 * blocks._pace(self.VOICE).a_second
        with mock.patch.object(voices, "clip_seconds", lambda text, v, rate=None:
                               len(text.split()) / a_second if text.startswith("even") else length(text)):
            for seconds in (30, 45, 60, 90):
                segs = [A_TALK, block(seconds, WORK), A_REST]
                (_, most), closing = blocks.word_ranges(segs, self.VOICE)[1], blocks.closings(segs, self.VOICE)[1]
                self.assertGreater(closing, 0)
                for parts in range(max(2, math.ceil(most / 40)), max(2, most // 14) + 1):
                    with self.subTest(seconds=seconds, parts=parts):
                        even = [say(most // parts + (k < most % parts), "even") for k in range(parts)]
                        self.assertEqual(self.work(*even, say(closing, "even"), seconds=seconds), [])
                        self.assertNotIn("left out", "".join(text for _, text in self.notes))
        others = [block(20, WORK), block(45, WORK + " reps=9"), block(60, "work belly-breathing 1"), A_REST]
        self.assertEqual(blocks.closings(others, self.VOICE), [0] * 4)
        # past the range one cue may give way, and no more, though a recording would leave out what it must
        self.assertEqual(self.work(*[say(24)] * 4), [])
        for cues in (5, 12):
            self.assertEqual(place(block(40, WORK, *[say(24)] * cues)).over, 0)
            found = self.work(*[say(24)] * cues)
            self.assertEqual([n for n, _ in found], [2])
            self.assertIn(f"about {24 * (cues - 3)} words", found[0][1])

    def test_too_little_talk_is_a_note(self):
        """And what to cut is counted in the block's own words, however long they are."""
        self.assertEqual(self.work(say(26)), [])
        self.assertRegex("\n".join(text for n, text in self.notes if n == 2), r"about \d+ words more")
        self.assertEqual(self.work(say(30), say(30)), [])
        self.assertEqual([n for n, _ in self.notes], [])
        with mock.patch.object(voices, "clip_seconds", lambda text, v, rate=None: 2 * length(text)):
            slow = self.work(say(45))[0][1]
        over, cut = (float(x) for x in re.search(r"runs ([\d.]+) s over.*about (\d+) words", slow).groups())
        self.assertAlmostEqual(cut, over / 0.8, delta=1)

    def test_a_silence_across_a_seam_is_seen(self):
        def run(welcome, extra="", bed=False):
            """(blocks with an issue, blocks with a note)"""
            found = self.check(HEAD + f"@@ 20 | talk | Welcome\n{say(welcome)}\n\n@@ 20 | rest cat-cow 1 | Rest\n{extra}"
                               + tag("setup", say(26)) + "\n\n@@ 20 | work cat-cow 1 | Go\n" + say(40) + "\n", bed)
            return [n for n, _ in found], [n for n, _ in self.notes]
        self.assertEqual(run(40), ([], [1]))   # a little over the limit: told, never stopped
        self.assertIn("#2 Rest", self.notes[0][1])
        self.assertEqual(run(20), ([], [1]))
        self.assertEqual(run(40, bed=True), ([], []))
        self.assertEqual(run(40, tag("extra", say(6)) + "\n"), ([], []))

    def test_a_setup_names_its_movement(self):
        lines = (say(10), tag("setup", say(24)))
        self.assertEqual(self.work(*lines, spec=REST, seconds=20), [])
        self.assertTrue(self.work(*lines, spec="rest", seconds=20))

    def test_what_code_says_itself_is_taken_out(self):
        """Only a whole sentence that is a cue, a countdown into one or a time left; any other stays word for word, and
        a cue inside one never stops the build."""
        def tidy(line):
            got = blocks.tidy(f"{HEAD}@@ 40 | {WORK} | It\n{line}\n\nLong and tall.\n")[0]
            return [(x.role, x.text) for x in blocks.lines(draft.parse(got)[0])][:-1]
        for said, left in (("Go.", ""), ("And rest.", ""), ("Switch sides.", ""), ("Three, two, one, go.", ""),
                           ("Three. Two. One. Go.", ""), ("Ten seconds left.", ""), ("Thirty seconds to go.", ""),
                           ("Halfway.", ""), ("That's halfway.", ""), ("Breathe out. Ten seconds left now.", "Breathe out."),
                           ("Up you come. [pause 1s] Go.", "Up you come. [pause 1s]")):
            with self.subTest(said=said):
                self.assertEqual(tidy(said), [("cue", left)] if left else [])
                self.assertEqual(tidy(tag("extra", said)), [("extra", left)] if left else [])
        for said in ("If your knee aches, rest.", "If anything hurts, switch.", "If it pinches, [pause 1s] rest.",
                     "Any pain? Rest.", "When you're ready, go as deep as feels good.", "Get ready, go slow on this one.",
                     "Rest [pause 1s] your hands on your hips.", "Squeeze it, and rest.", "Lower slowly, five seconds.",
                     "Lower in five seconds.", "Lower slowly. Five seconds.", "Halfway there, keep that long back tall.",
                     "If it hurts, three, two, one, rest.", "Breathe. Go.",
                     tag("story", "The rowers had one shot. Go. Ten seconds left."),
                     tag("safety", "Mind that knee. And rest. Ten seconds left.")):
            with self.subTest(said=said):
                text = f"{HEAD}@@ 40 | {WORK} | It\n{said}\n"
                self.assertEqual(blocks.tidy(text), (text, ""))
                if "[story]" not in said:
                    self.assertEqual(self.work(said, say(45), tag("extra", say(12))), [])

    def test_every_line_can_be_read_an_unused_extra_too(self):
        for line in ("Do 3 more.", "Ten lbs each.", "Breathe & lift.", "Wait... and lift.", "Breathe.", say(60)):
            with self.subTest(line=line):
                self.assertTrue(self.work(say(45), tag("extra", line), tag("extra", say(3))))

    def test_what_is_still_to_be_written(self):
        segs = draft.parse(HEAD + "@@ 20 | talk | A\n\n@@ 30 | work cat-cow 1 | B\n" + say(9) + "\n[story] [/story]\n\n"
                           "@@ 6 | change cat-cow 1 | C\n\n@@ 30 | work cat-cow 1 | D\n[pause 3s]\n\n"
                           "@@ 5 | rest cat-cow 2 | E\n\n@@ 30 | work cat-cow 2 | F\n" + say(9) + "\n")
        ranges = blocks.word_ranges(segs, self.VOICE)
        self.assertEqual(ranges[4], (0, 0))
        self.assertEqual(blocks.word_limits(segs, self.VOICE), [most for _, most in ranges])
        self.assertEqual([blocks.unwritten(seg, least) for seg, (least, _) in zip(segs, ranges)],
                         [True, True, False, True, False, False])

    def test_an_opening_never_loses_a_line(self):
        """It holds the made-by-AI line and the limits' side, in the coach's own words, so none of it gives way."""
        opening = block(20, "talk", *[say(20)] * 3)
        kept = blocks.place(opening, None, A_REST, length, 8)
        self.assertEqual(kept.dropped, [])
        self.assertGreater(kept.over, 0)
        self.assertTrue(place(opening).dropped)

    def test_a_lone_sentence_is_joined_only_to_one_of_its_role(self):
        body = [tag("safety", "Mind the knee."), "Slow and steady.", "Long and tall.", tag("extra", "Slow it down."),
                tag("extra", "Breathe out now."), "Eyes on the floor.", tag("story", "It was dark.", "It was late.")]
        lines, n = rejoin.join_roles(block(60, WORK, *body), lambda clip: True)
        again = blocks.lines(block(60, WORK, *lines))
        self.assertEqual(n, 1)
        self.assertEqual([(x.role, x.text) for x in again], [
            ("safety", "Mind the knee."), ("cue", "Slow and steady. Long and tall."), ("extra", "Slow it down."),
            ("extra", "Breathe out now."), ("cue", "Eyes on the floor."), ("story", "It was dark."),
            ("story", "It was late.")])

    def test_a_set_s_last_line_is_never_joined_to_the_talk_before_it(self):
        body = ["Slow and steady. Long and tall.", "Lower it down."]
        self.assertEqual(rejoin.join_roles(block(60, WORK, *body), lambda clip: True), (body, 0))


class Built(unittest.TestCase):
    """./harmonicfitness build on a block draft, up to the recording."""
    TEXT = ("movements: dead bug\nclock: blocks\n\n@@ 14 | talk | Welcome\n"
            "Quick one today. I'm AI, not a trainer in the room, so use your good judgment, and mind that left wrist.\n\n"
            "Lie down when you're ready, and get comfortable on the floor with your knees up.\n\n"
            "@@ 20 | rest dead-bug 1 | Set up\n[setup]\nThe dead bug is first. Lie on your back, arms up, knees over your "
            "hips. Slide one heel away, "
            "then bring it home and change over. Nothing hurries here, and the floor holds you up.\n[/setup]\n\n[extra]\nShake your legs out.\n"
            "[/extra]\n\n@@ 30 | work dead-bug 1 | Dead bug\nSlide the heel out, and keep your low back down.\n\n"
            "Breathe out as it goes. Bring it home, and send the other one out just as slowly as the first.\n\n"
            "@@ 14 | talk | Close\nThat's all of it. Let everything go heavy on the floor for a while.\n\n"
            "Roll to one side, take your time, and come up slowly. See you next time.\n")

    def build(self, text, *flags):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "me")
            shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "listener"), home)
            path = os.path.join(home, "workouts", "x", "x.draft.txt")
            os.makedirs(os.path.dirname(path))
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            out = io.StringIO()
            with helpers.home(home), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                    mock.patch.object(routes, "usable", lambda *a, **k: (True, "")):
                helpers.menu_for(path, home)
                code = cli.run(build.main, [path, "x", "--coach", "Coach Mike", "--lint-only", *flags])
            with open(path, encoding="utf-8") as f:
                return code, out.getvalue(), f.read()

    def test_a_finished_draft_passes_and_no_quiet_is_written_into_it(self):
        code, out, after = self.build(self.TEXT, "--retime", "--fill", "--names", "--join")
        self.assertEqual(code, 0, out)
        self.assertNotIn("[hold", after)
        self.assertNotIn("[fill", after)
        said = [x.text for x in blocks.lines(draft.parse(self.TEXT)[0])]
        self.assertEqual([x.text for x in blocks.lines(draft.parse(after)[0]) if x.role != "safety"], said[:1])
        self.assertIn("Chest pain", after)   # code's own line, and a sentence made way for it

    def test_a_skeleton_gives_its_limits_and_stops(self):
        bare = "\n".join(line for line in self.TEXT.splitlines() if line.startswith(("movements", "clock", "@@")))
        code, out, _ = self.build(bare)
        self.assertEqual(code, 1)
        self.assertIn("no words yet", out)
        self.assertNotIn("silence", out)

    def test_a_cue_the_host_says_is_taken_out_of_the_draft(self):
        code, out, after = self.build(self.TEXT.replace("Bring it home,", "Ten seconds left. Bring it home,"))
        self.assertEqual(code, 0, out)
        self.assertIn('"Ten seconds left." (#3)', out)
        self.assertNotIn("Ten seconds left", after)

    def test_wording_never_stops_it_and_a_wrong_plan_does(self):
        for was, now, gone in (("I'm AI, not a trainer in the room", "I'm your trainer", ""),
                               ("Breathe out as it goes.", "Take 12 & a half… breaths @ 50% — Erdős's way.", "12"),
                               ("Breathe out as it goes.", "And one more long breath for me, all the way out. " * 12, "")):
            with self.subTest(now=now):
                code, out, after = self.build(self.TEXT.replace(was, now))
                self.assertEqual(code, 0, out)
                self.assertRegex(after, r"\bAI\b")
                if gone:
                    self.assertNotIn(gone, after)
        self.assertEqual(self.build(self.TEXT.replace("dead-bug 1", "burpee 1"))[0], 1)

    def test_a_warning_is_the_last_thing_cut(self):
        import mend
        seg = draft.parse(HEAD + "@@ 7 | rest cat-cow 1 | Rest\n[safety]\nSit tall on the bench with your shoulders down. Breathe in for a "
                          "slow count of four. Feel dizzy, breathe normally.\n[/safety]\n")[0]
        for role in ("safety", "setup"):
            one = dict(seg, lines=[(n, line.replace("safety", role)) for n, line in seg["lines"]])
            new, gone = mend.trimmed(one, A_TALK, None, length, 8)
            self.assertTrue(gone)
            self.assertIn("Feel dizzy, breathe normally.", " ".join(line for _, line in new["lines"]))

    def test_figures_are_said_in_words(self):
        import mend
        for said, words in (("In 1984, 2,500 people", "In nineteen eighty-four, two thousand five hundred people"), ("by 1905", "by nineteen oh five"),
                            ("$20", "twenty dollars"), ("an F1 car", "an F one car"), ("in 3D", "in three D"), ("3.5 kg", "three point five kilos"), ("the 21st", "the twenty-first"),
                            ("the 1980s", "the nineteen eighties"), ("10lbs", "ten pounds"), ("in 2009", "in two thousand and nine"),
                            ("wait [pause 1.5s] go on", "wait [pause 1.5s] go on"), ("well... yes...", "well, yes.")):
            self.assertEqual(mend.readable(said), words)


class WordLimits(unittest.TestCase):
    """skeleton --coach: how many words each block holds at that coach's pace, never at a guess."""

    def run_it(self, coach, measured):
        with tempfile.TemporaryDirectory() as tmp, helpers.home(tmp):
            path = os.path.join(tmp, "x.draft.txt")
            with open(draft.menu_path(path), "w", encoding="utf-8") as f:
                json.dump(dict(MENU, seconds=200), f)
            with open(os.path.join(tmp, "plan.json"), "w", encoding="utf-8") as f:
                json.dump({"parts": [part(timed("air-squat", 45))]}, f)
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.dict(os.environ, {"HARMONICFITNESS_BLOCKS": "1"}), \
                    mock.patch.object(routes, "usable", lambda *a, **k: (True, "")), \
                    mock.patch.object(voices, "pace", lambda *a, **k: (14.0, measured)), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cli.run(skeleton.main, [path, "--plan", os.path.join(tmp, "plan.json"), "--json", "--write",
                                               "--in-work", "0", "--coach", coach])
            return code, out.getvalue(), os.path.exists(path)

    def test_each_block_gets_its_words(self):
        code, out, _ = self.run_it("coach-mike-local", True)
        self.assertEqual(code, 0)
        rows = json.loads(out)["blocks"]
        self.assertTrue(all(row["words"] == row["most"] > 0 and row["least"] <= row["most"] for row in rows))
        self.assertEqual([row["closing"] > 0 for row in rows], [row["kind"] == "work" for row in rows])
        self.assertGreater(rows[0]["words"], min(row["words"] for row in rows))

    def test_no_pace_no_words(self):
        self.assertEqual(self.run_it("coach-mike-local", False), (cli.UNMEASURED, "", False))
        self.assertEqual(self.run_it("Coach Nobody", True), (cli.USAGE, "", False))


# a session with a two-sided set, a counted one and an extra
READ = ("movements: single-arm row, cat-cow\nclock: blocks\n\n"
        "@@ 25 | talk | Welcome\n[safety]\nSharp pain means stop.\n[/safety]\n\n"
        "@@ 18 | rest single-arm-row 1 | Set up the row\n[setup]\nRight hand on the bench.\n[/setup]\n\n"
        "@@ 30 | work single-arm-row 1 left | Single-arm row, left\nElbow close.\n\n"
        "@@ 6 | change single-arm-row 1 right | Change to the right\n\n"
        "@@ 30 | work single-arm-row 1 right | Single-arm row, right\nSame row.\n\n"
        "@@ 30 | rest cat-cow 1 | Rest\n\n"
        "@@ 40 | work cat-cow 1 | Warm-up: Cat-cow, 40 seconds\nBreathe in.\n\n"
        "@@ 18 | rest cat-cow 2 | Rest\n\n"
        "@@ 40 | work cat-cow 2 | Cat-cow set 2, 40 seconds\nBreathe out.\n\n"
        "@@ 20 | talk | Close\nThat's the session.\n")


def recorded(text):
    """The build record's blocks and length for a draft whose blocks ran to plan."""
    rows, at = [], 0
    for n, s in enumerate(draft.parse(text), 1):
        rows.append({"n": n, "kind": s["kind"], "label": s["label"], "movement": s["movement"], "at": at,
                     "planned": s["seconds"], "actual": s["seconds"]})
        at += s["seconds"]
    return {"blocks": rows, "timeline": [{"at": r["at"], "label": r["label"]} for r in rows], "actual_s": at}


class ReadElsewhere(unittest.TestCase):
    """The Record card, the Logs page and the build's warnings read a block draft by its kinds and roles."""

    def test_the_summary_counts_a_set_once_however_many_sides(self):
        plan = draft.summary(READ, catalog.shown_names(catalog.load(), draft.declared(READ)))
        rows = {r["what"]: (r["kind"], r["segments"], r["seconds"]) for r in plan["rows"]}
        self.assertEqual([r["kind"] for r in plan["rows"]], ["movement", "movement", "rest", "talk"])
        self.assertEqual(rows["Single-arm row"], ("movement", 1, 60))
        self.assertEqual(rows["Cat-cow"], ("movement", 2, 80))
        self.assertEqual(rows["Rests"], ("rest", 3, 72))   # the change's seconds too, but it's no rest
        self.assertEqual(rows[draft.TALK], ("talk", 2, 45))
        self.assertEqual(plan["seconds"], sum(s["seconds"] for s in draft.parse(READ)))

    def test_the_timeline_has_a_step_for_each_set(self):
        got = timeline.of(recorded(READ), READ, [])
        self.assertTrue(got["exact"])
        self.assertEqual([(s["at"], s["kind"], s.get("what")) for s in got["steps"]],
                         [(0, "talk", None), (25, "rest", None), (43, "movement", "Single-arm row"),
                          (109, "rest", None), (139, "movement", "Cat-cow"), (179, "rest", None),
                          (197, "movement", "Cat-cow"), (237, "talk", None)])
        self.assertEqual(got["steps"][4]["part"], "warm-up")
        # the movements come from the record's blocks, so a log without its draft still has them
        self.assertEqual(timeline.of(recorded(READ), None, [])["steps"][2]["what"], "Single-arm row")

    def test_an_old_draft_is_still_read_by_its_labels(self):
        old = "movements: cat-cow\n\n@@ 30 | Cat-cow\nGo.\n\n@@ 20 | Rest\nRest.\n\n@@ 30 | Cat-cow again\nGo.\n"
        plan = draft.summary(old, catalog.shown_names(catalog.load(), ["cat-cow"]))
        self.assertEqual([(r["what"], r["segments"], r["seconds"]) for r in plan["rows"]],
                         [("Cat-cow", 2, 60), ("Rests", 1, 20)])
        rec = {"timeline": [{"at": 0, "label": "Cat-cow"}, {"at": 30, "label": "Rest"}], "actual_s": 80}
        self.assertEqual([s["kind"] for s in timeline.of(rec, old, [])["steps"]], ["movement", "rest"])

    def test_role_tags_are_never_words_and_an_extra_may_never_be_heard(self):
        text = HEAD + "@@ 40 | rest cat-cow 1 | Rest\n[setup] Hands down. [/setup]\n[story] A lighthouse stood. [/story]\n"
        self.assertEqual(repeats.story_share(text), (3, 5))
        self.assertEqual(repeats.story_share(text + "[extra] Slow is good here. [/extra]\n"), (3, 5))
        self.assertEqual(repeats.sentences(text), ["Hands down.", "A lighthouse stood."])

    def test_an_extra_is_still_checked_for_repeats_and_claims(self):
        text = HEAD + "@@ 40 | work cat-cow 1 | Cat-cow\nBreathe\n[extra] That set looked smoother. [/extra]\n"
        self.assertEqual(repeats.sentences(text), ["Breathe", "That set looked smoother."])
        self.assertEqual(len(repeats.seen_claims(text)), 1)

    def test_a_story_is_counted_by_its_wrapper_and_not_in_work(self):
        long = "[story]\nOne.\n\nTwo.\n\nThree.\n[/story]\n"
        self.assertEqual(repeats.stacked_stories(HEAD + "@@ 40 | rest cat-cow 1 | Rest\n" + long), [])
        three = "[story] One. [/story]\n[story] Two. [/story]\n[story] Three. [/story]\n"
        self.assertEqual(len(repeats.stacked_stories(HEAD + "@@ 40 | rest cat-cow 1 | Rest\n" + three)), 1)
        self.assertEqual(repeats.stacked_stories(HEAD + "@@ 40 | work cat-cow 1 | Cat-cow\n" + three), [])
        figures = "[story] Ten million, two billion, five percent, a hundred, a thousand. [/story]\n"
        self.assertEqual(len(repeats.crowded_figures(HEAD + "@@ 40 | rest cat-cow 1 | Rest\n" + figures)), 1)

    def test_a_block_skeleton_of_counted_sets_is_named(self):
        """Its sets say reps in the header, not [reps], and a rest's story place isn't a piece in the work."""
        story = "[story] [/story]\n"
        sets = "".join(f"@@ 30 | rest cat-cow {n} | Rest\n{story}\n@@ 30 | work cat-cow {n} reps=10 | Cat-cow\n\n"
                       for n in (1, 2, 3))
        self.assertEqual(len(repeats.story_balance(HEAD + sets, 0.5, 2)), 1)
        timed = sets.replace(" reps=10 | Cat-cow\n", f" | Cat-cow\n{story}")
        self.assertEqual(repeats.story_balance(HEAD + timed, 0.5, 2), [])


if __name__ == "__main__":
    unittest.main()
