"""Checks for holes in the safety path: what the menu scan catches (jumping and sprint moves, one-word
aliases, negations), what an off-limits area rules out, and how health.md's [[limits]] rows, Avoid:
lines and injury prose are read. They run on the shipped catalog, with no models or network."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import catalog  # noqa: E402

# The shipped catalog only: a listener's private movements in me/ never change what the tests see.
catalog.paths.MY_MOVEMENTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "no-private-movements.toml")
import check  # noqa: E402
import cli  # noqa: E402
import context  # noqa: E402
import health as health_md  # noqa: E402
import logsession  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402
import helpers  # noqa: E402
import menu  # noqa: E402
import movements  # noqa: E402
import screen  # noqa: E402
import sessions  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = catalog.load()
GOALS = sessions.load().goals
LISTENER = os.path.join(ROOT, "tests", "fixtures", "listener")


def brief(home, *args):
    """./harmonicfitness brief over `home`, in this process: (exit code, stdout, stderr)."""
    import brief as brief_tool
    out, err = io.StringIO(), io.StringIO()
    with helpers.home(home), mock.patch("machine.facts", return_value={"local": "yes"}),             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.run(brief_tool.main, list(args))
    return code, out.getvalue(), err.getvalue()


def menu_for(*ids):
    return {"format": 2, "date": "2026-10-21", "request": {}, "seconds": 300,
            "movements": [{"id": i, "name": CAT.movements[i].name, "aliases": CAT.movements[i].aliases}
                          for i in ids]}


BLOCKS = False   # AsBlocks: every draft below is checked as a block draft instead
SETUPS = False   # AsSetups: and what follows a movement's first paragraph is the [setup] of its next set


def as_blocks(text, rec):
    """An ordinary draft as a block draft: a segment that names a movement on the menu `rec`, in its label or its words,
    is a work block of the first it names (on the one side it's allowed, if it's one), and any other is a rest."""
    sides = {e["id"]: e.get("side") for e in rec["movements"]}
    head, *segs = text.split("@@ ")
    if SETUPS:
        segs = [x for seg in segs for x in with_setups(seg)]
    out = [head.rstrip("\n"), "clock: blocks"]
    for seg in segs:
        marker, _, body = seg.partition("\n")
        seconds, _, label = marker.partition(" | ")
        named = [mid for mid, _, _ in menu.mentions(CAT, f"{label}. {body}") if mid in sides]
        if named:
            spec = f"work {named[0]} 1" + (f" {sides[named[0]]}" if sides.get(named[0]) else "")
        else:
            spec = "rest" if out[2:] else "work dead-bug 1"
        if body.startswith("[setup]"):
            done = next(line for line in reversed(out) if " | work " in line).split(" | ")[1].split()
            out += [f"@@ {seconds} | rest {done[1]} 1 | {label}\n{body}",
                    f"@@ 1 | {' '.join(done)} | Set\nSlow and steady."]
            continue
        out.append(f"@@ {seconds} | {spec} | {label}\n{body}")
    return "\n".join(out)


def with_setups(seg):
    """A segment cut after its first paragraph, the rest of it a setup (a story, which can't sit in one, stays put)."""
    marker, _, body = seg.partition("\n")
    seconds, _, label = marker.partition(" | ")
    first, *rest = [x for x in body.split("\n\n") if x.strip()]
    if menu.mentions(CAT, f"{label}. {first}"):
        if not rest or "[" in body:
            return [seg]
        return [f"{int(seconds) - 2} | {label}\n{first}\n", "1 | Rest\n[setup] " + "\n\n".join(rest).strip() + " [/setup]\n"]
    return [f"{int(seconds) - 1} | {label}\n[setup] {body.strip()} [/setup]\n"]


def checked(text, rec):
    """menu.check's (issues, warnings) for a draft against the menu `rec`, as blocks when BLOCKS."""
    if BLOCKS:
        text = as_blocks(text, rec)
    issues, warnings = menu.check(CAT, rec, text, draft.parse(text))
    if SETUPS:   # one segment is several here, so it has an opening, which these cases aren't about
        issues = [i for i in issues if "made by AI" not in i]
    return issues, warnings


class AsBlocks:
    """Mixed into a class of the tests below: the same cases, each draft a block draft."""

    def setUp(self):
        patched = mock.patch.object(sys.modules[__name__], "BLOCKS", True)
        patched.start()
        self.addCleanup(patched.stop)


class AsSetups(AsBlocks):
    """And the lines after a movement's first are the setup of its next set."""

    def setUp(self):
        super().setUp()
        patched = mock.patch.object(sys.modules[__name__], "SETUPS", True)
        patched.start()
        self.addCleanup(patched.stop)


def issues_for(line, *on_menu):
    """The menu check's issues for one spoken line, with only the dead bug declared."""
    return checked(f"movements: dead bug\n@@ 300 | Work\n{line}\n", menu_for("dead-bug", *on_menu))[0]


def knee_menu(level="delicate"):
    sel = catalog.select(CAT, set(CAT.presets["full-gym"]), "advanced",
                         [catalog.Limit("knee", "both", level, [], [], "")])
    return [m.id for m in sel.allowed + sel.healthy_side_only]


class JumpingMoves(unittest.TestCase):
    SAID = ("Twenty burpees, go.", "Now ten box jumps.", "Jump squats for thirty seconds.",
            "Five tuck jumps.", "Mountain climbers now.", "Skater hops, side to side.",
            "Jump lunges, keep going.", "Grab the jump rope.", "Skip rope for a minute.",
            "Two hill sprints.")

    def test_common_jumping_and_sprint_moves_are_caught_off_the_menu(self):
        for line in self.SAID:
            self.assertTrue(any("isn't on today's menu" in i for i in issues_for(line)), line)

    def test_they_are_never_on_a_delicate_knees_menu(self):
        offered = knee_menu()
        for line in self.SAID:
            found = menu.mentions(CAT, line)
            self.assertTrue(found, line)
            self.assertNotIn(found[0][0], offered, line)

    def test_the_catalog_stays_clean(self):
        self.assertEqual(catalog.problems(CAT), [])

    def test_a_hotel_room_leaves_out_jumping(self):
        code, out, err = brief(LISTENER, "--today", "2026-10-21", "--goal", "conditioning", "--minutes", "20",
                               "--preset", "hotel-room", "--level", "advanced")
        self.assertEqual(code, 0, err)
        section = out.split("## Safe menu", 1)[1].split("## Programming guide", 1)[0]
        ids = {line.split("(`", 1)[1].split("`", 1)[0] for line in section.splitlines() if line.startswith("- **")}
        self.assertTrue(ids, out[:500])
        self.assertFalse([i for i in ids if "impact" in CAT.movements[i].flags], ids)
        self.assertIn("impact", out.split("Also left out of the menu today", 1)[1].splitlines()[0])


class Negation(unittest.TestCase):
    def test_a_negated_skip_or_a_doing_like_is_an_instruction(self):
        for line in ("Don't skip the burpees, ten of them.", "Never skip your jumping jacks.",
                     "Do them like burpees, ten."):
            with self.subTest(line=line):
                self.assertTrue(issues_for(line))
        for line in ("Skip the burpees.", "It feels like burpees, but slower.", "Instead of burpees, ten dead bugs.",
                     "Dead bug, ten, just like a push-up.", "Dead bug, ten, think of it like a deadlift."):
            with self.subTest(line=line):
                self.assertEqual(issues_for(line), [])

    def test_a_story_instruction_needs_no_you(self):
        text = "movements: dead bug\n@@ 300 | Work\nDead bug, ten. [story] Drop and give me ten burpees. [/story]\n"
        self.assertTrue(menu.check(CAT, menu_for("dead-bug"), text, draft.parse(text))[0])

    """What the scan counts as naming a movement: a negation only just before the mention, one-word aliases;
    and what it reads past: true negations, everyday coaching words, the shipped drafts."""

    def test_named_movements_are_caught(self):
        for line, mid in (("No rest between jumping jacks.", None), ("Do not stop your high knees!", None),
                          ("Don't stop doing jumping jacks.", None), ("Not too fast on the high knees.", None),
                          ("Ten pushups.", "push-up"), ("Now the rdl.", "romanian-deadlift"),
                          ("Then a pulldown.", "lat-pulldown"), ("Ten kickbacks.", "seated-triceps-kickback"),
                          ("Start shadowboxing.", "shadow-boxing"), ("Jog for a minute.", "treadmill-run"),
                          ("Ten birddogs.", "bird-dog"), ("Five walkouts.", "inchworm")):
            with self.subTest(line):
                issues = issues_for(line)
                if mid is None:
                    self.assertTrue(any("isn't on today's menu" in i for i in issues), issues)
                else:
                    self.assertTrue(any(mid in i for i in issues), issues)

    def test_negations_and_coaching_words_pass(self):
        for line in ("No burpees today.", "We're not doing jumping jacks.", "No more high knees.",
                     "Skip the jump squats.", "Instead of burpees, a slow march.", "Rather than burpees, rest.",
                     "Without any jumping jacks today.", "It should feel like a brisk walk.",
                     "Today doesn't do burpees.", "We can't do jumping jacks in here.",   # as "does not", "cannot"
                     "Swing your arms, squat down, plank strong, then bridge up.", "Curl the toes, run the reps.",
                     "Press through your heels and row the arms back.", "Keep marching, take the stairs.",
                     "A windmill of the arms.", "Skiing season is coming."):
            with self.subTest(line):
                self.assertEqual(issues_for(line), [])
        for path, named in (("knowledge/smoke-test.draft.txt", {"arm-circles"}),
                            ("tests/fixtures/example.draft.txt", {"arm-circles", "seated-dumbbell-curl", "box-breathing"})):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                said = {mid for mid, _, _ in menu.mentions(CAT, menu.spoken_text(draft.parse(f.read())))}
            self.assertEqual(said, named, path)


class NegationAsBlocks(AsBlocks, Negation):
    pass


class OffLimitsIsAtLeastAsStrict(unittest.TestCase):
    def test_off_limits_rules_out_impact_and_fast_work(self):
        for area in ("neck", "wrist", "rib", "groin"):
            for level in ("delicate", "off-limits"):
                sel = catalog.select(CAT, set(CAT.presets["full-gym"]), "advanced",
                                     [catalog.Limit(area, "both", level, [], [], "")])
                offered = {m.id for m in sel.allowed + sel.healthy_side_only}
                for mid in ("jumping-jacks", "high-knees", "treadmill-run"):
                    self.assertNotIn(mid, offered, (area, level))
                    self.assertIn("impact", sel.left_out[mid])

    def test_off_limits_offers_nothing_delicate_does_not(self):
        for area in CAT.areas:
            menus = {}
            for level in catalog.LIMIT_LEVELS:
                sel = catalog.select(CAT, set(CAT.presets["full-gym"]), "advanced",
                                     [catalog.Limit(area, "both", level, [], [], "")])
                menus[level] = {m.id for m in sel.allowed + sel.healthy_side_only}
            self.assertLessEqual(menus["off-limits"], menus["delicate"], area)

    def test_meaning_says_so(self):
        self.assertIn("no impact work", catalog.meaning("neck", "off-limits"))


class TheRestingSideBearsNothing(unittest.TestCase):
    """Under a one-sided limit, the limited side neither bears the body nor holds the load (injury-playbook.md, How
    the filter applies limits): a movement done on the other side must not lie on the limited shoulder or hold the
    weight in both hands."""

    def offered(self, area, side, level):
        sel = catalog.select(CAT, set(CAT.presets["full-gym"]) | {"mini-band", "ankle-weights"}, "advanced",
                             [catalog.Limit(area, side, level, [], [], "")])
        return sel.allowed + sel.healthy_side_only, sel.healthy_side_only

    def test_nothing_lying_on_one_side_under_a_shoulder_limit(self):
        for side in ("left", "right"):
            for level in catalog.LIMIT_LEVELS:
                offered, _ = self.offered("shoulder", side, level)
                lying = [m.id for m in offered if m.position == "side-lying" or "lying-side" in m.flags]
                self.assertEqual(lying, [], (side, level))

    def test_nothing_held_in_both_hands_is_offered_on_the_healthy_side(self):
        for area in ("shoulder", "elbow", "wrist"):
            for side in ("left", "right"):
                _, healthy = self.offered(area, side, "off-limits")
                both = [m.id for m in healthy if "both hands" in (m.setup + " " + " ".join(m.cues)).lower()]
                self.assertEqual(both, [], (area, side))


def health(settings="", injuries="- None right now.", rules="- Rule: [what a doctor told you]"):
    path = os.path.join(tempfile.mkdtemp(), "health.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"+++\nschema = 6\n{settings}+++\n# Health\n\n## Active injuries and limitations\n{injuries}\n\n"
                f"## Clinician rules\n{rules}\n")
    return path


def screen_with(path):
    profile = context.Profile({"experience": "experienced"}, "")
    return screen.screen({"goal": "strength", "minutes": 30, "preset": "full-gym"}, CAT, GOALS, profile,
                         health_md.health(path))


def issues_in(path):
    with open(path, encoding="utf-8") as f:
        return [i for i in check._check_health(path, f.read()) if not i.note]


class LimitRows(unittest.TestCase):
    def test_a_misspelled_key_is_refused(self):
        path = health('[[limits]]\narea = "knee"\nlevel = "delicate"\nflag = ["impact"]\n')
        _, problem = health_md._limit_row(health_md.health(path).settings["limits"][0], CAT.areas, CAT.flags)
        self.assertIn("flag", problem or "")
        with self.assertRaises(screen.Unfit) as caught:
            screen_with(path)
        self.assertIn("flag", str(caught.exception))
        self.assertTrue(any("flag" in i.message for i in issues_in(path)))
        self.assertEqual(health_md.limits(health_md.health(path), CAT.areas, CAT.flags), [])
        good = health('[[limits]]\narea = "knee"\nlevel = "delicate"\nflags = ["impact"]\nnote = "x"\n'
                      'side = "left"\nrehab = []\n', injuries="- Left knee: invented.")
        self.assertEqual(issues_in(good), [])
        self.assertEqual(len(screen_with(good).limits), 1)


class AvoidLines(unittest.TestCase):
    def test_names_aliases_plurals_and_any_case_resolve(self):
        got = catalog.avoid_set(CAT, ["Impact", "overhead press", "Burpees", "goblet-squat", "spine flexion"])
        self.assertEqual(got, {"impact", "overhead-press", "burpee", "goblet-squat", "spine-flexion"})

    def test_an_unknown_word_stops_the_screen_and_the_cli(self):
        path = health(rules="- Avoid: wobbly-thing")
        with self.assertRaises(screen.Unfit) as caught:
            screen_with(path)
        self.assertIn("wobbly-thing", str(caught.exception))
        self.assertTrue(any("wobbly-thing" in i.message for i in issues_in(path)))
        with self.assertRaises(ValueError):
            movements.avoid_set(CAT, ["wobbly-thing"])

    def test_a_named_movement_is_ruled_out(self):
        scr = screen_with(health(rules="- Avoid: Overhead Press, Impact"))
        offered = {m.id for m in scr.sel.allowed + scr.sel.healthy_side_only}
        self.assertNotIn("overhead-press", offered)
        self.assertNotIn("jumping-jacks", offered)
        self.assertEqual(issues_in(health(rules="- Avoid: Overhead Press, Impact")), [])


class InjuryProse(unittest.TestCase):
    ROW = '[[limits]]\narea = "knee"\nside = "left"\nlevel = "delicate"\n'

    def test_more_injuries_than_rows_warns(self):
        path = health(self.ROW, injuries="- Left knee: invented.\n  - Programming: no jumping.\n- Right wrist: invented.")
        self.assertTrue(any("2 injuries" in w for w in screen_with(path).warnings), screen_with(path).warnings)
        self.assertTrue(any("2 injuries" in i.message for i in issues_in(path)))

    def test_one_row_each_or_unlisted_is_quiet(self):
        for injuries in ("- Left knee: invented.\n  - Programming: no jumping.\n  - Cleared: not yet.",
                         "- Left knee: invented.\n- Unlisted: invented jaw soreness.", "- None right now."):
            path = health(self.ROW, injuries=injuries)
            self.assertFalse(any("injur" in w for w in screen_with(path).warnings), injuries)
            self.assertEqual(issues_in(path), [], injuries)


class MenuTampering(unittest.TestCase):
    """The build's gate re-runs the safety screen from the menu's request against the current health.md and
    profile, so a movement added to menu.json by hand is refused; a malformed menu is an issue, never a
    traceback; and a missing health.md is named as such."""
    TEXT = "movements: dead bug\n@@ 300 | Work\nYour left wrist stays light today. The dead bug now.\n"
    TODAY = "2026-10-21"

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = os.path.join(cls.tmp.name, "me")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "listener"), cls.home)
        cls.draft = os.path.join(cls.home, "workouts", "x", "x.draft.txt")
        os.makedirs(os.path.dirname(cls.draft))
        with open(cls.draft, "w", encoding="utf-8") as f:
            f.write(cls.TEXT)
        code, _, err = brief(cls.home, "--today", cls.TODAY, "--goal", "general", "--minutes", "5", "--kit", "home",
                             "--save", cls.draft)
        assert code == 0, err
        with open(draft.menu_path(cls.draft), encoding="utf-8") as f:
            cls.saved = json.load(f)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        ctx = helpers.home(self.home)
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)
        self.addCleanup(menu.write, draft.menu_path(self.draft), self.saved)

    def gate(self, data):
        if isinstance(data, str):
            with open(draft.menu_path(self.draft), "w", encoding="utf-8") as f:
                f.write(data)
        else:
            menu.write(draft.menu_path(self.draft), data)
        return menu.gate(CAT, self.draft, self.TEXT, draft.parse(self.TEXT), today=self.TODAY)

    def edited(self, **changes):
        return dict(json.loads(json.dumps(self.saved)), **changes)

    def test_the_brief_menu_passes_and_so_does_one_with_a_movement_removed(self):
        self.assertEqual(self.gate(self.saved), ([], []))
        fewer = self.edited(movements=[e for e in self.saved["movements"] if e["id"] != "box-breathing"])
        self.assertEqual(self.gate(fewer), ([], []))

    def test_a_health_md_waiting_after_a_sync_stops_the_build_and_the_brief(self):
        """Changed on this computer and on the web app: a limit may be missing here, so nothing is planned or built."""
        import syncrules
        marker = os.path.join(self.home, syncrules.HEALTH_CONFLICT)
        os.makedirs(os.path.dirname(marker), exist_ok=True)
        with open(marker, "w", encoding="utf-8") as f:
            f.write('{"version": 3, "aside": "web/conflicts/x/health.md"}')
        self.addCleanup(os.remove, marker)
        issues, _ = self.gate(self.saved)
        self.assertTrue(any("health.md changed" in i for i in issues), issues)
        code, _, err = brief(self.home, "--today", self.TODAY, "--goal", "general", "--minutes", "5", "--kit", "home")
        self.assertEqual(code, 1)
        self.assertIn("health.md changed", err)

    def test_malformed_menus_are_issues_not_tracebacks(self):
        for bad in (json.dumps([1, 2]),
                    json.dumps(self.edited(movements=[{"name": "dead bug"}, 7])),
                    json.dumps(self.edited(seconds="300", date="yesterday", request=[])),
                    json.dumps(self.edited(movements={"dead-bug": {}}))):
            issues, _ = self.gate(bad)
            self.assertTrue(issues, bad)
            self.assertTrue(all("brief" in i for i in issues), issues)
        self.assertEqual(menu.validate(self.saved), [])
        found = menu.validate(self.edited(seconds=0, movements=[{"id": "dead-bug", "side": 1}]))
        self.assertEqual(len(found), 2, found)
        old = self.edited()
        del old["format"]
        issues, _ = self.gate(old)
        self.assertTrue(any("format" in i and "brief ... --save" in i for i in issues), issues)

    def test_a_movement_added_by_hand_is_refused_and_a_request_never_loosens_health(self):
        on = {e["id"] for e in self.saved["movements"]}
        self.assertNotIn("push-up", on)   # the listener dislikes it
        added = self.edited(movements=self.saved["movements"] + [{"id": "push-up", "name": "Push-up", "aliases": []}])
        issues, _ = self.gate(added)
        self.assertTrue(any("push-up" in i and "screen doesn't allow" in i for i in issues), issues)
        # the request's own limit, kept in the menu, still applies: a knee limit rules out a knee movement
        tight = self.edited()
        tight["request"]["limits"] = tight["request"].get("limits", []) + ["knee=off-limits:both"]
        issues, _ = self.gate(tight)
        self.assertTrue(any("screen doesn't allow" in i for i in issues), issues)
        # dropping health.md's own limit from the request changes nothing: the file is read again
        loose = self.edited()
        loose["request"].pop("limits", None)
        loose["movements"] = loose["movements"] + [{"id": "push-up", "name": "Push-up", "aliases": []}]
        self.assertTrue(any("push-up" in i for i in self.gate(loose)[0]))

    def test_a_healthy_side_only_movement_needs_its_side(self):
        sided = [e for e in self.saved["movements"] if "side" in e]
        if not sided:
            self.skipTest("no healthy-side-only movement on this menu")
        moves = [dict(e) for e in self.saved["movements"]]
        for e in moves:
            if e["id"] == sided[0]["id"]:
                del e["side"]
        issues, _ = self.gate(self.edited(movements=moves))
        self.assertTrue(any(sided[0]["id"] in i and "side" in i for i in issues), issues)

    def test_a_missing_health_file_is_named_and_the_brief_refuses(self):
        health = os.path.join(self.home, "health.md")
        moved = health + ".away"
        os.rename(health, moved)
        self.addCleanup(os.rename, moved, health)
        issues, _ = self.gate(self.saved)
        self.assertTrue(any("no health.md" in i and "setup" in i for i in issues), issues)
        self.assertFalse(any("predates" in i for i in issues), issues)
        target = os.path.join(self.home, "workouts", "y", "y.draft.txt")
        code, out, err = brief(self.home, "--today", self.TODAY, "--goal", "general", "--minutes", "5", "--kit", "home",
                               "--save", target)
        self.assertEqual(code, 1, out + err)
        self.assertIn("setup", err)
        self.assertFalse(os.path.exists(draft.menu_path(target)))

    def test_log_session_refuses_a_malformed_menu(self):
        menu.write(draft.menu_path(self.draft), self.edited(movements="dead-bug"))
        with self.assertRaises(errors.LogRefused) as e:
            logsession.from_draft(self.draft)
        self.assertIn("movements", str(e.exception))


