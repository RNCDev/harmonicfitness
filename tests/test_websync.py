"""./harmonicfitness sync: the three-way plan, and a sync against a fake site held in memory (no network)."""
import hashlib
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import websync  # noqa: E402

ACCOUNT = {"HARMONIC_USERNAME": "lee", "HARMONIC_PASSWORD": "pw", "HARMONIC_URL": "https://example.org"}


def h(data):
    return hashlib.sha256(data).hexdigest()


class FakeSite:
    """The web app's sync calls, as store.write_back does them: a write lands only over the version given; and its
    workout MP3s, as media.put keeps them: the newest KEEP by when each was made."""
    KEEP = 5

    def __init__(self, files=None, mp3s=None):
        self.files = {p: (1, b) for p, b in (files or {}).items()}   # path -> (version, bytes)
        self.mp3s = dict(mp3s or {})   # build id -> {"id", "name", "made_at", "body"}
        self.sent = []

    def audio(self):
        return self.KEEP, {b: {k: a[k] for k in ("id", "name", "made_at")} for b, a in self.mp3s.items()}

    def fetch_audio(self, mid):
        return next((a["body"] for a in self.mp3s.values() if a["id"] == mid), None)

    def send_audio(self, build_id, name, made_at, data):
        self.sent.append(build_id)
        self.mp3s[build_id] = {"id": f"m-{build_id}", "name": name, "made_at": made_at, "body": data}
        newest = sorted(self.mp3s, key=lambda b: websync._when(self.mp3s[b]["made_at"]), reverse=True)[:self.KEEP]
        self.mp3s = {b: a for b, a in self.mp3s.items() if b in newest}
        return build_id in self.mp3s

    def listing(self, since=None):
        self.listed = getattr(self, "listed", 0) + 1
        self.fingerprint = h(repr(sorted((p, v) for p, (v, _) in self.files.items())).encode())
        if since is not None and since == self.fingerprint:
            return None
        return {p: (v, h(b)) for p, (v, b) in self.files.items()}

    def read(self, paths):
        return {p: self.files[p] for p in paths if p in self.files}

    def write(self, changes):
        written, conflicts = {}, []
        for path, base, data in changes:
            have = self.files.get(path)
            if (have[0] if have else None) != base:
                conflicts.append(path)
            elif data is None:
                del self.files[path]
                written[path] = None
            else:
                self.files[path] = ((have[0] if have else 0) + 1, data)
                written[path] = self.files[path][0]
        self.fingerprint = h(repr(sorted((p, v) for p, (v, _) in self.files.items())).encode())
        return written, conflicts, []


