"""Checks the engine holds on a written script: "heavy" under a limit, the opening's side and AI line, the menu
check's reading of ordinary speech, a set's [reps N] timing, and a time said in words."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import build  # noqa: E402
import catalog  # noqa: E402
import draft  # noqa: E402
import menu  # noqa: E402
import tts_build  # noqa: E402

CAT = catalog.load()
KNEE = {"request": {"limits": ["knee=delicate:left"]}}
PRESS = {"single-arm-floor-press": {"id": "single-arm-floor-press", "side": "left"}}   # the healthy side's press


def segs(text):
    return draft.parse("movements: farmer carry\n" + text)


class HeavyUnderALimit(unittest.TestCase):
    def test_heavy_beside_a_movement_that_loads_a_limited_area_is_found(self):
        found = menu.load_problems(CAT, KNEE, segs("@@ 60 | Carry\nPick up a heavy pair for the farmer carry, and walk.\n"))
        self.assertEqual(len(found), 1)
        self.assertIn('"heavy" with farmer carry, which loads today\'s limited knee', found[0])
        self.assertTrue(menu.load_problems(CAT, KNEE, segs("@@ 60 | Carries\nTwo heavy suitcase carries now.\n")))
        two = segs("@@ 45 | Rest\nPick up one heavy dumbbell in your right hand.\n\n"
                   "@@ 60 | Set one\nSuitcase carry, walk tall, short steps.\n")   # set up in the rest before
        found = menu.load_problems(CAT, KNEE, two)
        self.assertEqual(len(found), 1)
        self.assertIn('segment "Rest"', found[0])
        after = segs("@@ 60 | Set one\nSuitcase carry, walk tall.\n\n@@ 60 | Carry set 2\nHold that heavy bell steady.\n")
        self.assertIn('segment "Carry set 2"', menu.load_problems(CAT, KNEE, after)[0])
        for text, mid in (("farmer carries", "farmer-carry"), ("suitcase carries", "suitcase-carry"),
                          ("push-ups", "push-up"), ("goblet squats", "goblet-squat")):
            self.assertEqual([m for m, _, _ in menu.mentions(CAT, text)], [mid], text)
        text = "@@ 60 | Press\nA heavy bell for the half-kneeling kettlebell press.\n"
        both = {"request": {"limits": ["shoulder=delicate:both"]},
                "movements": [{"id": "half-kneeling-kettlebell-press"}]}
        self.assertTrue(menu.load_problems(CAT, both, segs(text)))

    def test_light_words_a_story_no_limit_or_the_healthy_side_pass(self):
        for text in ("@@ 60 | Carry\nNothing too heavy on the farmer carry today, light pair.\n",
                     "@@ 60 | Carry\nA light pair for the farmer carry.\n[story] She lifted heavy at the farmer carry "
                     "worlds. [/story]\n"):
            self.assertEqual(menu.load_problems(CAT, KNEE, segs(text)), [], text)
        self.assertEqual(menu.load_problems(CAT, {"request": {}}, segs("@@ 60 | C\nA heavy farmer carry.\n")), [])
        right = {"request": {"limits": ["shoulder=delicate:right"]},
                 "movements": [{"id": "half-kneeling-kettlebell-press", "side": "left"}]}
        text = "@@ 60 | Press\nA heavy bell for the half-kneeling kettlebell press.\n"
        self.assertEqual(menu.load_problems(CAT, right, segs(text)), [])   # the left arm works; the right rests


class TheOpeningNamesTheSide(unittest.TestCase):
    """Under a one-sided limit, the opening names the sore side with its body part, never the other side's care."""

    def test_the_openings_side(self):
        """Each row: the limits, the welcome's words, and what the refusal says (None: it passes)."""
        both = {"request": {"limits": ["knee=delicate:left", "shoulder=off-limits:right"]}}
        rows = (
            (KNEE, "The right side stays light today, and no jumping.",
             "ties today's care to the right side, but the limit is the left knee"),
            (KNEE, "Your knee stays light today.", "never names the left knee"),
            (KNEE, "[pause 2s]\n\n@@ 40 | Set", None),   # a skeleton's empty opening waits for its words
            (KNEE, "Your left knee stays light today, and the right leg does the lunges, two left in the tank.", None),
            (KNEE, "Easy on the knee on the left today. Right side lateral lunges only.", None),
            (KNEE, "Your left-side knee stays light. [story] The right back was sore all season. [/story]", None),
            ({"request": {}}, "Twenty minutes, let's go.", None),
            ({"request": {"limits": ["knee=delicate:both"]}}, "Twenty minutes, let's go.", None),
            (both, "Your left knee stays light today, only as deep as is comfortable. Your right arm rests today, "
                   "nothing pushing or pulling on it.", None),
            (both, "Your left knee stays light today. Keep the left arm easy today.",
             '"Keep the left arm easy today" ties today\'s care to the left side'),
        )
        for limits, text, refused in rows:
            with self.subTest(text=text):
                found = menu.opening_problems(limits, segs(f"@@ 60 | Welcome\n{text}\n"))
                if refused is None:
                    self.assertEqual(found, [])
                else:
                    self.assertEqual(len(found), 1, found)
                    self.assertIn(refused, found[0])
        found = menu.opening_problems(KNEE, segs("@@ 60 | Welcome\nThe right side stays light today.\n"))
        self.assertIn('"Your left knee stays light today', found[0])   # the brief's own line, to put back

    def test_the_healthy_sides_set_may_name_the_resting_side_only_to_spare_it(self):
        # the brief's own opening line names the sore side; the welcome naming the left-arm press may still say it
        ok = ("Your right arm rests today, nothing pushing, pulling or leaning on it. "
              "Today it's the left single-arm floor press, left side only.")
        self.assertEqual(menu.side_problems(CAT, PRESS, ok), [])
        own = "Your right arm sits out. Today it's the left single-arm floor press, left side only."
        self.assertTrue(menu.side_problems(CAT, PRESS, own))   # the writer's own wording still fails safe
        # an off-limits area's stop signs go at the first working set, often the healthy side's movement
        for line in ("Stop that movement on any pain in the right shoulder.",
                     "Stop for today on pain in that shoulder that's still worse than when you started after a short rest."):
            self.assertEqual(menu.side_problems(CAT, PRESS, f"Left single-arm floor press, left side only. {line}"),
                             [], line)
        turn = "Left single-arm floor press. Any pain in the right shoulder, then switch to it."
        self.assertTrue(menu.side_problems(CAT, PRESS, turn))

    def test_the_resting_sides_care_warns_and_a_turn_to_it_stops(self):
        for line in ("Down to the floor without loading that right arm.", "The other arm rests limp.",
                     "Notice how that left knee and right shoulder feel.", "Keep your right arm totally relaxed.",
                     "Done, protecting your left knee and keeping off that right shoulder."):
            stops, warns = menu.side_issues(CAT, PRESS, f"Left single-arm floor press, ten. {line}")
            self.assertEqual(stops, [], line)
            self.assertTrue(warns, line)
        for turn in ("Left single-arm floor press, ten. Then the right.", "Left single-arm floor press, ten each side.",
                     "Left single-arm floor press. Now switch arms.", "Left single-arm floor press with both arms."):
            self.assertTrue(menu.side_issues(CAT, PRESS, turn)[0], turn)
        for line in ("If it felt smooth, hold steady right there.", "Pin both shoulder blades to the floor.",
                     "All right, right now we press."):   # idioms and setup cues are no side
            self.assertEqual(menu.side_issues(CAT, PRESS, f"Left single-arm floor press, ten. {line}"), ([], []), line)

    def test_heavy_and_the_other_sides_care_are_warnings_in_the_build(self):
        menu_ = {"request": {"limits": ["knee=delicate:left"]}, "seconds": 120,
                 "movements": [{"id": "farmer-carry"}]}
        text = ("movements: farmer carry\n@@ 60 | Welcome\nMade by AI, so your body has the final say. Your left knee "
                "stays easy.\n@@ 60 | Carry\nPick up a heavy pair for the farmer carry, and walk.\n")
        issues, warnings = menu.check(CAT, menu_, text, draft.parse(text))
        self.assertEqual(issues, [])
        self.assertTrue(any("heavy" in w for w in warnings))
        text = "@@ 60 | Welcome\nYour left knee stays light today. Keep the right side easy too.\n"
        stops, warns = menu.opening_issues(KNEE, segs(text))
        self.assertEqual(stops, [])
        self.assertTrue(warns)

    def test_the_opening_says_its_made_by_ai(self):
        two = "@@ 60 | Welcome\n{}\n@@ 60 | Set\nTen reps.\n"
        self.assertTrue(menu.ai_problems(segs(two.format("Twenty minutes, let's go."))))
        self.assertTrue(menu.ai_problems(segs(two.format("Plan A is the push-up. I like it. PAIN means stop."))))
        for said in ("This was put together by AI, so you have the final say.", "Written by artificial intelligence.",
                     "This workout was put together by an A I, not a trainer.", "Made by A.I., as always.",
                     "An A. I. wrote this one."):   # spelled out for the voice, as a host writes it
            self.assertEqual(menu.ai_problems(segs(two.format(said))), [], said)
        self.assertEqual(menu.ai_problems(segs(two.format("[pause 2s]"))), [])          # a skeleton's empty welcome
        self.assertEqual(menu.ai_problems(segs("@@ 60 | Work\nTen reps.\n")), [])       # a fragment has no opening