def one_sided_menu(side="right"):
    """A menu with the single-leg glute bridge allowed on one side only, and the dead bug on both."""
    rec = menu_for("dead-bug")
    m = CAT.movements["single-leg-glute-bridge"]
    rec["movements"].append({"id": m.id, "name": m.name, "aliases": m.aliases, "side": side})
    return rec


def bridge_issues(*lines, declared="single-leg glute bridge"):
    """The menu check's issues for one segment of spoken lines, the one-sided bridge declared."""
    return checked(f"movements: {declared}\n@@ 300 | Work\n" + "\n\n".join(lines) + "\n", one_sided_menu())[0]


class OneSideOnly(unittest.TestCase):
    def test_the_other_side_in_any_words_is_refused(self):
        bridge = "Right single-leg glute bridge"
        only = ("right side only",)
        rows = [([f"{bridge}, ten each side."], ("each side", "right side only")),
                ([f"{bridge}, ten.", "Now switch to the other leg."], only),
                (["Left single-leg glute bridge, ten."], ("left side",)),
                (["Ten single-leg glute bridges on both legs."], ()),
                (["Single-leg glute bridges, alternating."], ()),
                ([f"{bridge}, ten.", "No single-leg glute bridge on the left side."], ()),   # a negation excuses no side
                ([f"{bridge}: ten each side."], only), ([f"{bridge} (ten each side)."], only),
                ([f"{bridge}. Ten each side."], only), ([f"{bridge}, ten. Count reps on each side."], only),
                ([f"{bridge}, ten. Then the left."], only), ([f"{bridge}, ten.", "Now left leg."], only),
                ([f"{bridge}, ten. Left leg next."], only), ([f"{bridge}, ten. On to the left."], only),
                ([f"{bridge}, ten. Then do the same on your left."], only), ([f"{bridge}, ten.", "Then alternate."], only)]
        rows += [([f"{bridge}, ten.", later], only) for later in (
            "Then the other side.", "Swap sides.", "Repeat on the other one.", "Other leg now.",
            "Repeat with the left leg.", "Then ten on the left.", "Ten more on the left.",
            "Same again on the left.", "Do the left leg too.", "Left now.", "Next, left.", "Change legs.",
            "Change sides.", "Swap legs.", "Now the other one.", "Twenty total, ten a side.",
            "Switch arms.", "Ten per side.", "Then the other.", "Now the second leg.", "Trade legs.",
            "Change over.", "Flip around.", "Turn around.", "Mirror it.", "Ten apiece.", "Ten with each.",
            "Now do the opposite.", "Ten a side.", "Do 10 a side.")]
        for lines, words in rows:
            with self.subTest(lines=lines):
                issues = bridge_issues(*lines)
                self.assertTrue(issues)
                if words:
                    self.assertTrue(any(all(w in i for w in words) for i in issues), issues)

    def test_the_side_check_directly(self):
        for side in ("right", "healthy"):
            on_menu = {e["id"]: e for e in one_sided_menu(side)["movements"]}
            first = f"{'Right' if side == 'right' else 'Healthy side'} single-leg glute bridge, ten."
            for later in ("Now the injured leg.", "Now the sore side.", "Then the bad leg.", "Now the weaker side.",
                          "Now the non-working leg.", "Then the painful knee."):
                with self.subTest(side=side, later=later):
                    self.assertTrue(menu.side_problems(CAT, on_menu, f"{first} {later}"), later)
        on_menu = {e["id"]: e for e in one_sided_menu()["movements"]}
        self.assertEqual(menu.side_problems(CAT, on_menu, "Right single-leg glute bridge, ten."), [])
        self.assertEqual(menu.side_problems(CAT, on_menu, "Dead bug, ten each side."), [])
        self.assertTrue(menu.side_problems(CAT, on_menu, "Right single-leg glute bridge, ten each side."))
        self.assertIn("switch", menu.BOTH_SIDES)
        self.assertEqual(menu.SIDES, ("left", "right", "both", "healthy"))
        name = "single-leg glute bridge"
        self.assertIsNone(menu.name_side_problem(f"right {name}", "right"))
        self.assertIn("left", menu.name_side_problem(f"left {name}", "right"))
        self.assertIn("right side only", menu.name_side_problem(name, "right"))

    def test_ordinary_words_and_the_shipped_limit_cues_pass(self):
        self.assertEqual(bridge_issues("Right single-leg glute bridge, ten."), [])
        on_menu = {e["id"]: e for e in one_sided_menu()["movements"]}
        for later in ("Repeat for three sets.", "Hold a side plank for ten.", "Rest, then repeat."):
            with self.subTest(later=later):
                self.assertEqual(menu.side_problems(CAT, on_menu, f"Right single-leg glute bridge, ten. {later}"), [])
        # the brief fills {side} with the limit's side: the one the menu doesn't allow, or injured / sore
        for area, levels in CAT.limit_cues.items():
            for level, lines in levels.items():
                for line in lines:
                    for side in ("left", "injured", "sore"):
                        said = line.replace("{side}", side)
                        with self.subTest(area=area, level=level, side=side):
                            self.assertEqual(bridge_issues("Right single-leg glute bridge, ten.", said), [], said)

    def test_one_issue_per_movement_and_other_segments_are_free(self):
        text = ("movements: single-leg glute bridge, dead bug\n@@ 150 | Bridge\n"
                "Right single-leg glute bridge, ten each side. Then both legs.\n"
                "@@ 150 | Core\nDead bug, ten each side. Switch sides.\n")
        issues = checked(text, one_sided_menu())[0]
        self.assertEqual(len([i for i in issues if "single-leg glute bridge" in i]), 1, issues)
        self.assertFalse(any("dead bug" in i.lower() for i in issues), issues)


