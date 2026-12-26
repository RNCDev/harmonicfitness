"""The stock coaches (coaches/, 0.15.0): every shipped folder complete, the fixture copies in step, the stock and
the listener's own coaches merged, and migrate's coaches step. No models: Phonon's voice files are checked as
files, never loaded."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import coachpick  # noqa: E402
import context  # noqa: E402
import counts  # noqa: E402
import draft  # noqa: E402
import helpers  # noqa: E402
import errors  # noqa: E402
import keys  # noqa: E402
import paths  # noqa: E402
import personas  # noqa: E402
import voices  # noqa: E402

REAL = os.path.join(ROOT, "coaches")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "stock")
with open(os.path.join(REAL, "samples.json"), encoding="utf-8") as _f:
    SAMPLES = json.load(_f)   # the stock samples on the media bucket (tools/media.py)


def _tracked(folder):
    """Whether git tracks the folder's sample.mp3 (none should: they live on the media bucket)."""
    out = subprocess.run(["git", "ls-files", "--error-unmatch", os.path.join(folder, "sample.mp3")], cwd=ROOT,
                         capture_output=True)
    return out.returncode == 0


WEB = ("coach-reed-fish", "coach-ellis-elevenlabs", "coach-owen-inworld")


def roster():
    with open(os.path.join(REAL, "roster.toml"), "rb") as f:
        return tomllib.load(f)


class ShippedCoaches(unittest.TestCase):
    """The real coaches/ folder: eight local coaches made by tools/coachmaker/, three web coaches to make, and eighteen
    ready-made web coaches on OpenRouter and Gemini."""

    def test_every_local_coach_is_complete(self):
        """Each of the roster's eight: its persona (from the roster, tools/coachmaker/persona.py) on Phonon with the
        roster's voice, and that voice's file as the roster's SHA-256 names it."""
        coaches = roster()["coach"]
        self.assertEqual(len(coaches), 8)
        for c in coaches:
            folder = os.path.join(REAL, f"coach-{c['slug']}-local")
            with self.subTest(coach=c["slug"]):
                p = personas.load(folder)
                self.assertEqual((p.kind, p.name, p.settings.get("gender")), ("local", c["name"], c["gender"]))
                self.assertEqual(p.table("local").get("voice_id"), c["voice_id"])
                self.assertEqual(p.aliases, c.get("aliases", []))
                self.assertTrue(p.character, "how the coach talks")
                with open(p.voice_file, "rb") as f:
                    self.assertEqual(hashlib.sha256(f.read()).hexdigest(), c["sha256"])

    def local_coaches(self):
        for slug in [c["slug"] for c in roster()["coach"]]:
            yield slug, os.path.join(REAL, f"coach-{slug}-local")

    def test_every_local_coach_has_its_sample(self):
        for slug, folder in self.local_coaches():
            with self.subTest(coach=slug):   # on the media bucket, listed with its size and hash
                entry = SAMPLES["samples"].get(f"coach-{slug}-local", {})
                self.assertGreater(entry.get("bytes", 0), 100_000)
                self.assertRegex(entry.get("sha256", ""), "^[0-9a-f]{64}$")

    def test_no_sample_is_tracked_in_git(self):
        for slug, folder in self.local_coaches():
            with self.subTest(coach=slug):   # a sample lives on the media bucket, never in git
                self.assertFalse(os.path.exists(os.path.join(folder, "sample.mp3")) and _tracked(folder))

    def test_cues_and_pace(self):
        """Each local coach's recorded counts and cues, every clip a draft's counts and cues name, and its pace
        measured in this very voice, on Phonon."""
        for slug, folder in self.local_coaches():
            with self.subTest(coach=slug):
                cues = counts.folder(folder)
                self.assertTrue(cues, f"{slug} has no cues/")
                self.assertEqual(set(counts.table(cues)), set(draft.NUMBER_WORDS) | set(draft.CUE_NAMES))
                path = os.path.join(folder, "pace.json")
                self.assertTrue(os.path.exists(path), path)
                with open(path, encoding="utf-8") as f:
                    pace = json.load(f)
                key, _ = personas.clip_key(personas.load(folder))
                row = pace.get(f"{key}|phonon|{voices.PHONON_REPO}") or {}
                self.assertTrue(row.get("shipped") and row.get("seconds", 0) >= voices.MIN_MEASURED, pace)

    def test_local_coaches_are_phonon(self):
        for slug in [c["slug"] for c in roster()["coach"]]:
            folder = os.path.join(REAL, f"coach-{slug}-local")
            with self.subTest(coach=slug):
                p = personas.load(folder)
                self.assertEqual(p.table("local")["engine"], "phonon")
                self.assertTrue(p.has_voice)
                with open(p.voice_file, "rb") as f:   # a safetensors header holding the one tensor
                    n = struct.unpack("<Q", f.read(8))[0]
                    header = json.loads(f.read(n))
                self.assertEqual([k for k in header if k != "__metadata__"], ["speaker_wavs"])

    def test_the_fixture_copies_are_in_step(self):
        for slug in WEB + ("coach-mike-local",):
            with open(os.path.join(REAL, slug, "persona.md"), encoding="utf-8") as a, \
                    open(os.path.join(FIXTURE, slug, "persona.md"), encoding="utf-8") as b:
                self.assertEqual(a.read(), b.read(), f"{slug}/persona.md")