class OrdinarySpeech(unittest.TestCase):
    """The menu check reads a name, not every phrase that shares its words (eval round 3, 2026-11-02)."""

    def test_a_name_used_as_a_verb_is_no_movement_and_not_using_one_is_a_negation(self):
        def said(text):
            return [(mid, menu.negated(before)) for mid, _, before in menu.mentions(CAT, text)]
        self.assertEqual(said("Holding the weight at your chest presses on the ribs, so keep it high."), [])
        self.assertEqual(said("Ten chest presses on the bench."), [("machine-chest-press", False)])
        self.assertEqual(said("Do ten chest presses."), [("machine-chest-press", False)])
        self.assertEqual(said("We are not using the goblet squat today."), [("goblet-squat", True)])
        self.assertEqual(said("Do not stop your goblet squats."), [("goblet-squat", False)])


class Reps(unittest.TestCase):
    """[reps N]: a set's reps timed against the movement, so its words fit its seconds."""
    V = {"name": "x", "key": "x", "engine": "chatterbox", "model": "m"}

    def lint(self, text, timer="catalog"):
        timer = build.rep_timer(CAT) if timer == "catalog" else timer
        with mock.patch("voices.pace", return_value=(14.0, True)):
            return tts_build.lint(draft.parse("movements: goblet squat\n" + text), self.V, rep_timer=timer)

    def issues(self, text, timer="catalog"):
        return " ".join(i for r in self.lint(text, timer).rows for i in r.clip_issues)

    def test_the_marker_is_silent_and_times_the_set(self):
        seg = draft.parse("@@ 40 | Goblet squat\nTen reps. [count 3 go] [reps 10] Sit down slow.\n")[0]
        self.assertEqual([t for para in draft.plan(seg) for t, _ in para if "reps 10" in t], [])
        self.assertEqual(tts_build.lint_line(1, "[count 3 go] [reps 10] Sit down slow."), [])
        self.assertEqual(tts_build.word_count(seg["lines"]), 5)
        cues = ("Sit down slow between your heels. [hold 3s] Drive up through the whole foot. [hold 3s] Keep the chest "
                "proud and the elbows in. [hold 3s] Breathe out as you stand. [hold 3s] Last two, smooth, and set it down.")
        self.assertEqual(self.issues(f"@@ 45 | Goblet squat\nGoblet squat, ten reps. [count 3 go] [reps 10] {cues}\n"), "")
        self.assertRegex(self.issues("@@ 45 | Goblet squat\nGoblet squat, ten reps. [count 3 go] [reps 10] Down slow, "
                                     "and up.\n"), r"10 reps of goblet squat take about \d+ s .* add about \d+ s")
        self.assertRegex(self.issues("@@ 90 | Goblet squat\nGoblet squat. [count 3 go] [reps 4] " + cues + " " + cues
                                     + "\n"), r"cut about \d+ s")
        plain = self.lint("@@ 45 | Goblet squat\n[count 3 go]\n").rows[0].guide
        skeleton = self.lint("@@ 45 | Goblet squat\n[count 3 go] [reps 10]\n").rows[0].guide
        self.assertLess(skeleton, plain - 20)   # ten reps' quiet isn't talk

    def test_what_cant_be_timed_or_has_no_go_is_named(self):
        """Each row: a segment, and the words its refusal holds."""
        rows = (("@@ 40 | Goblet squat\n[count 3 go] [reps ten] Down slow. [hold 3s] Up.\n", "write [reps N]"),
                ("@@ 40 | Forearm plank\nForearm plank. [count 3 go] [reps 10] Brace. [hold 3s] Breathe.\n",
                 "timed, not counted"),
                ("@@ 40 | Goblet squat\n[count 3 go] [reps 10] Down slow. [hold] Up.\n", "a bare [hold] after [reps 10]"),
                ("@@ 40 | Goblet squat\n[reps 8] [count 3 go]\n", "comes before the set's go"),
                ("@@ 10 | Warm-up\nGoblet squats first. [count 3 go]\n\n@@ 40 | Goblet squat\n[reps 8]\n",
                 "has no go before it in this segment"))
        for text, words in rows:
            with self.subTest(words=words):
                self.assertIn(words, self.issues(text))
        self.assertIn("no go", self.issues("@@ 40 | Goblet squat\n[reps 8]\n", timer=None))   # a skeleton too
        for fine in ("[count 3 go] [reps 8]", "[cue go] [reps 8]", "Ready, and go. [reps 8]",
                     "[count 3 go] [reps 8] [hold 3s] Switch sides. [reps 8]"):
            self.assertNotIn("go before", self.issues(f"@@ 60 | Goblet squat\n{fine}\n"), fine)