class Plan(unittest.TestCase):
    def test_each_case(self):
        s = {"a": {"version": 1, "sha": "x"}, "b": {"version": 1, "sha": "x"}, "c": {"version": 1, "sha": "x"},
             "d": {"version": 1, "sha": "x"}, "e": {"version": 1, "sha": "x"}, "f": {"version": 1, "sha": "x"}}
        local = {"a": "y", "b": "x", "c": "y", "e": "x", "g": "n"}
        remote = {"a": (1, "x"), "b": (2, "z"), "c": (2, "z"), "d": (1, "x"), "f": (2, "w"), "h": (1, "m")}
        got = websync.plan(local, remote, s)
        self.assertEqual(got["push"], ["a", "g"])           # changed here; new here
        self.assertEqual(got["pull"], ["b", "f", "h"])      # changed there; deleted here but edited there; new there
        self.assertEqual(got["conflict"], ["c"])            # both changed
        self.assertEqual(got["delete_there"], ["d"])        # deleted here, untouched there
        self.assertEqual(got["delete_here"], ["e"])         # deleted there, untouched here
        self.assertEqual(websync.plan(local, remote, s, prefer="web")["pull"], ["b", "c", "f", "h"])
        self.assertIn("c", websync.plan(local, remote, s, prefer="local")["push"])
        # a first sync deletes nothing and calls a difference a conflict
        got = websync.plan({"a": "x", "b": "y", "c": "s"}, {"a": (1, "x"), "b": (1, "z"), "d": (3, "q")}, {})
        self.assertEqual((got["same"], got["conflict"], got["push"], got["pull"]), (["a"], ["b"], ["c"], ["d"]))
        self.assertEqual(got["delete_here"] + got["delete_there"], [])

    def test_never_synced(self):
        for rel in (".env", "keys.env", "workouts/w/Workout.mp3", "workouts/.audio-cache/x.json", "x.lock",
                    "workouts/.logs/W.log", "web/sync-state.json", "web/2026-10-31/me/log.md",
                    "coaches/.auditions/a.md", ".git/config", ".backup-2026/log.md", ".gitignore", "a.bundle",
                    "coaches/.archive/coach-x/sample.mp3", "coaches/coach-x/take.mp3",
                    "workouts/.logs/backup-remote.json"):
            self.assertTrue(websync.skipped(rel), rel)
        for rel in ("log.md", "workouts/w/w.draft.txt", "workouts/.logs/builds.jsonl", "coaches/coach-x/persona.md",
                    "workouts/research/told.jsonl", "coaches/coach-x/sample.mp3"):
            self.assertFalse(websync.skipped(rel), rel)