def segments_issues(*segments):
    """The side issues (stops) and warnings for a draft of (label, text) segments, the one-sided bridge declared."""
    text = "movements: single-leg glute bridge\n" + "".join(f"@@ 150 | {label}\n{body}\n\n" for label, body in segments)
    issues, warnings = checked(text, one_sided_menu())
    return [i for i in issues if "made by AI" not in i and "add up to" not in i], warnings


class OneSideBeyondTheName(unittest.TestCase):
    """The ways round the side check a review found (0.99.0): each sends the listener to the limited side."""
    BRIDGE = "Right single-leg glute bridge, ten."

    def test_a_segment_named_only_in_its_label_is_checked(self):
        stops, _ = segments_issues(("Right single-leg glute bridge",
                                    "Right foot planted, drive up into the bridge, ten reps. Now switch to the left leg "
                                    "and ten more."))
        self.assertTrue(stops)

    def test_the_movement_carries_into_the_segments_after_it(self):
        for later in ("Same again, now on the left, ten.", "Ten more on that other leg.", "Now switch legs."):
            with self.subTest(later=later):
                self.assertTrue(segments_issues(("Bridge", self.BRIDGE), ("Second side", later))[0])
        # until another movement is named: a dead bug's sides are its own
        self.assertEqual(segments_issues(("Bridge", self.BRIDGE), ("Core", "Dead bug, ten each side."))[0], [])

    def test_a_carried_segment_may_name_the_resting_side_without_work(self):
        for later in ("Shake out both legs.", "Let both legs go loose.", "Put a folded towel under the left knee.",
                      "Roll onto your back, knees bent, left foot flat.", "Shake out each leg.",
                      "Next we switch to the floor."):
            with self.subTest(later=later):
                self.assertEqual(segments_issues(("Bridge", self.BRIDGE), ("Rest", later))[0], [])

    def test_turn_words_in_any_form_are_refused(self):
        for later in ("Now switching legs for ten more.", "Switching sides now.", "Swapping sides, ten.",
                      "Changing legs now.", "It alternates, ten in all.", "Traded legs? Ten more."):
            with self.subTest(later=later):
                self.assertTrue(bridge_issues(self.BRIDGE, later))

    def test_a_gentle_word_excuses_no_work_for_the_other_side(self):
        for later in ("Now the left leg, nice and easy.", "Then ten on the left, feel the squeeze.",
                      "Then the left leg, keep it light."):
            with self.subTest(later=later):
                self.assertTrue(bridge_issues(self.BRIDGE, later))
        for care in ("Notice how that left knee feels.", "The left leg stays long and light.",
                     "Keep the left leg relaxed, then drive through the right heel.", "Ten more, slow and gentle."):
            with self.subTest(care=care):
                self.assertEqual(bridge_issues(self.BRIDGE, care), [])

    def test_a_story_that_tells_the_listener_to_turn_is_refused(self):
        self.assertTrue(bridge_issues(f"{self.BRIDGE} [story] Now switch legs while I tell you. [/story]"))
        for story in ("Each side scored twice before the break.", "He turned around and switched teams that winter.",
                      "The left winger scored in the last minute.", "You know he left the team.",
                      "He left you with three options.", "Push-ups were all he ever did.", "Jump rope was her training."):
            with self.subTest(story=story):
                self.assertEqual(bridge_issues(f"{self.BRIDGE} [story] {story} [/story]"), [])