class TimeChecks(unittest.TestCase):
    """A time the coach says in words ("fifteen seconds left") is true where the render lays it (2026-11-22: "twenty-two
    down", "fifteen left" and "ten left" came seconds apart)."""
    V = {"name": "x", "key": "x", "engine": "chatterbox", "model": "m"}

    def issues(self, body, seconds=60):
        with mock.patch("voices.pace", return_value=(14.5, True)):
            report = tts_build.lint(draft.parse(f"@@ {seconds} | Plank\n{body}\n"), self.V, headroom=False)
        return [i for r in report.rows for i in r.soft if "takes the coach's word" in i]

    def test_time_checks_bunched_together_are_found(self):
        bunched = ("Plank, forty seconds, hips level. [count 3 go]\nBreathe, long and slow. [hold]\n"
                   "Twenty-two seconds down. Fifteen seconds left. Ten seconds left, stay tall. [cue rest]")
        self.assertEqual(len(self.issues(bunched, 45)), 3)

    def test_time_checks_where_they_are_true_pass(self):
        placed = ("Plank, forty seconds, hips level. [count 3 go]\nBreathe, long and slow. [hold 5s]\n"
                  "Squeeze the glutes and keep the ribs down. [hold 5s]\nHalfway, keep breathing. [hold 5s]\n"
                  "Long through the heels, stay with it. [hold]\nTen seconds left. [hold 4s] [count 5 rest]")
        self.assertEqual(self.issues(placed, 50), [])

    def test_a_storys_clock_is_the_storys(self):
        told = ("Plank, forty seconds. [count 3 go]\n[story] Ten seconds left in the final, and she shot from the "
                "halfway line. Twenty seconds down and it went in. [/story]\n[hold]\nStay with it. "
                "[hold 4s] [count 5 rest]")
        self.assertEqual(self.issues(told, 50), [])