# the stock local coaches before 0.95.0, and the new coach each name now finds (a log or a "last coach" still resolves)
OLD_NAMES = {"Coach Andy": "Coach Mike", "Coach Demo": "Coach Mike", "Coach Marcus": "Coach Danny",
             "Coach Theo": "Coach Danny", "Coach Jake": "Coach Danny", "coach-jake-local": "Coach Danny", "Coach Sam": "Coach Russell", "Coach Callum": "Coach Chris",
             "Coach Maya": "Coach Amy", "Coach Jess": "Coach Amy", "coach-jess-local": "Coach Amy", "Coach Claire": "Coach Tina", "Coach Rosa": "Coach Harper",
             "Coach Helen": "Coach Zoey", "Coach Kate": "Coach Amy"}


class RealStock(unittest.TestCase):
    """The real stock coaches, in an empty context folder: the old names find the new coaches, and with nothing chosen
    a build takes Coach Mike."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        stack = helpers.home(os.path.join(self.tmp.name, "me"))
        stack.__enter__()
        self.addCleanup(stack.__exit__, None, None, None)
        for patch in (mock.patch.object(paths, "SHIPPED", REAL), mock.patch.object(paths, "WEB", False),
                      mock.patch.object(paths, "REMOTE", False)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_old_stock_names_resolve(self):
        for old, new in OLD_NAMES.items():
            with self.subTest(old=old):
                self.assertEqual(personas.lookup(old).name, new)
        # no history and no keys, on a computer where local voices run: the stand-in rule itself picks Mike
        no_keys = {var: "" for var in keys.SERVICE_VARS.values()}
        with mock.patch.dict(os.environ, {**no_keys, "HARMONICFITNESS_FAKE_LOCAL_ENGINE": "1"}), \
                mock.patch.object(coachpick.routes, "computer", return_value={"local": "yes", "local_hw": "fast"}), \
                mock.patch.object(coachpick.sessionlog, "sessions", return_value=[]):
            self.assertEqual(coachpick.default().name, "Coach Mike")
        # where nothing can speak (no local engine, no keys), a web coach, so a lint or a brief still finds a route
        with mock.patch.dict(os.environ, {**no_keys, "HARMONICFITNESS_FAKE_LOCAL_ENGINE": "0"}), \
                mock.patch.object(coachpick.routes, "computer", return_value={"local": "yes", "local_hw": "fast"}), \
                mock.patch.object(coachpick.sessionlog, "sessions", return_value=[]):
            p = coachpick.default()
            self.assertTrue(p.is_web, p.name)
            self.assertEqual(coachpick.pick(["local"], p, need_key=False), p.service)

    def test_an_own_coach_keeps_an_old_stock_name(self):
        """A listener's own coach called Coach Maya is still theirs, though Coach Amy answers to that name too."""
        folder = os.path.join(paths.PERSONAS, "coach-maya-gemini")
        os.makedirs(folder)
        with open(os.path.join(folder, "persona.md"), "w", encoding="utf-8") as f:
            f.write(context.persona_text({"name": "Coach Maya", "kind": "web", "service": "gemini",
                                          "voice_id": "g1"}, ""))
        self.assertEqual(personas.lookup("Coach Maya").slug, "coach-maya-gemini")
        self.assertEqual(personas.lookup("Coach Andy").name, "Coach Mike")

    def test_an_own_coach_on_a_stock_name_leaves_its_old_names(self):
        """A listener's own web Coach Amy hides the stock Coach Amy by name, but a log naming Coach Maya (Amy's old
        name) stays on the free local coach, never the paid web one; check says so."""
        folder = os.path.join(paths.PERSONAS, "coach-amy-gemini")
        os.makedirs(folder)
        with open(os.path.join(folder, "persona.md"), "w", encoding="utf-8") as f:
            f.write(context.persona_text({"name": "Coach Amy", "kind": "web", "service": "gemini",
                                          "voice_id": "g1"}, ""))
        self.assertEqual(personas.lookup("Coach Amy").slug, "coach-amy-gemini")
        self.assertEqual(personas.lookup("Coach Maya").slug, "coach-amy-local")
        with mock.patch.object(coachpick.sessionlog, "sessions",
                               return_value=[mock.Mock(voice="Coach Maya")]):
            self.assertEqual(coachpick.default().slug, "coach-amy-local")
        import check
        notes = [i for i in check.check_coaches() if "ships" in i.message]
        self.assertEqual(len(notes), 1, notes)

    def test_a_shadowed_stock_coach_survives_the_round_trip(self):
        """With an own web Coach Amy: the default from a log naming Coach Maya, the handle get coach gives it, and
        what a build of it records (which log-session logs), each passed back, all land on the free coach-amy-local."""
        folder = os.path.join(paths.PERSONAS, "coach-amy-gemini")
        os.makedirs(folder)
        with open(os.path.join(folder, "persona.md"), "w", encoding="utf-8") as f:
            f.write(context.persona_text({"name": "Coach Amy", "kind": "web", "service": "gemini",
                                          "voice_id": "g1"}, ""))
        import render

        def default_after(name):
            with mock.patch.object(coachpick.sessionlog, "sessions", return_value=[mock.Mock(voice=name)]):
                return coachpick.default(), context._get(SimpleNamespace(what="coach"), None)

        first, handed = default_after("Coach Maya")
        self.assertEqual(first.slug, "coach-amy-local")
        self.assertEqual(personas.lookup(handed).slug, "coach-amy-local")   # --coach "<what get coach printed>"
        logged = render._logged_name(personas.voice_for(personas.lookup(handed), "local"))
        again, _ = default_after(logged)
        self.assertEqual(again.slug, "coach-amy-local")
        self.assertEqual(personas.lookup("Coach Amy").slug, "coach-amy-gemini")   # an own coach keeps its name
        mike = personas.lookup("Coach Mike")
        self.assertEqual(personas.handle(mike.name, mike.folder), "Coach Mike")   # unshadowed: its name

    def test_a_made_placeholder_copy_keeps_its_name(self):
        """A stock web placeholder made in the listener's account (me/coaches/<the same slug>/, the same name) is the
        listener's own: get coach and a build's record give its name, never its folder name."""
        stock = personas.find("Coach Reed", personas.load_all(paths.SHIPPED))
        made = os.path.join(paths.PERSONAS, stock.slug)
        os.makedirs(made)
        with open(os.path.join(made, "persona.md"), "w", encoding="utf-8") as f:
            f.write(context.persona_text({"name": "Coach Reed", "kind": "web", "service": stock.service,
                                          "voice_id": "v1"}, ""))
        p = personas.lookup("Coach Reed")
        self.assertEqual(p.folder, made)
        self.assertEqual(personas.handle(p.name, p.folder), "Coach Reed")
        with mock.patch.object(coachpick.sessionlog, "sessions", return_value=[mock.Mock(voice="Coach Reed")]):
            self.assertEqual(context._get(SimpleNamespace(what="coach"), None), "Coach Reed")
        import render
        self.assertEqual(render._logged_name({"name": p.name, "persona": p.slug, "persona_dir": p.folder}),
                         "Coach Reed")