class OneSideOnlyAsBlocks(AsBlocks, OneSideOnly):
    pass


class OneSideBeyondTheNameAsBlocks(AsBlocks, OneSideBeyondTheName):
    pass


class OneSideOnlyAsSetups(AsSetups, OneSideOnly):
    pass


class OneSideBeyondTheNameAsSetups(AsSetups, OneSideBeyondTheName):
    test_a_carried_segment_may_name_the_resting_side_without_work = None   # a setup is its movement's, never carried


class Unlisted(unittest.TestCase):
    def test_unlisted_names_are_refused(self):
        issues = issues_for("Ten pistol squats.")
        self.assertIn('"pistol squats" isn\'t in the catalog, so it can\'t be on today\'s menu; use a movement '
                      'the brief lists', issues)
        text = "movements: reverse lunge\n@@ 300 | Work\nReverse lunges, then more lunges.\n"
        self.assertEqual(menu.check(CAT, menu_for("reverse-lunge"), text, draft.parse(text))[0], [])

    def test_each_unlisted_name_is_its_own_issue(self):
        issues = issues_for("Ten pistol squats, then muscle-ups.")
        self.assertEqual(len([i for i in issues if "isn't in the catalog" in i]), 2, issues)

    def test_bare_lunges_without_a_declared_lunge_are_refused(self):
        self.assertTrue(any("isn't in the catalog" in i for i in issues_for("Twenty lunges.")))
        self.assertEqual(issues_for("No lunges today."), [])

    def test_singular_and_plural_both_match(self):
        for line in ("Now a lunge.", "Ten pistols.", "One pistol squat.", "Ten pistol squats.", "Muscle-up, go."):
            with self.subTest(line=line):
                self.assertTrue(any("isn't in the catalog" in i for i in issues_for(line)), line)

    def test_a_movements_own_coaching_never_trips_unlisted(self):
        """Every movement's own coaching, said with only that movement declared, names nothing unlisted. One pass
        of the [unlisted] patterns over every movement's words finds the few that could (the scan only masks
        words, never adds a match), and only those go through the whole menu check."""
        unlisted = [rx for rx, mid, _ in menu._patterns(CAT) if mid == menu.UNLISTED]
        self.assertTrue(unlisted)
        texts = {}
        for m in CAT.movements.values():
            spoken = [m.setup or ""] + list(m.cues) + [m.rep or "", m.feel or ""] + list(m.faults)
            texts[m.id] = "\n\n".join(x for x in spoken if x)
        maybe = [mid for mid, said in texts.items()
                 if any(rx.search(" ".join(catalog.fold(said).split())) for rx in unlisted)]
        tripped = []
        for mid in maybe:
            text = f"movements: {CAT.movements[mid].name}\n@@ 300 | Work\n{texts[mid]}\n"
            issues = menu.check(CAT, menu_for(mid), text, draft.parse(text))[0]
            tripped += [(mid, i) for i in issues if "isn't in the catalog" in i]
        self.assertEqual(tripped, [])

    def test_the_shipped_limit_cues_pass_the_scan(self):
        for area, levels in CAT.limit_cues.items():
            for level, lines in levels.items():
                for line in lines:
                    with self.subTest(area=area, level=level):
                        said = line.replace("{side}", "left")
                        self.assertFalse([i for i in issues_for(said) if "isn't in the catalog" in i], said)