class Retimed(unittest.TestCase):
    """build --retime rewrites a draft before the lint reads it (tools/retime.py). What it may never do: change a
    word of a story, a cue, a count or a side, or hand back a draft the lint likes less."""
    V = {"name": "x", "key": "x", "engine": "chatterbox", "model": "m"}
    STORY = "[story] Ten seconds left in the final, and she shot from the halfway line. [/story]"
    DRAFT = ("movements: side plank\n@@ 60 | Side plank\nSide plank, twenty seconds a side, left side first. [count 3 go]\n\n"
             f"{STORY}\n\nHalfway there. Ten seconds left, then switch to the right side. Long through the heels. "
             "[cue switch]\n\nStack the hips and breathe. Twenty seconds down. Stay tall through the crown of the head. "
             "[hold 4s] [count 5 rest]\n\n@@ 45 | Plank\nPlank, forty seconds, hips level. [count 3 go]\n"
             "Breathe, long and slow. [hold]\nTwenty-two seconds down. Fifteen seconds left. Ten seconds left, and "
             "rest. [cue rest]\n")

    def lint(self, segments):
        with mock.patch("voices.pace", return_value=(14.5, True)):
            return tts_build.lint(segments, self.V, headroom=False)

    def retimed(self, text):
        import retime
        return retime.retime(text, self.lint)

    def test_a_story_a_cue_and_a_side_are_never_taken_out(self):
        new, tally = self.retimed(self.DRAFT)
        self.assertTrue(tally["taken_out"])
        self.assertIn(self.STORY, new)   # a story's own clock is the story's: not a word of it
        for kept in ("switch to the right side", "left side first", "and rest."):   # the time said went, not the cue
            self.assertIn(kept.lower(), new.lower(), kept)
        def marks(text):   # every count and cue, in order (a fixed hold is what the step may add)
            return [m.group(0) for m in draft.MARK_RE.finditer(text) if "hold" not in m.group(0).lower()]
        self.assertEqual(marks(new), marks(self.DRAFT))
        self.assertEqual(draft.declared(new), draft.declared(self.DRAFT))
        self.assertEqual([(s["seconds"], s["label"]) for s in draft.parse(new)],
                         [(s["seconds"], s["label"]) for s in draft.parse(self.DRAFT)])

    def test_each_sides_own_time_check_is_retimed(self):
        """A set done a side at a time says "ten seconds left" once a side: each is made true or taken out on its
        own (both were left before, 2026-12-17), and a side named in such a sentence is kept."""
        said = "Keep the hips stacked, breathe out slowly, and reach long through the top arm."
        text = ("movements: side plank\n@@ 48 | Side plank, thirty seconds a side\nSide plank on the left side. "
                f"[count 3 go]\n\n{said} {said}\n\nTen seconds left on this side.\n\n[cue switch]\n\n"
                f"Now the right side. {said} {said}\n\nTen seconds left on the right side.\n\n[count 3 rest]\n")
        was = self.lint(draft.parse(text))
        self.assertTrue(was.rows[0].times)   # said twice in the same words, and one of them untrue
        new, _ = self.retimed(text)
        self.assertEqual(self.lint(draft.parse(new)).rows[0].times, [])
        self.assertIn("on the right side", new)   # a side named is never taken out
        import retime
        self.assertEqual(retime._without("Ten seconds left on this side. ", "Ten seconds left"), "")
        self.assertIsNone(retime._without("Ten seconds left on the right side. ", "Ten seconds left"))

    def test_never_a_draft_the_lint_likes_less(self):
        clean = ("@@ 50 | Plank\nPlank, forty seconds, hips level. [count 3 go]\nBreathe, long and slow. [hold 5s]\n"
                 "Squeeze the glutes and keep the ribs down. [hold 5s]\nHalfway, keep breathing. [hold 5s]\n"
                 "Long through the heels, stay with it. [hold 5s]\nTen seconds left. [hold 4s] [count 5 rest]\n")
        skeleton = "@@ 50 | Plank\n[count 3 go] [hold] [count 5 rest]\n"
        for text in (self.DRAFT, clean, skeleton, self.DRAFT.replace("Halfway there. ", "Halfway there, ")):
            with self.subTest(text=text[:40]):
                new, _ = self.retimed(text)
                was, now = self.lint(draft.parse(text)), self.lint(draft.parse(new))
                self.assertLessEqual(now.problems, was.problems)
                self.assertLessEqual(sum(len(r.times) for r in now.rows), sum(len(r.times) for r in was.rows))
                for a, b in zip(was.rows, now.rows):   # by segment: no new issue of another kind anywhere
                    self.assertLessEqual(len(b.clip_issues) + len(b.soft) - len(b.times) + len(b.line_issues),
                                         len(a.clip_issues) + len(a.soft) - len(a.times) + len(a.line_issues))
        self.assertEqual(self.retimed(clean)[0], clean)   # nothing untrue: back as written, to the character
        self.assertEqual(self.retimed(skeleton)[0], skeleton)