class StockAndOwn(unittest.TestCase):
    """personas.all() merges the stock coaches with the listener's own; a coach of their own wins a name."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        stack = helpers.home(os.path.join(self.tmp.name, "me"))
        stack.__enter__()
        self.addCleanup(stack.__exit__, None, None, None)
        os.makedirs(paths.PERSONAS)

    def own(self, slug, settings):
        folder = os.path.join(paths.PERSONAS, slug)
        os.makedirs(folder)
        with open(os.path.join(folder, "persona.md"), "w", encoding="utf-8") as f:
            f.write(context.persona_text(settings, ""))
        return folder

    def test_a_made_copy_of_a_stock_coach_wins(self):
        self.own("coach-reed-fish", {"name": "Coach Reed", "kind": "web", "service": "fish", "voice_id": "v1"})
        reed = personas.lookup("Coach Reed")
        self.assertEqual((reed.voice_id, reed.shipped), ("v1", False))
        self.assertEqual([p.name for p in personas.all()].count("Coach Reed"), 1)
        import check   # a stock web coach's made copy is meant to win: no note
        self.assertEqual([i for i in check.check_coaches() if "ships" in i.message], [])
        self.assertTrue(personas.lookup("Coach Julius").shipped)

    def test_a_stock_coach_cant_be_archived(self):
        with self.assertRaises(errors.PROBLEMS) as e:
            personas.archive(personas.lookup("Coach Julius"))
        self.assertIn("ships with HarmonicFitness", str(e.exception.code))
        self.assertTrue(os.path.exists(os.path.join(paths.SHIPPED, "coach-julius", "persona.md")))

    def test_the_default_coach(self):
        """The one used last (a stock coach too), else the listener's own, else a stand-in that speaks here; on
        the web client always a web coach, a keyed service's first."""
        used = [SimpleNamespace(voice="Coach Jess"), SimpleNamespace(voice="Coach Julius")]
        anything = lambda p: True
        rows = (
            (False, False, lambda p: p.slug == "coach-mike-local", [], "Coach Mike"),                  # a local stand-in (the fixture local coaches Julius and Solo have no Phonon voice)
            (False, False, lambda p: p.is_web and p.service == "inworld", [], "Coach Owen"),  # a keyed web stand-in
            (True, False, lambda p: p.is_web and p.service == "elevenlabs", [], "Coach Ellis"),  # web: keyed first
            (True, False, lambda p: not p.is_web, [], "Coach Reed"),                          # web: never local
            (False, True, anything, used, "Coach Julius"),                                    # the one used last
            (False, True, anything, [], "Coach Jess"))                                        # no log: their own
        for web, own, usable, log, expected in rows:
            if own and not os.path.isdir(os.path.join(paths.PERSONAS, "coach-jess-gemini")):
                self.own("coach-jess-gemini", {"name": "Coach Jess", "kind": "web", "service": "gemini",
                                               "voice_id": "g1"})
            with self.subTest(expected=expected), mock.patch.object(paths, "WEB", web),                     mock.patch.object(coachpick, "_usable_here", side_effect=usable),                     mock.patch.object(coachpick.sessionlog, "sessions", return_value=log):
                got = coachpick.default()
                self.assertEqual(got.name, expected)
                self.assertTrue(got.is_web or not web)