class Stories(unittest.TestCase):
    """[story] ... [/story]: the listener's content, which the menu scan and the one-side check read past."""

    def test_what_a_story_may_say(self):
        for story in ("Her deadlift record stood for ten years.", "Mountain climbers reached the summit at dawn.",
                      "They did lunges at the Olympics trials.", "The Navy trains with burpees and push-ups."):
            with self.subTest(story=story):
                self.assertEqual(issues_for(f"[story] {story} [/story] Back to the dead bug."), [])
                self.assertTrue(issues_for(story), story)   # outside a story, it's coaching
        self.assertEqual(issues_for("[story] You'd never guess it: the Navy trains with sandbags. [/story]"), [])
        self.assertEqual(issues_for("[story] And the answer is. [pause 1s] Paris. [/story]"), [])
        self.assertEqual(bridge_issues("Right single-leg glute bridge, ten.",
                                       "[story] He switched teams, and moved to the other side of the city. [/story]"), [])
        for later in ("Aim for two left in the tank.", "Five seconds left.", "Three reps left, and slow.",
                      "Keep one left in reserve."):   # "left" meaning remaining isn't a side
            with self.subTest(later=later):
                self.assertEqual(bridge_issues("Right single-leg glute bridge, ten.", later), [])
        self.assertTrue(bridge_issues("Right single-leg glute bridge, ten.", "Then ten on the left."))

    def test_a_story_speaking_to_the_listener_about_an_off_menu_movement_is_refused(self):
        issues = issues_for("[story] Now you do ten burpees, like the Navy. [/story]")
        self.assertTrue(any("inside a [story]" in i for i in issues), issues)

    def test_a_story_left_open_or_holding_timing_is_refused_and_read_as_coaching(self):
        for line, why in (("[story] Twenty burpees.", "never closed"),
                          ("Twenty burpees. [/story]", "no [story]"),
                          ("[story] A story. [hold] Burpees. [/story]", "inside a [story]"),
                          ("[story] A story. [story] Burpees. [/story]", "inside another story")):
            with self.subTest(line=line):
                issues = issues_for(line)
                self.assertTrue(any(why in i for i in issues), issues)
                self.assertTrue(any("burpee" in i for i in issues), issues)   # every word checked again