class Sides(unittest.TestCase):
    """A timed set that switches gives both sides the same time (2026-11-30: a stretch told its whole story on the
    first side, which ran about three times the second)."""
    V = {"name": "x", "key": "x", "engine": "chatterbox", "model": "m"}
    STORY = ("[story] Before masks, goalies took the puck on bare skin, and one night a backhand caught a netminder "
             "across the nose. He went off bleeding and came back only once he could wear the shield he had made "
             "himself, and the coach who had banned masks gave in. [/story]")

    def issues(self, body, seconds=70):
        with mock.patch("voices.pace", return_value=(14.5, True)):
            report = tts_build.lint(draft.parse(f"@@ {seconds} | Hip flexor stretch, thirty seconds a side\n{body}\n"),
                                    self.V, headroom=False)
        return [i for r in report.rows for i in r.soft if "the sides run" in i]

    def test_a_story_on_one_side_only_is_found(self):
        uneven = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. {self.STORY}\n"
                  "[count 3 switch sides]\nOther knee down, squeeze that glute. [hold 4s] [count 3 rest]")
        self.assertEqual(len(self.issues(uneven)), 1)

    def test_uneven_sides_never_stop_the_build(self):
        """Uneven sides are a warning, never a stop: code evens what it can (--fill), and a build stopped for one sent
        the script back to be written again, paid, for what no listener would notice (2026-12-17)."""
        uneven = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. {self.STORY}\n"
                  "[count 3 switch sides]\nOther knee down, squeeze that glute. [hold 4s] [count 3 rest]")
        with mock.patch("voices.pace", return_value=(14.5, True)):
            report = tts_build.lint(draft.parse(f"@@ 70 | Hip flexor stretch, thirty seconds a side\n{uneven}\n"),
                                    self.V, headroom=False)
        self.assertTrue(report.rows[0].soft)
        self.assertFalse([i for i in report.rows[0].clip_issues if "the sides run" in i])
        self.assertEqual(report.problems, int(report.total_off) + len(report.rows[0].clip_issues)
                         + len(report.rows[0].line_issues))

    def test_a_story_told_half_on_each_side_passes(self):
        half, other = self.STORY.split(" He went off")
        even = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. {half} "
                "[/story]\n[count 3 switch sides]\nOther knee down, squeeze that glute. [story] He went off"
                f"{other}\n[count 3 rest]")
        self.assertEqual(self.issues(even), [])
        cued = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. {half} "
                "[/story]\n[count 3 switch sides]\nOther knee down, and go. [story] He went off"
                f"{other}\n[count 3 rest]")
        self.assertEqual(self.issues(cued), [])   # a go said right after the switch starts the second side

    def test_a_switch_said_in_words_is_held_the_same(self):
        """A switch said as a clause of its own ("and switch,", "Switch sides, and go.") is a switch: a story on
        one side only is found, as with [count 3 switch sides]."""
        for switch in ("Ease out of it, and switch, other knee down, squeeze that glute.",
                       "Switch sides, and go. Other knee down, squeeze that glute.",
                       "Switch sides. [count 3 go]\nOther knee down, squeeze that glute."):
            uneven = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. "
                      f"{self.STORY}\n{switch} [hold 4s] [count 3 rest]")
            self.assertEqual(len(self.issues(uneven)), 1, switch)
        half, other = self.STORY.split(" He went off")
        even = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. {half} "
                "[/story]\nEase out of it, and switch, other knee down, squeeze that glute. [story] He went off"
                f"{other}\n[count 3 rest]")
        self.assertEqual(self.issues(even), [])

    def test_what_isnt_a_switch_isnt_compared(self):
        """A switch in a story, "swap" and "the other side" (an alternating set says them every rep), and "switch
        to" a movement aren't the set's switch; nor is anything in a counted set, which its reps time."""
        for line in ("[story] He called for one particular switch, and the data came back. [/story]",
                     "Step in, arms down, and the other side.", "Brace, and swap.",
                     "Then switch to the left foot forward."):
            body = (f"Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. "
                    f"{self.STORY}\n{line} [hold 4s] [count 3 rest]")
            self.assertEqual(self.issues(body), [], line)
        told = ("Kneel on one knee, tall through the chest. [count 3 go]\nSqueeze the glute and breathe. [story] The "
                "referee waved it off, and stop, said the coach, get set, go. [/story]\n[hold 4s] [count 3 switch "
                f"sides]\nOther knee down. {self.STORY}\n[count 3 rest]")
        self.assertEqual(self.issues(told), [])   # the story's "and stop," and "go." are no cues: sides even
        counted = (f"Kneel on one knee. [count 3 go] [reps 10]\nSqueeze the glute. {self.STORY}\n"
                   "[count 3 switch sides]\nOther knee down. [hold 4s] [count 3 rest]")
        self.assertEqual(self.issues(counted), [])


if __name__ == "__main__":
    unittest.main()