OWN_LOCAL = """+++
schema = 5
kind = "local"
name = "Coach Mine"
aliases = []

[local]
engine = "chatterbox"
+++
"""


class MigrateCoaches(unittest.TestCase):
    """0.15.0's coaches step: personas/ to coaches/, an own local coach archived, an unmade stock web coach set
    aside, a made one kept, the .gitignore rules renamed; once."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.home = os.path.join(self.d, "me")
        shutil.copytree(os.path.join(ROOT, "me.example"), self.home)
        shutil.rmtree(os.path.join(self.home, "coaches"))   # a 0.14.x folder
        old = os.path.join(self.home, "personas")
        os.makedirs(os.path.join(old, "coach-mine"))
        with open(os.path.join(old, "coach-mine", "persona.md"), "w", encoding="utf-8") as f:
            f.write(OWN_LOCAL)
        shutil.copytree(os.path.join(FIXTURE, "coach-reed-fish"), os.path.join(old, "coach-reed-fish"))
        made = os.path.join(old, "coach-ellis-elevenlabs")
        os.makedirs(made)
        with open(os.path.join(FIXTURE, "coach-ellis-elevenlabs", "persona.md"), encoding="utf-8") as f:
            text = f.read().replace('pending = "design"\n', 'voice_id = "el-1"\n')
        with open(os.path.join(made, "persona.md"), "w", encoding="utf-8") as f:
            f.write(text)
        ignore = os.path.join(self.home, ".gitignore")
        with open(ignore, encoding="utf-8") as f:
            text = f.read()
        with open(ignore, "w", encoding="utf-8") as f:
            f.write(text.replace("coaches/", "personas/"))

    def migrate(self, *args):
        import cli
        import migrate
        out, err = io.StringIO(), io.StringIO()
        with helpers.home(self.home), mock.patch.object(paths, "SHIPPED", FIXTURE),                 contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.run(migrate.main, list(args))
        return SimpleNamespace(returncode=code, stdout=out.getvalue(), stderr=err.getvalue())

    def test_the_coaches_step(self):
        out = self.migrate("--dry-run")
        said = out.stdout + out.stderr
        for line in ("personas/ becomes coaches/", "coaches/coach-mine: a local coach of your own, archived",
                     "coaches/coach-reed-fish: a stock web coach not made yet"):
            self.assertIn(line, said)
        self.assertNotIn("coach-ellis", said)
        self.assertTrue(os.path.isdir(os.path.join(self.home, "personas")))   # a dry run moves nothing
        out = self.migrate()
        self.assertIn("Backed up the originals", out.stdout, out.stdout + out.stderr)
        coaches = os.path.join(self.home, "coaches")
        self.assertFalse(os.path.exists(os.path.join(self.home, "personas")))
        self.assertTrue(os.path.exists(os.path.join(coaches, ".archive", "coach-mine", "persona.md")))
        self.assertFalse(os.path.exists(os.path.join(coaches, "coach-reed-fish")))
        backup = [d for d in os.listdir(self.home) if d.startswith(".backup-")]
        self.assertTrue(os.path.exists(os.path.join(self.home, backup[0], "coaches", "coach-reed-fish", "persona.md")))
        self.assertTrue(os.path.exists(os.path.join(coaches, "coach-ellis-elevenlabs", "persona.md")))   # made: kept
        with open(os.path.join(self.home, ".gitignore"), encoding="utf-8") as f:
            ignore = f.read()
        self.assertNotIn("personas/", ignore)
        self.assertIn("!coaches/*/sample.mp3", ignore)
        out = self.migrate()
        self.assertIn("nothing to do", out.stdout, out.stdout + out.stderr)
        self.assertEqual(len([d for d in os.listdir(self.home) if d.startswith(".backup-")]), 1)


if __name__ == "__main__":
    unittest.main()