class ShortNames(unittest.TestCase):
    """A full name said in a segment makes its tail the same movement there ("split squats" after "Bulgarian split
    squat"), even when the tail alone names another movement; elsewhere the tail is that other movement."""

    def check(self, declared, *segments):
        text = f"movements: {CAT.movements[declared].name}\n" + "".join(
            f"@@ 60 | S{i}\n{body}\n" for i, body in enumerate(segments))
        return [i for i in menu.check(CAT, menu_for(declared), text, draft.parse(text))[0] if "add up" not in i]

    def test_a_tail_after_the_full_name_in_the_segment_passes(self):
        for declared, full, short in (("bulgarian-split-squat", "Bulgarian split squat", "split squats"),
                                      ("romanian-deadlift", "romanian deadlift", "deadlift"),
                                      ("seated-shadow-boxing", "seated shadow boxing", "shadow boxing")):
            with self.subTest(short=short):
                self.assertEqual(self.check(declared, f"Ten of the {full}, slow. Last two {short}, and rest."), [])
                self.assertTrue(self.check(declared, f"Ten of the {full}.", f"Now the {short}, ten more."))
                self.assertTrue(self.check(declared, f"The {short} first. Then the {full}."))


ROW, LUNGE, BUG, SQUAT = "single-arm-row", "reverse-lunge", "dead-bug", "bulgarian-split-squat"
AI = "[safety] This session was made by AI, so your body has the final say. [/safety]\n"