class Sync(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="hf-sync-")
        self.addCleanup(__import__("shutil").rmtree, self.home, True)
        with open(os.path.join(self.home, ".gitignore"), "w", encoding="utf-8") as f:
            f.write(".env\n")

    def put(self, rel, data):
        path = os.path.join(self.home, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def get(self, rel):
        path = os.path.join(self.home, *rel.split("/"))
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    def sync(self, site, **kw):
        kw.setdefault("keep_mp3", 5)
        return websync.sync(ACCOUNT, home=self.home, site=site, **kw)

    def test_both_ways_then_in_step(self):
        self.put("profile.md", b"me")
        self.put("notes.md", b"here")
        self.put(".env", b"SECRET=1")
        self.put("workouts/w/W.mp3", b"ID3")
        site = FakeSite({"notes.md": b"there", "workouts/w/w.draft.txt": b"draft"})
        got = self.sync(site)
        self.assertEqual((got["push"], got["pull"], got["conflict"]), (["profile.md"], ["workouts/w/w.draft.txt"], ["notes.md"]))
        self.assertEqual(site.files["profile.md"][1], b"me")
        self.assertNotIn(".env", site.files)
        self.assertNotIn("workouts/w/W.mp3", site.files)
        self.assertEqual(self.get("workouts/w/w.draft.txt"), b"draft")
        self.assertEqual(self.get("notes.md"), b"there")                    # the web app's copy wins
        aside = got["conflict_folder"]
        with open(os.path.join(aside, "notes.md"), "rb") as f:
            self.assertEqual(f.read(), b"here")                             # this computer's, kept beside it
        self.assertIn("web/", self.get(".gitignore").decode())             # never backed up
        got = self.sync(site)
        self.assertEqual(sum(len(got[k]) for k in ("push", "pull", "conflict", "delete_here", "delete_there")), 0)

    def test_nothing_changed_on_either_side_is_one_small_request(self):
        self.put("a.md", b"1")
        site = FakeSite({"b.md": b"2"})
        self.sync(site)
        reads = []
        site.read = lambda paths: reads.append(paths) or {}
        got = self.sync(site)
        self.assertEqual((got["push"], got["pull"], reads), ([], [], []))
        self.assertEqual(sorted(got["same"]), ["a.md", "b.md"])
        site.files["b.md"] = (9, b"3")                                     # changed there: a full sync again
        del site.read
        self.assertEqual(self.sync(site)["pull"], ["b.md"])
        self.put("a.md", b"edited")                                        # changed here: a full sync again
        self.assertEqual(self.sync(site)["push"], ["a.md"])

    def test_edits_and_deletes_travel(self):
        site = FakeSite({"a.md": b"1", "b.md": b"1", "c.md": b"1"})
        self.sync(site)
        self.put("a.md", b"2")                                            # edited here
        site.files["b.md"] = (2, b"2")                                    # edited there
        os.remove(os.path.join(self.home, "c.md"))                        # deleted here
        got = self.sync(site)
        self.assertEqual((got["push"], got["pull"], got["delete_there"]), (["a.md"], ["b.md"], ["c.md"]))
        self.assertEqual((site.files["a.md"][1], self.get("b.md")), (b"2", b"2"))
        self.assertNotIn("c.md", site.files)
        del site.files["a.md"]                                            # deleted there
        self.assertEqual(self.sync(site)["delete_here"], ["a.md"])
        self.assertIsNone(self.get("a.md"))
        os.remove(os.path.join(self.home, "b.md"))
        other = dict(ACCOUNT, HARMONIC_USERNAME="sam")
        with self.assertRaises(websync.errors.UsageError):   # another account: refused, nothing read or written
            websync.sync(other, home=self.home, site=site, keep_mp3=5)
        self.assertIn("b.md", site.files)
        got = websync.sync(other, home=self.home, site=site, dry_run=True, keep_mp3=5, switch_account=True)
        self.assertEqual((got["pull"], got["delete_there"]), (["b.md"], []))   # no record for sam: nothing deleted
        self.assertIsNone(self.get("b.md"))                                   # and a dry run changes nothing
        self.assertIn("b.md", site.files)

    def test_a_change_on_the_site_during_the_sync_waits(self):
        site = FakeSite({"a.md": b"1"})
        self.sync(site)
        self.put("a.md", b"2")
        real = site.write

        def racing(changes):
            site.files["a.md"] = (5, b"site")   # a turn saved it a moment before
            return real(changes)
        site.write = racing
        got = self.sync(site)
        self.assertEqual(got["lost"], ["a.md"])
        site.write = real
        self.assertEqual(self.sync(site)["conflict"], ["a.md"])            # the next sync sees both changed

    def test_a_site_naming_a_file_it_never_keeps_writes_nothing(self):
        self.put(".env", b"SECRET=mine")
        for rel in (".env", ".ENV", ".git/config", "web/sync-state.json", "a/../b.md", "./log.md", "a//b.md"):
            with self.subTest(rel=rel):
                site = FakeSite({"log.md": b"fine", rel: b"theirs"})
                with self.assertRaises(websync.errors.HarmonicFitnessError):
                    self.sync(site)
                self.assertEqual(self.get(".env"), b"SECRET=mine")
                self.assertIsNone(self.get("log.md"))                      # the whole sync stopped
                self.assertIsNone(self.get(".git/config"))
        site = FakeSite({"log.md": b"fine"})   # a read naming another file is refused
        site.read = lambda paths: {".env": (1, b"SECRET=theirs")}
        with self.assertRaises(websync.errors.HarmonicFitnessError):
            self.sync(site)
        self.assertEqual(self.get(".env"), b"SECRET=mine")
        with self.assertRaises(websync.errors.UsageError):   # credentials are needed
            websync.sync({}, home=self.home, site=FakeSite(), keep_mp3=5)

    def test_a_linked_folder_cant_send_a_write_outside(self):
        outside = tempfile.mkdtemp(prefix="hf-out-")
        self.addCleanup(__import__("shutil").rmtree, outside, True)
        try:
            os.symlink(outside, os.path.join(self.home, "workouts"), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system can't make a link here (Windows without the right)")
        with self.assertRaises(websync.errors.HarmonicFitnessError):
            self.sync(FakeSite({"workouts/w/w.draft.txt": b"draft"}))
        self.assertEqual(os.listdir(outside), [])



LOG = """+++
schema = 6
+++
# Workout log

## Sessions
- 2026-11-01 | 10 min | home | Coach A | squat | news | build: aaaaaa

## Feedback
"""


class ComputerKey(unittest.TestCase):
    """A linked computer signs every sync request with its key: no password, no session, no sign-out."""

    def test_the_key_signs_the_requests_and_a_revoked_one_says_what_to_do(self):
        sent = []

        class App(websync.webpull.App):
            def __init__(self, url, key=None):
                super().__init__(url, opener=object(), key=key)

            def _request(self, method, path, body=None, raw=None, content_type=None):
                sent.append((method, path))
                return (401, {}, b"{}") if self.key == "hfc_revoked" else (200, {}, b'{"username": "lee"}')
        account = {"HARMONIC_COMPUTER_KEY": "hfc_revoked", "HARMONIC_URL": "https://example.org"}
        with unittest.mock.patch.object(websync.webpull, "App", App):
            with self.assertRaises(websync.errors.UsageError) as e:
                websync.sync(account, home=tempfile.mkdtemp(prefix="hf-sync-"), keep_mp3=5)
        self.assertIn("keys paste computer", str(e.exception))
        self.assertEqual(sent, [("GET", "/api/me")])   # never a sign-in with a password
        headers = {}

        class Opener:
            def open(self, req, timeout=None):
                headers.update(req.headers)
                raise websync.webpull.urllib.error.URLError("stop")
        app = websync.webpull.App("https://example.org", opener=Opener(), key="hfc_x")
        with self.assertRaises(websync.errors.HarmonicFitnessError):
            app._request("GET", "/api/sync")
        self.assertEqual(headers.get("Authorization"), "Bearer hfc_x")
        self.assertNotIn("Cookie", headers)

    def test_unlinked_says_how_to_link(self):
        with self.assertRaises(websync.errors.UsageError) as e:
            websync.sync({"HARMONIC_URL": "https://example.org"}, home=tempfile.mkdtemp(prefix="hf-sync-"))
        self.assertIn("Link a computer", str(e.exception))


class IfLinked(unittest.TestCase):
    """The workout's own sync: nothing at all on a computer that isn't linked, and never a stop."""

    def run_main(self, account, sync=None):
        import contextlib
        import io
        out = io.StringIO()
        calls = []

        def fake(*a, **kw):
            calls.append(kw)
            if sync:
                raise sync
            return {k: [] for k in ("push", "pull", "delete_here", "delete_there", "conflict", "merged", "clashes",
                                    "refused", "lost", "renamed", "mp3_sent", "mp3_fetched", "mp3_removed",
                                    "mp3_unplaced", "mp3_too_old", "same")} | {"conflict_folder": None,
                                                                              "health_conflict": None}
        with unittest.mock.patch.object(websync.keys, "web_account", return_value=account), \
                unittest.mock.patch.object(websync, "sync", fake), \
                unittest.mock.patch.object(websync.paths, "WEB", False), \
                unittest.mock.patch.object(websync.paths, "REMOTE", False), contextlib.redirect_stdout(out):
            code = websync.main(["--if-linked"])
        return code, out.getvalue(), calls

    def test_not_linked_does_nothing_and_says_nothing(self):
        code, out, calls = self.run_main({"HARMONIC_URL": None})
        self.assertEqual((code, out, calls), (0, "", []))

    def test_a_sync_that_cant_run_never_stops_the_workout(self):
        code, out, calls = self.run_main({"HARMONIC_COMPUTER_KEY": "hfc_x"},
                                         sync=websync.errors.HarmonicFitnessError("Couldn't reach the web app."))
        self.assertEqual((code, len(calls)), (0, 1))
        self.assertIn("Didn't sync", out)

    def test_linked_syncs(self):
        code, _, calls = self.run_main({"HARMONIC_COMPUTER_KEY": "hfc_x"})
        self.assertEqual((code, len(calls)), (0, 1))
        self.assertNotIn("link", calls[0])   # never a one-time link: the key signs it


class Merges(unittest.TestCase):
    """A file changed on both sides comes together by its kind (tools/syncrules.py)."""
    setUp, put, get, sync = Sync.setUp, Sync.put, Sync.get, Sync.sync

    def agreed(self, files):
        """Both sides hold `files`, synced once."""
        for rel, data in files.items():
            self.put(rel, data)
        site = FakeSite(files)
        self.sync(site)
        return site

    def test_logs_keep_every_line_from_both_sides(self):
        site = self.agreed({"log.md": LOG.encode(), "workouts/research/told.jsonl": b'{"date": "2026-11-01", "title": "A"}\n'})
        self.put("log.md", LOG.replace("## Feedback", "- 2026-11-03 | 10 min | home | Coach A | lunge | news | build: cccccc\n\n## Feedback").encode())
        site.files["log.md"] = (5, LOG.replace("## Feedback", "- 2026-11-02 | 10 min | home | Coach A | row | news | build: bbbbbb\n\n## Feedback").encode())
        self.put("workouts/research/told.jsonl", b'{"date": "2026-11-01", "title": "A"}\n{"date": "2026-11-03", "title": "C"}\n')
        site.files["workouts/research/told.jsonl"] = (5, b'{"date": "2026-11-01", "title": "A", "keys": ["a"]}\n{"date": "2026-11-02", "title": "B"}\n')
        got = self.sync(site)
        self.assertEqual(sorted(got["merged"]), ["log.md", "workouts/research/told.jsonl"])
        self.assertEqual((got["conflict"], got["clashes"]), ([], []))
        log = self.get("log.md").decode()
        self.assertTrue(all(f"build: {b}" in log for b in ("aaaaaa", "bbbbbb", "cccccc")))
        self.assertLess(log.index("bbbbbb"), log.index("cccccc"))          # in date order
        self.assertEqual(site.files["log.md"][1].decode(), log)            # and the web app has the same
        told = self.get("workouts/research/told.jsonl").decode()
        self.assertEqual(told.count('"title": "A"'), 1)                   # the web app's richer copy of A, once
        self.assertIn('"keys"', told)
        self.assertIn('"C"', told)
        self.assertIn('"B"', told)

    def test_a_line_removed_on_one_side_stays_removed(self):
        two = LOG.replace("## Feedback", "- 2026-11-02 | 10 min | home | Coach A | row | news | build: bbbbbb\n\n## Feedback")
        site = self.agreed({"log.md": two.encode()})
        self.put("log.md", LOG.encode())                                   # deleted here (workouts delete)
        site.files["log.md"] = (5, two.replace("## Feedback", "- 2026-11-04 | 10 min | home | Coach A | run | news | build: dddddd\n\n## Feedback").encode())
        self.sync(site)
        log = self.get("log.md").decode()
        self.assertNotIn("bbbbbb", log)
        self.assertIn("dddddd", log)

    def test_settings_merge_one_by_one_and_the_web_app_wins_a_clash(self):
        base = b'+++\nschema = 6\nname = "Lee"\nexperience = "novice"\n+++\n# Profile\n\n## Basics\n- Lives near a park\n'
        site = self.agreed({"profile.md": base})
        self.put("profile.md", base.replace(b'"Lee"', b'"Lee R"').replace(b"novice", b"experienced"))
        site.files["profile.md"] = (5, base.replace(b"novice", b"advanced").replace(b"park", b"river"))
        got = self.sync(site)
        text = self.get("profile.md").decode()
        self.assertIn('name = "Lee R"', text)                              # changed here only
        self.assertIn("river", text)                                       # changed there only
        self.assertIn('experience = "advanced"', text)                     # both: the web app's
        self.assertEqual(len(got["clashes"]), 1)
        with open(os.path.join(got["conflict_folder"], "profile.md"), "rb") as f:
            self.assertIn(b"experienced", f.read())                       # this computer's kept aside

    def test_this_computers_own_settings_never_come_from_the_web_app(self):
        base = b'schema = 6\ndeliver_to = "~/Drive/Workouts"\nbed = "off"\n'
        site = self.agreed({"settings.toml": base})
        site.files["settings.toml"] = (5, b'schema = 6\ndeliver_to = "G:/Elsewhere"\nbed = "pulse"\n')
        self.sync(site)
        text = self.get("settings.toml").decode()
        self.assertIn('deliver_to = "~/Drive/Workouts"', text)
        self.assertIn('bed = "pulse"', text)

    def test_health_changed_on_both_sides_is_never_merged_and_stops_planning(self):
        import syncrules
        base = b"+++\nschema = 6\n+++\n# Health\n"
        site = self.agreed({"health.md": base})
        mine = base + b'\n[[limits]] area = "knee"\n'
        self.put("health.md", mine)
        site.files["health.md"] = (5, base + b"\nShoulder note.\n")
        got = self.sync(site)
        self.assertTrue(got["health_conflict"])
        self.assertEqual(self.get("health.md"), mine)                      # this computer's limit isn't lost
        self.assertEqual(site.files["health.md"][1], base + b"\nShoulder note.\n")   # nor the web app's
        self.assertIsNotNone(syncrules.open_health_conflict(self.home))
        got = self.sync(site)                                              # still waiting: nothing moves
        self.assertEqual(self.get("health.md"), mine)
        self.assertEqual(site.files["health.md"][1], base + b"\nShoulder note.\n")
        settled = mine + b"\nShoulder note.\n"                         # the listener says both hold
        self.put("health.md", settled)
        self.sync(site, settled_health=True)
        self.assertEqual(site.files["health.md"][1], settled)
        self.assertIsNone(syncrules.open_health_conflict(self.home))

    def test_a_different_workout_under_the_same_name_is_renamed_before_it_goes(self):
        import json
        site = self.agreed({"workouts/2026-12-01-strength-25-2/2026-12-01-strength-25-2.draft.txt": b"taken too"})
        stem = "2026-12-01-strength-25"
        self.put(f"workouts/{stem}/{stem}.draft.txt", b"mine")
        self.put(f"workouts/{stem}/{stem}.menu.json", b"{}")
        self.put(f"workouts/{stem}/W.build.json", json.dumps(
            {"build_id": "abcdef123456", "draft": f"me/workouts/{stem}/{stem}.draft.txt",
             "out": f"me/workouts/{stem}/W.mp3"}).encode())
        site.files[f"workouts/{stem}/{stem}.draft.txt"] = (1, b"theirs")
        with self.subTest("a dry run says so and moves nothing"):
            got = self.sync(site, dry_run=True)
            self.assertEqual(got["renamed"], [(stem, f"{stem}-3")])
            self.assertEqual((got["conflict"], got["merged"]), ([], []))
            self.assertEqual(self.get(f"workouts/{stem}/{stem}.draft.txt"), b"mine")
        got = self.sync(site)
        new = f"{stem}-3"   # -2 is taken on the web app
        self.assertEqual(got["renamed"], [(stem, new)])
        self.assertEqual(self.get(f"workouts/{stem}/{stem}.draft.txt"), b"theirs")      # the web app's, here too
        self.assertEqual(site.files[f"workouts/{new}/{new}.draft.txt"][1], b"mine")    # this computer's, both sides
        self.assertIn(f"workouts/{new}/{new}.menu.json", site.files)
        rec = json.loads(self.get(f"workouts/{new}/W.build.json"))
        self.assertEqual(rec["draft"], f"me/workouts/{new}/{new}.draft.txt")
        self.assertEqual(rec["out"], f"me/workouts/{new}/W.mp3")
        self.assertEqual(self.sync(site)["renamed"], [])

    def test_the_same_workout_edited_on_both_sides_is_never_renamed(self):
        stem = "2026-12-01-strength-25"
        site = self.agreed({f"workouts/{stem}/{stem}.draft.txt": b"v1"})
        self.put(f"workouts/{stem}/{stem}.draft.txt", b"v2 here")
        site.files[f"workouts/{stem}/{stem}.draft.txt"] = (5, b"v2 there")
        got = self.sync(site)
        self.assertEqual(got["renamed"], [])
        self.assertEqual(got["conflict"], [f"workouts/{stem}/{stem}.draft.txt"])   # one workout: the web app's wins

    def test_a_setting_whose_comment_alone_differs_is_no_clash(self):
        import syncrules
        clashes = []
        out = syncrules.merge_toml(None, '# old words\nschema = 6\nbed = "off"\n', '# new words\nschema = 6\nbed = "off"\n',
                                   clashes, "settings.toml")
        self.assertEqual(clashes, [])
        self.assertIn("# new words", out)

    def test_the_merge_rules_never_lose_a_line_on_a_first_sync(self):
        self.put("workouts/research/interests.jsonl", b'{"a": 1}\n{"b": 2}\n')
        site = FakeSite({"workouts/research/interests.jsonl": b'{"a": 1}\n{"c": 3}\n'})
        self.sync(site)
        got = self.get("workouts/research/interests.jsonl").decode()
        self.assertTrue(all(x in got for x in ('"a"', '"b"', '"c"')))


class Audio(unittest.TestCase):
    """The workout MP3s: the newest five across both sides, by build, and only what's held elsewhere removed here."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="hf-sync-")
        self.addCleanup(__import__("shutil").rmtree, self.home, True)

    def build(self, n, mp3=True, delivered=True, reason=""):
        """A workout build made on day n of November, its record and (with `mp3`) its MP3."""
        import json
        folder = os.path.join(self.home, "workouts", f"2026-11-{n:02d}-general-25")
        os.makedirs(folder, exist_ok=True)
        name = f"Workout 2026-11-{n:02d} General 25 min"
        rec = {"build_id": f"{n:012x}", "started_at": f"2026-11-{n:02d}T07:00:00-05:00",
               "delivered_to": ["/drive"] if delivered else [], "reason": reason}
        with open(os.path.join(folder, name + ".build.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f)
        if mp3:
            with open(os.path.join(folder, name + ".mp3"), "wb") as f:
                f.write(b"ID3" + bytes([n]))
        return rec["build_id"], os.path.join(folder, name + ".mp3")

    def sync(self, site, **kw):
        kw.setdefault("keep_mp3", 5)
        return websync.sync(ACCOUNT, home=self.home, site=site, **kw)

    def test_the_newest_five_both_ways_and_older_ones_go_only_when_held_elsewhere(self):
        mine = [self.build(n) for n in range(1, 5)]                        # four made here, delivered
        theirs = {}
        for n in (5, 6, 7):                                                # three made on the site
            b, path = self.build(n, mp3=False, delivered=False, reason=websync.workouts.WEB_CLIENT_KEPT)
            theirs[b] = {"id": f"m{n}", "name": f"Workout {n}", "made_at": f"2026-11-{n:02d}T12:30:00+00:00",
                         "body": b"ID3site" + bytes([n])}
        site = FakeSite(mp3s=theirs)
        with self.subTest("a dry run says and does nothing"):
            got = self.sync(site, dry_run=True)
            self.assertEqual(len(got["mp3_sent"]) + len(got["mp3_fetched"]), 5)
            self.assertEqual(site.sent, [])
        got = self.sync(site)
        self.assertEqual(sorted(site.sent), [mine[2][0], mine[3][0]])     # the newest five: days 3 to 7
        self.assertEqual(len(got["mp3_fetched"]), 3)
        for n in (5, 6, 7):
            self.assertTrue(os.path.isfile(os.path.join(self.home, "workouts", f"2026-11-{n:02d}-general-25",
                                                        f"Workout 2026-11-{n:02d} General 25 min.mp3")))
        self.assertEqual([os.path.isfile(p) for _, p in mine], [False, False, True, True])   # delivered, so removed
        self.assertEqual(len(got["mp3_removed"]), 2)
        with self.subTest("then in step"):
            got = self.sync(site)
            self.assertEqual((got["mp3_sent"], got["mp3_fetched"], got["mp3_removed"]), ([], [], []))

    def test_an_mp3_that_never_reached_a_delivery_folder_is_never_removed(self):
        undelivered = [self.build(n, delivered=False) for n in range(1, 8)]
        self.sync(FakeSite())
        self.assertTrue(all(os.path.isfile(p) for _, p in undelivered))

    def test_none_kept_here_sends_and_fetches_nothing(self):
        self.build(1)
        site = FakeSite(mp3s={"00000000000f": {"id": "m", "name": "W", "made_at": "2026-11-20T10:00:00+00:00",
                                                "body": b"ID3"}})
        got = self.sync(site, keep_mp3=0)
        self.assertEqual((site.sent, got["mp3_fetched"]), ([], []))

    def test_a_site_mp3_with_no_build_record_here_is_left_unplaced(self):
        site = FakeSite(mp3s={"00000000000f": {"id": "m", "name": "W", "made_at": "2026-11-20T10:00:00+00:00",
                                                "body": b"ID3"}})
        got = self.sync(site)
        self.assertEqual((got["mp3_fetched"], got["mp3_unplaced"]), ([], ["W"]))


class KeepSetting(unittest.TestCase):
    def test_unset_keeps_five_only_once_this_computer_syncs(self):
        import context
        p = context.Profile({}, "")
        self.assertEqual((context.keep_mp3(p, syncing=False), context.keep_mp3(p, syncing=True)), (0, 5))
        self.assertEqual(context.keep_mp3(context.Profile({"keep_mp3": 2}, ""), syncing=True), 2)
        with self.assertRaises(context.errors.ContextError):
            context.keep_mp3(context.Profile({"keep_mp3": -1}, ""))
        self.assertGreater(context.keep_mp3(context.Profile({"keep_mp3": "all"}, "")), 10 ** 5)   # every recording
        self.assertEqual(context.scalar_problems({"keep_mp3": "All"}), [])
        self.assertEqual(len(context.scalar_problems({"keep_mp3": "most"})), 1)

    def test_where_a_build_was_made(self):
        import json
        import context
        import workoutlog
        import workouts
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
        import helpers
        d = tempfile.mkdtemp(prefix="hf-made-")
        self.addCleanup(__import__("shutil").rmtree, d, True)
        mine = os.path.join(d, "this-computer.toml")
        with open(mine, "w", encoding="utf-8") as f:
            f.write('name = "Kitchen   Mac"\n')
        self.assertEqual(context.computer_name(mine), "Kitchen Mac")
        self.assertTrue(context.computer_name(os.path.join(d, "none.toml")))   # the computer's own name, else a word
        with helpers.home(d):
            for stem, rec in (("a", {"build_id": "aaaaaa", "built_on": "Kitchen Mac"}),
                              ("b", {"build_id": "bbbbbb", "reason": workouts.WEB_CLIENT_KEPT}),   # an older web build
                              ("c", {"build_id": "cccccc"})):                                    # an older local one
                os.makedirs(os.path.join(d, "workouts", stem))
                with open(os.path.join(d, "workouts", stem, "W.build.json"), "w", encoding="utf-8") as f:
                    json.dump(rec, f)
            self.assertEqual([workoutlog.built_on(b) for b in ("aaaaaa", "bbbbbb", "cccccc", "dddddd")],
                             ["Kitchen Mac", "web", None, None])


if __name__ == "__main__":
    unittest.main()
