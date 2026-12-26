"""The site's switch between its two voices (HARMONICFITNESS_SITE_VOICE, paths.SITE_QWEN): on a listener's computer a
stock local coach is always Phonon; on the site, set to qwen, the same coach speaks with their own Qwen voice and no
other, priced by its characters, and an outage there is never mistaken for a line of the script to reword."""
import os
import subprocess
import sys
import tomllib
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import cloud  # noqa: E402
import cost  # noqa: E402
import counts  # noqa: E402
import draft  # noqa: E402
import errors  # noqa: E402
import helpers  # noqa: E402,F401  (paths into a temporary home)
import paths  # noqa: E402
import personas  # noqa: E402
import render  # noqa: E402
import routes  # noqa: E402
import voices  # noqa: E402
from services import openrouter  # noqa: E402

REAL = os.path.join(ROOT, "coaches")
QWEN = "qwen/qwen-audio-3.1-tts-flash"
KEY = {"OPENROUTER_API_KEY": "sk-or-test-0123456789"}


def coach(slug):
    return personas.load(os.path.join(REAL, f"coach-{slug}-local"))


class SiteVoice(unittest.TestCase):
    def setUp(self):
        for patch in (mock.patch.object(paths, "SHIPPED", REAL), mock.patch.object(paths, "WEB", True),
                      mock.patch.object(paths, "SITE_QWEN", True), mock.patch.dict(os.environ, KEY)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_only_the_site_can_switch(self):
        for web, wanted, on in (("1", "qwen", True), ("", "qwen", False), ("1", "phonon", False), ("1", "", False)):
            with self.subTest(web=web, wanted=wanted):
                env = dict(os.environ, HARMONICFITNESS_WEB=web, HARMONICFITNESS_SITE_VOICE=wanted)
                out = subprocess.run([sys.executable, "-c", "import paths; print(paths.SITE_QWEN)"], env=env,
                                     cwd=os.path.join(ROOT, "tools"), capture_output=True, text=True, encoding="utf-8", check=True)
                self.assertEqual(out.stdout.strip(), str(on))

    def test_every_stock_coach_has_a_measured_voice_of_their_own(self):
        with open(os.path.join(REAL, "roster.toml"), "rb") as f:
            roster = tomllib.load(f)["coach"]
        seen = set()
        for c in roster:
            with self.subTest(coach=c["slug"]):
                p = coach(c["slug"])
                v = personas.voice_for(p, "local")
                self.assertEqual((v["backend"], v["route"], v["model"], v["voice_id"]),
                                 ("cloud", "openrouter", QWEN, c["site_voice"]))
                self.assertEqual(openrouter.voice_gender(v["voice_id"]), "m" if c["gender"] == "man" else "f")
                self.assertEqual(openrouter._model(v), QWEN)
                self.assertTrue(voices.pace(v)[1], "its pace ships measured")
                seen.add(v["voice_id"])
                with mock.patch.object(paths, "SITE_QWEN", False):
                    self.assertEqual(personas.voice_for(p, "local")["backend"], "phonon")
        self.assertEqual(len(seen), len(roster))

    def test_it_is_priced_by_its_characters_and_needs_the_sites_key(self):
        with mock.patch.object(cost.context, "profile", return_value=None), \
                mock.patch.object(cost.context, "cloud_max_chars", return_value=30000), \
                mock.patch.object(cost.context, "render_preferences", return_value=["local"]):
            c = cost.cost("Coach Russell", 16000)
        self.assertEqual((c["service"], c["model"], c["usd"]), ("openrouter", QWEN, 0.0256))
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
            self.assertFalse(routes.usable("local", coach("russell"))[0])

    def test_qwen_is_never_offered_to_a_listener_designing_a_coach(self):
        self.assertFalse([v for v in openrouter.match("a calm British man", 6) if v in openrouter.VOICES["qwen"]])

    def test_a_count_is_said_with_the_line_before_it_and_nothing_else_moves(self):
        segs = draft.parse("@@ 30 | Set\nHands on the chair. [count 3 go] [reps 8]\nLower slowly. [hold 4s]\n\n[count 3 rest]\n\n"
                           "Up you get.\n\nWalk it off. [count 3 go]\nEasy now.\n")
        said = lambda v: [[t for t, _ in p] for s in counts.inlined(segs, v) for p in draft.plan(s)]   # noqa: E731
        as_written = [[t for t, _ in p] for s in segs for p in draft.plan(s)]
        qwen = personas.voice_for(coach("mike"), "local")
        self.assertEqual(said(qwen), [["Hands on the chair. Three, two, one, go.", "Lower slowly.", draft.HOLD],
                                      ["[count 3 rest]"], ["Up you get."], ["Walk it off. Three, two, one, go.", "Easy now."]])
        with mock.patch.object(paths, "SITE_QWEN", False):
            for v in (qwen, personas.voice_for(coach("mike"), "local")):   # another web voice, and one on this computer
                self.assertEqual(said(v), as_written)

    def test_an_outage_is_not_a_line_to_reword(self):
        voice = personas.voice_for(coach("mike"), "local")
        for kind, stop in (("unavailable", errors.VoiceServiceError), ("billing", errors.VoiceServiceError),
                           ("bad_request", errors.RenderStopped)):
            def say(text, seed, **_):
                raise cloud.ServiceError(kind, "openrouter", "no")
            with self.subTest(kind), mock.patch.object(render.engines, "speaker", return_value=lambda *a, **k: say(*a)):
                with self.assertRaises(stop):
                    render.render_cloud(voice, ["One line."], ["One line."], 0,
                                        lambda t: os.path.join(paths.CACHE, "x.pcm"), {"chars": 0, "started": 0, "usd": 0})


if __name__ == "__main__":
    unittest.main()