class BlockDrafts(unittest.TestCase):
    """A block says which movement it belongs to, and each paragraph what it's for: the single-arm row is allowed on the
    right side only, and every other movement on both."""

    def check(self, *blocks, declared=(ROW, LUNGE, BUG, SQUAT)):
        rec = menu_for(ROW, LUNGE, BUG, SQUAT)
        rec["movements"][0]["side"] = "right"
        rec["seconds"] = 60 * len(blocks)
        text = (f"movements: {', '.join(declared)}\nclock: blocks\n"
                + "".join(f"@@ 60 | {spec} | {label}\n{body}\n" for spec, label, body in blocks))
        # these drafts have no opening, which test_the_opening_is_said_for_sure is about
        return [i for i in menu.check(CAT, rec, text, draft.parse(text))[0] if "made by AI" not in i]

    DONE = ("work single-arm-row 1 right", "Row", "Elbow close to your ribs.")
    LUNGES = ("work reverse-lunge 1", "Lunge", "Step back, and stand tall.")

    def rest(self, body, spec="rest reverse-lunge 1", label="Rest", after=LUNGES):
        return self.check(self.DONE, (spec, label, body), after)

    def test_a_setup_answers_to_its_own_movement_and_every_other_line_to_the_one_before(self):
        self.assertEqual(self.rest("[setup] Lunges next, ten each side. [/setup]"), [])
        for body in ("Ten each side.", "[after] Ten each side. [/after]", "[safety] Ten each side. [/safety]",
                     "[extra] Ten each side. [/extra]", "[after] Now the left, ten more. [/after]",
                     "[story] Now switch legs while I tell you. [/story]",
                     "[setup] Before the lunges, the single-arm row again, on your left. [/setup]"):
            with self.subTest(body=body):
                self.assertTrue(self.rest(body))
        self.assertEqual(self.rest("[after] Shake out both arms. [/after]"), [])

    def test_a_setup_for_a_one_sided_movement_keeps_to_its_side(self):
        row = ("rest single-arm-row 1", "work single-arm-row 1 right")
        for body, stops in (("[setup] Right hand on the dumbbell, then the left. [/setup]", True),
                            ("[setup] Left hand on the dumbbell. [/setup]", True),
                            ("Ten each side.", True), ("[extra] Ten each side. [/extra]", True),
                            ("[after] Next up, ten each side. [/after]", True),
                            ("[after] That was each side done. [/after]", False),
                            ("[setup] Right hand on the dumbbell. [/setup]", False)):
            with self.subTest(body=body):
                found = self.check(("work dead-bug 1", "Dead bug", "Slow."), (row[0], "Rest", body),
                                   (row[1], "Row", "Pull."))
                self.assertEqual(bool(found), stops, found)

    def after_row(self, line):
        return self.rest(f"[setup] {line} [/setup]")

    def before_row(self, *lines):
        """The issues of a rest between a dead bug and the row, or of a talk block with no movement of its own there."""
        return self.check(("work dead-bug 1", "Dead bug", "Slow."), ("rest single-arm-row 1", "Rest", "\n\n".join(lines)), self.DONE)

    def held(self, cases, found):
        for line, stops in cases:
            with self.subTest(line=line):
                got = found(line)
                self.assertEqual(bool(got), stops, got)

    def test_a_setup_that_gives_the_set_before_a_side_is_refused(self):
        """By that movement's own words, its pattern's verb, or an arm where a leg movement comes next."""
        self.held([(line, True) for line in (
            "Rows on the left, ten.", "Ten rows each side.", "The row on the left now, ten.", "Rows once more, other arm, ten.",
            "Now pull ten with the left arm.", "Even it up on the left, ten pulls.", "Keep rowing on the left.",
            "Pick up that dumbbell and row it on the left for ten.", "First, finish the other arm, ten pulls. Then lunges.",
            "Same pull, left hand this time, ten.", "Back to the dumbbell, other hand, ten pulls.", "Switch arms, ten more.")]
            + [(line, False) for line in (
                "Step back, drop the knee, stand up again, then the other leg.",
                "Reverse lunges next. Ten on the right, then the same on the left.", "Lunges next, ten a side.",
                "First, step the left foot back, ten each side.", "Same lunges, ten each side.", "Left leg first, ten each.",
                "That's the rows done. Left foot back, ten each side.", "A dumbbell in each hand. Left foot back, ten.",
                "Ten more rows on the right.")], self.after_row)

    def test_a_setup_belongs_to_the_set_before_until_it_names_its_own(self):
        """A side given with nothing to say whose it is, and every line after one that goes back."""
        self.held([(line, True) for line in (
            "Rows again. Ten on the left.", "Mirror that, ten.", "Same thing, left side, ten.",
            "One more round on the left, then lunges.", "Ten each side.", "Ten on the right, then the same on the left.",
            "Rows again. Left foot forward, ten.", "Right arm once more. Then the left, foot forward, ten.",
            "Lunges soon. First, rows again. Ten on the left.", "Before the lunges, ten on the left.",
            "No lunges yet. Ten on the left.")]
            + [(line, False) for line in (
                "Rows are done. Lunges next. Ten each side.", "Lunges next.\n\nTen on the left, ten on the right.",
                "Rows again on the right. Then lunges. Ten each side.")], self.after_row)

    def test_a_setup_after_a_one_sided_leg_set(self):
        """A leg where an arm movement comes next; and a verb the two share belongs to the one ahead."""
        def after(done, ahead, line, side="right"):
            rec = menu_for(done, ahead)
            rec["movements"][0]["side"], rec["seconds"] = side, 180
            text = (f"movements: {', '.join(CAT.movements[m].name for m in (done, ahead))}\nclock: blocks\n"
                    f"@@ 60 | work {done} 1 {side} | A\nSlow.\n@@ 60 | rest {ahead} 1 | Rest\n[setup] {line} [/setup]\n"
                    f"@@ 60 | work {ahead} 1 | B\nSlow.\n")
            return [i for i in menu.check(CAT, rec, text, draft.parse(text))[0] if "made by AI" not in i]
        for done, ahead, line, stops in (
                ("single-leg-glute-bridge", ROW, "Now the left leg, ten.", True),
                ("single-leg-glute-bridge", ROW, "Bridges on the left, ten.", True),
                ("single-leg-glute-bridge", ROW, "Ten each side, elbow close.", True),
                ("single-leg-glute-bridge", ROW, "Rows next. Ten each side, elbow close.", False),
                ("single-leg-glute-bridge", LUNGE, "Now the left leg, ten.", True),   # a leg fits both, so it settles nothing
                ("single-leg-glute-bridge", LUNGE, "Lunges next. Left leg back, ten, then the right.", False),
                ("single-leg-glute-bridge", LUNGE, "Lunges next. Left hand on the wall, step back.", False),
                (ROW, "band-row", "Band rows next. Pull to your ribs, ten each side.", False),
                (ROW, "band-row", "Dumbbell row again, left side.", True),
                ("reverse-lunge", "lateral-lunge", "Lunges, ten each side.", True),
                ("reverse-lunge", "lateral-lunge", "Side lunges, ten each side.", False)):
            with self.subTest(done=done, ahead=ahead, line=line):
                found = after(done, ahead, line)
                self.assertEqual(bool(found), stops, found)

    def test_every_line_but_an_after_keeps_to_the_side_of_the_set_ahead(self):
        for line in ("Left hand on the dumbbell.", "Other arm this time.", "Set the dumbbell by your left hand and pull."):
            for body in (line, *(f"[{role}] {line} [/{role}]" for role in ("safety", "extra", "setup"))):
                with self.subTest(body=body):
                    self.assertTrue(self.before_row(body))
        self.assertEqual(self.before_row("Right hand on the dumbbell.", "Keep the left arm relaxed."), [])
        self.held([("Good. Left hand on the dumbbell, ten pulls.", True), ("That left side was the harder ten.", False),
                   ("Ten each side, nice work.", False)], lambda line: self.before_row(f"[after] {line} [/after]"))
        self.held([("You take the left arm, ten, as she did.", True), ("He left you ten letters.", False)],
                  lambda line: self.before_row(f"[story] {line} [/story]"))

    def test_a_talk_right_before_a_one_sided_set_keeps_to_its_side(self):
        def talk(line, spec="talk"):
            return self.check(("work dead-bug 1", "Dead bug", "Slow."), (spec, "Next", line), self.DONE)
        self.held([("Left hand on the dumbbell, ten pulls.", True), ("Left hand on the dumbbell.", True),
                   ("After the dead bug, left hand on the dumbbell, ten pulls.", True),
                   ("After the lunges, left hand on the dumbbell.", True), ("Lunges, left foot back, ten each side.", False),
                   ("Dead bug, left arm and right leg, ten each side.", False), ("Right hand on the dumbbell.", False)], talk)
        self.held([("Rows on the left, ten.", True), ("Ten each side.", False)], lambda line: talk(line, "talk reverse-lunge"))
        # the opening names the limited side, as it must
        self.assertEqual(self.check(("talk", "Welcome", "Nothing today loads that left shoulder."), self.DONE), [])

    def test_the_other_hand_is_the_other_side_with_or_without_the(self):
        for line in (f"{the}other {limb}, ten." for the in ("", "the ") for limb in ("hand", "arm", "leg", "side")):
            with self.subTest(line=line):
                self.assertTrue(self.check(("work single-arm-row 1 right", "Row", line)))
                self.assertTrue(self.rest(line))

    def test_a_refusal_says_what_the_line_was_taken_for_and_how_to_clear_it(self):
        for found, tag in ((self.after_row("Now pull ten with the left arm."), '"pull"'),
                           (self.rest("Ten each side."), "[setup]"), (self.before_row("Ten each side."), "[after]")):
            with self.subTest(tag=tag):
                self.assertIn("taken for single-arm row", found[0])
                self.assertIn(tag, found[0])
                self.assertNotIn("keep that segment", found[0])

    def test_a_side_split_by_a_role_is_still_a_side(self):
        self.assertTrue(self.check(("work single-arm-row 1 right", "Row", "Ten each\n[extra] side. [/extra]")))

    def test_in_work_every_line_answers_to_the_blocks_movement(self):
        for role in ("safety", "setup", "after", "extra"):
            with self.subTest(role=role):
                self.assertTrue(self.check(("work single-arm-row 1 right", "Pull", f"[{role}] Now the left. [/{role}]")))

    def test_the_last_one_sided_set_is_remembered_through_talk(self):
        talk = ("talk", "Transition", "Walk to the mat.")
        self.assertTrue(self.check(self.DONE, talk, ("rest reverse-lunge 1", "Rest", "Ten more on the left."), self.LUNGES))
        self.assertTrue(self.check(self.DONE, ("talk", "Transition", "Ten more on the left.")))
        # and so is one a set or a talk only named
        for spec in ("work dead-bug 1", "talk"):
            with self.subTest(spec=spec):
                self.assertTrue(self.check((spec, "Bug", "Then the single-arm row, right hand, ten."),
                                           ("rest reverse-lunge 1", "Rest", "Ten each side."), self.LUNGES))

    def test_a_block_is_held_to_its_movement_and_side(self):
        one = "Slow and steady."
        for spec, why in (("work burpee 1", "burpee"), ("work no-such-thing 1", "no-such-thing"),
                          ("work single-arm-row 1 left", "right side only"), ("work single-arm-row 1 second", "right side only"),
                          ("work single-arm-row 1", "right side only"), ("talk burpee", "burpee")):
            with self.subTest(spec=spec):
                self.assertTrue(any(why in i for i in self.check((spec, "Set", one))))
        self.assertTrue(self.check(self.DONE, ("rest burpee 1", "Rest", one)))
        self.assertTrue(self.check(("work single-arm-row 1 right", "Left single-arm row", one)))   # Logs shows the label

    def test_a_change_of_sides_is_refused_for_a_one_sided_movement(self):
        def sides(movement, first, second):
            return self.check((f"work {movement} 1 {first}", "Set", "Slow."), (f"change {movement} 1", "Switch sides", ""),
                              (f"work {movement} 1 {second}", "Set", "Slow."))
        self.assertEqual(sides(LUNGE, "first", "second"), [])
        self.assertTrue(sides(ROW, "right", "right"))
        # the code says "switch" there, so it's never the way from a one-sided set to another movement
        self.assertTrue(self.check(self.DONE, ("change reverse-lunge 1", "Switch", ""), self.LUNGES))

    def test_a_rest_leads_into_the_set_that_follows_it(self):
        """A setup answers to its own block's movement, so that must be what the listener does next."""
        setup = "[setup] Ten each side. [/setup]"
        self.assertTrue(self.rest(setup, after=("work single-arm-row 2 right", "Row", "Pull.")))
        self.assertTrue(self.check(self.DONE, ("rest reverse-lunge 1", "Rest", setup)))   # and no set at all is no lead
        self.assertTrue(self.rest(setup, spec="rest", after=("work single-arm-row 2 right", "Row", "Pull.")))

    def test_an_off_menu_movement_is_refused_in_any_role(self):
        for body in ("Ten burpees.", *(f"[{role}] Ten burpees. [/{role}]" for role in ("safety", "setup", "after", "extra")),
                     "[story] Now you do ten burpees. [/story]"):
            with self.subTest(body=body):
                self.assertTrue(any("burpee" in i for i in self.rest(body)))

    def test_a_block_names_its_movement_so_the_short_name_will_do(self):
        squats = ("work bulgarian-split-squat 1 first", "Set", "Slow split squats, all the way down.")
        self.assertEqual(self.check(squats), [])
        self.assertTrue(self.check(("work dead-bug 1", "Set", squats[2])))   # there it's a movement of its own
        self.assertTrue(self.rest("[setup] Ten split squats first. [/setup]"))

    def test_the_opening_is_said_for_sure(self):
        """The made-by-AI line and the limited side, in any words and any role but an extra's, which may never be heard."""
        def opening(body, **limits):
            rec = dict(menu_for(BUG), seconds=120, request=limits)
            text = f"movements: dead bug\nclock: blocks\n@@ 60 | talk | Hi\n{body}\n@@ 60 | work dead-bug 1 | Bug\nSlow.\n"
            return menu.check(CAT, rec, text, draft.parse(text))
        said = "This session was made by AI."
        for body in ("Quick reminder: I'm AI, not a trainer in the room, so use your good judgment.",
                     "An AI put this together, so if something feels off, trust yourself and skip it.",
                     "Welcome in.\n\nA short one today.\n\nThis was built by artificial intelligence. You know your body.",
                     "Artificial intelligence put this together, so trust yourself.",
                     AI, ""):   # the last a skeleton's: nothing said yet
            with self.subTest(body=body):
                self.assertEqual(opening(body), ([], []))
        self.assertEqual([len(found) for found in opening(said)], [0, 1])   # no word of their own judgment: a warning
        for body in ("Hello, and welcome.", f"Hello.\n[extra] {said} [/extra]", f"[story] {said} [/story]"):
            with self.subTest(body=body):
                self.assertTrue(any("made by AI" in i for i in opening(body)[0]))
        knee = {"limits": ["knee=delicate:left"]}
        self.assertEqual(opening(AI + "We'll go easy on that left knee.", **knee)[0], [])
        for body in (AI, AI + "[extra] Go easy on that left knee. [/extra]", AI + "Go easy on that right knee."):
            with self.subTest(body=body):
                found = opening(body, **knee)[0]
                self.assertTrue(any("left knee" in i for i in found))
                self.assertFalse(any("every part kept" in i for i in found))


if __name__ == "__main__":
    unittest.main()
