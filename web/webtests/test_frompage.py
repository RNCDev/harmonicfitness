"""A workout for later planned from the first screen's picks: when the site may answer itself, and that it never says a
limit lighter than health.md has it. The route and the turn after it are in test_api and test_jobs."""
import datetime
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import folder, frompage, hosted, start  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LATER = {"at": "2026-12-30T12:00:00+00:00", "local": "2026-12-30 Wednesday 07:00", "offset": -300}
PICKS = {"coach": "coach-mike-local", "minutes": 30, "type": "strength workout", "kit": "home", "preset": False,
         "body": {"left knee": "easy", "right shoulder": "off"}}
COACHES = [{"slug": "coach-mike-local", "name": "Coach Mike", "kind": "local", "shipped": True}]
TRAINING = b'+++\nschema = 6\n[[kits]]\nname = "home"\nequipment = ["dumbbells"]\n+++\n'
ROW = '[[limits]]\narea = "{}"\nside = "{}"\nlevel = "{}"\n{}'


def health(*rows, prose="- None right now.\n"):
    return ("+++\nschema = 6\n" + "\n".join(rows) + "\n+++\n# Health\n\n## Active injuries and limitations\n" + prose).encode()


def answer(sent=True, level='experience = "novice"', setup="full", feedback="", **files):
    got = {**folder.seed(ROOT), "training.md": TRAINING, "health.md": health(),
           "profile.md": f"+++\nschema = 6\n{level}\n+++\n".encode(), "settings.toml": f'setup = "{setup}"\n'.encode(),
           "log.md": f"+++\nschema = 6\n+++\n# Workout log\n\n## Sessions\n\n## Feedback\n\n{feedback}\n".encode(), **files}
    return start.shape(got, COACHES, engine_root=ROOT, presets=["hotel-room"], services=[], sent_before=sent)


def ago(days):
    return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()


class Plan(unittest.TestCase):
    def test_picks_with_nothing_to_ask_are_planned_and_said(self):
        later, said = frompage.plan(PICKS, answer(), LATER)
        self.assertEqual((later["minutes"], later["coach"], later["at"], later["picked"]), (30, "Coach Mike", LATER["at"], True))
        self.assertGreater(later["ceiling_chars"], later["chars"])
        self.assertIn("30-minute strength workout at home, and I'll go easy on your left knee and keep off your right shoulder", said)
        self.assertIn("Wednesday at 07:00", said)

    def test_the_agent_takes_whatever_may_need_a_question(self):
        cases = {
            "a new listener": answer(level=""), "a quick setup": answer(setup="quick"),
            "no script sent before (the privacy line)": answer(sent=False),
            "a limit that can't be read": answer(**{"health.md": health(ROW.format("knee", "left", "sort of", ""))}),
            "an injury in prose with no limit": answer(**{"health.md": health(prose="- Left knee: strain, last week.\n")}),
            "no health.md that reads": answer(**{"health.md": b"+++\nbroken"}),
            "recent pain": answer(feedback=f"- {ago(3)} (30 min, build b1): my knee was sore after"),
            "pain with no day": answer(feedback="- shoulder aches on the presses"),
        }
        for name, got in cases.items():
            with self.subTest(name):
                self.assertIs(got["nothing_to_ask"], False)
                self.assertIsNone(frompage.plan(PICKS, got, LATER))

    def test_a_recording_on_the_sites_voice_is_what_counts_as_sent_before(self):
        """Through the real engine: a build's own line, as the voice service's recordings write it."""
        files = {"training.md": TRAINING, "health.md": health(), "settings.toml": b'schema = 6\nsetup = "full"\n',
                 "profile.md": b'+++\nschema = 6\nexperience = "novice"\n+++\n'}
        for route, asks_nothing in ((hosted.VOICE_ROUTE, True), ("local", False)):
            line = json.dumps({"kind": "mp3", "draft_sha256": "0", "route": route}) + "\n"
            with self.subTest(route):
                got = start.gather(ROOT, {**files, "workouts/.logs/builds.jsonl": line.encode()})
                self.assertIs(got["nothing_to_ask"], asks_nothing)

    def test_feedback_without_pain_or_long_past_asks_nothing(self):
        for text in (f"- {ago(2)} (30 min, build b1): great coaching, more pull-ups, I reached the last set",
                     f"- {ago(30)} (30 min, build b1): my knee was sore"):
            with self.subTest(text):
                self.assertIsNotNone(frompage.plan(PICKS, answer(feedback=text), LATER))

    def test_a_pick_the_page_doesnt_offer_goes_to_the_agent(self):
        good = answer()
        for change in ({"coach": "coach-nobody"}, {"minutes": 500}, {"type": "a nap"}, {"kit": "moon"}, {"preset": True},
                       {"body": {"left soul": "easy"}}, {"body": {"left knee": "fine"}}, {"extra": 1}):
            with self.subTest(change):
                self.assertIsNone(frompage.plan({**PICKS, **change}, good, LATER))
        self.assertIsNone(frompage.plan("a workout", good, LATER))


class Limits(unittest.TestCase):
    def test_a_limit_is_never_said_lighter_than_health_has_it(self):
        off_left = [{"area": "knee", "side": "left", "level": "off-limits"}]
        both = [{"area": "knee", "side": "both", "level": "delicate"}]
        for name, body, limits, want in (
                ("left out", {}, off_left, {"left knee": "off"}),
                ("lighter", {"left knee": "easy"}, off_left, {"left knee": "off"}),
                ("heavier stays", {"left knee": "off"}, both, {"left knee": "off", "right knee": "easy"}),
                ("on both sides", {}, [{"area": "low-back", "side": "both", "level": "delicate"}], {"low back": "easy"})):
            with self.subTest(name):
                self.assertEqual(frompage.marks(body, limits), want)

    def test_a_cleared_limit_is_no_limit_on_the_first_screen(self):
        rows = (ROW.format("knee", "left", "delicate", "cleared = 2026-11-02"), ROW.format("hip", "right", "delicate", ""))
        self.assertEqual(answer(**{"health.md": health(*rows)})["limits"], [{"area": "hip", "side": "right", "level": "delicate"}])


if __name__ == "__main__":
    unittest.main()
