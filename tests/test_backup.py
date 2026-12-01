"""`./harmonicfitness backup`: commit and push the context folder when it's its own repo.
Local repos and a bare remote only; no network."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import backup  # noqa: E402
import cli  # noqa: E402
import paths  # noqa: E402


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def new_repo(path):
    os.makedirs(path, exist_ok=True)
    git(path, "init", "-q")
    git(path, "config", "user.name", "Test")
    git(path, "config", "user.email", "test@example.com")
    git(path, "config", "commit.gpgsign", "false")


def run(home, message="Workout", push=True):
    out = io.StringIO()   # both streams: a refusal goes to stderr
    with redirect_stdout(out), redirect_stderr(out):
        code = backup.backup(home, message, push=push)
    return code, out.getvalue()


@unittest.skipUnless(shutil.which("git"), "git not installed")
class Backup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.home = os.path.join(self.tmp, "me")
        shutil.copytree(paths.EXAMPLE, self.home)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_not_its_own_repo_changes_nothing(self):
        new_repo(self.tmp)                      # an outer repo, like the engine's
        code, out = run(self.home)
        self.assertEqual(code, cli.OK)
        self.assertIn("isn't its own git repo", out)
        self.assertEqual(git(self.tmp, "status", "--porcelain").count("me/"), 1)   # still untracked
        with self.assertRaises(subprocess.CalledProcessError):
            git(self.tmp, "rev-parse", "HEAD")  # nothing was committed to the outer repo

    def test_commits_and_pushes_leaving_out_clips_and_mp3s(self):
        new_repo(self.home)
        remote = os.path.join(self.tmp, "remote.git")
        git(self.tmp, "init", "-q", "--bare", remote)
        git(self.home, "remote", "add", "origin", remote)
        cache = os.path.join(self.home, "workouts", ".audio-cache")
        os.makedirs(cache)
        for name in ("abc.pcm", "voice-pace.json"):
            open(os.path.join(cache, name), "w", encoding="utf-8").close()
        open(os.path.join(self.home, "workouts", "Workout.mp3"), "w", encoding="utf-8").close()

        code, out = run(self.home, "Workout 2026-10-22 Legs 30 min")
        self.assertEqual(code, cli.OK, out)
        self.assertIn("Pushed to origin", out)
        pushed = git(remote, "ls-tree", "-r", "--name-only", "HEAD").split()
        self.assertIn("profile.md", pushed)
        self.assertIn("workouts/.audio-cache/voice-pace.json", pushed)
        self.assertNotIn("workouts/.audio-cache/abc.pcm", pushed)
        self.assertNotIn("workouts/Workout.mp3", pushed)
        self.assertIn("Workout 2026-10-22 Legs 30 min", git(remote, "log", "-1", "--format=%s"))

        code, out = run(self.home)              # again, with nothing changed
        self.assertEqual(code, cli.OK, out)
        self.assertIn("Nothing new to commit", out)

    def test_no_remote_commits_locally(self):
        new_repo(self.home)
        code, out = run(self.home)
        self.assertEqual(code, cli.OK, out)
        self.assertIn("No remote", out)
        self.assertEqual(git(self.home, "status", "--porcelain"), "")

    def test_any_env_file_is_refused(self):
        new_repo(self.home)
        for name in ("keys.env", ".env.bak"):
            with open(os.path.join(self.home, name), "w", encoding="utf-8") as f:
                f.write("FISH_AUDIO_API_KEY=x\n")
        code, out = run(self.home, push=False)
        self.assertEqual(code, cli.ISSUES)
        self.assertIn("keys.env", out)
        self.assertIn(".env.bak", out)
        with self.assertRaises(subprocess.CalledProcessError):
            git(self.home, "rev-parse", "HEAD")   # nothing committed

    def test_a_key_file_backed_up_before_is_refused(self):
        new_repo(self.home)
        with open(os.path.join(self.home, "keys.env"), "w", encoding="utf-8") as f:
            f.write("FISH_AUDIO_API_KEY=x\n")
        git(self.home, "add", "-f", "keys.env")
        git(self.home, "commit", "-q", "-m", "by hand")
        code, out = run(self.home, push=False)
        self.assertEqual(code, cli.ISSUES)
        self.assertIn("keys.env", out)
        self.assertIn("git rm --cached", out)

    def test_a_failed_add_is_never_nothing_to_commit(self):
        new_repo(self.home)
        open(os.path.join(self.home, ".git", "index.lock"), "wb").close()   # a git that died mid-way left it
        with self.assertRaises(backup.errors.HarmonicFitnessError) as got:
            run(self.home, push=False)
        self.assertIn("couldn't stage the changes", str(got.exception))

    def test_a_git_that_hangs_gives_up(self):
        with mock.patch.object(backup.subprocess, "run", side_effect=subprocess.TimeoutExpired(["git"], 60)):
            out = backup.git(self.home, "add", "-A")
        self.assertEqual(out.returncode, 1)
        self.assertIn("no answer from git add in 60 seconds", out.stderr)

    def test_a_public_or_unconfirmed_github_remote_is_never_pushed_to(self):
        """Public: refused. GitHub silent: refused unless --unverified, then remembered for that remote only; a
        private verdict is remembered too; a remembered remote that turned public is refused."""
        new_repo(self.home)
        git(self.home, "add", "-A")
        git(self.home, "commit", "-q", "-m", "first")
        git(self.home, "remote", "add", "origin", "https://github.com/someone/harmonicfitness-me.git")
        done = subprocess.CompletedProcess([], 0, "", "")
        nothing_new = mock.patch.object(backup, "bring_in", return_value=(cli.OK, ""))   # no network: nothing to fetch
        nothing_new.start()
        self.addCleanup(nothing_new.stop)
        with mock.patch.object(backup, "_push", return_value=done) as pushed:
            with mock.patch.object(backup, "visibility", return_value="PUBLIC") as seen:
                code, out = run(self.home)
            seen.assert_called_once_with("someone/harmonicfitness-me")
            self.assertEqual(code, cli.ISSUES)
            self.assertIn("is public", out)
            self.assertFalse(pushed.called)
            with mock.patch.object(backup, "visibility", return_value=None):
                code, out = run(self.home)
                self.assertEqual(code, cli.ISSUES)
                self.assertIn("couldn't confirm", out)
                self.assertIn("--unverified", out)
                self.assertFalse(pushed.called)
                with redirect_stdout(io.StringIO()):
                    code = backup.backup(self.home, "Workout", push=True, unverified=True)
                self.assertEqual(code, cli.OK)
                self.assertTrue(pushed.called)
                pushed.reset_mock()
                code, out = run(self.home)   # remembered: the next plain run pushes without asking again
                self.assertEqual(code, cli.OK, out)
                self.assertTrue(pushed.called)
            pushed.reset_mock()
            with mock.patch.object(backup, "visibility", return_value="PUBLIC"):   # remembered, then turned public
                code, out = run(self.home)
            self.assertEqual(code, cli.ISSUES)
            self.assertIn("is public", out)
            self.assertFalse(pushed.called)
            git(self.home, "remote", "set-url", "origin", "https://github.com/someone/another-repo.git")
            with mock.patch.object(backup, "visibility", return_value=None):
                self.assertEqual(run(self.home)[0], cli.ISSUES)   # another remote: not remembered
            with mock.patch.object(backup, "visibility", side_effect=["PRIVATE", None]):
                self.assertEqual(run(self.home)[0], cli.OK)   # GitHub said private
                self.assertEqual(run(self.home)[0], cli.OK)   # GitHub silent: remembered

    def serve(self, status, body):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *a):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)   # cleanups run last first: shut down, then close the socket
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}/repos/"

    def test_visibility_without_gh(self):
        """Without gh (Claude Code on the web), GitHub's API still says whether a repo is public."""
        with mock.patch.object(backup.shutil, "which", return_value=None):
            with mock.patch.object(backup, "API", self.serve(200, '{"private": false, "visibility": "public"}')):
                self.assertEqual(backup.visibility("x/harmonicfitness-me"), "PUBLIC")
            with mock.patch.object(backup, "API", self.serve(404, '{"message": "Not Found"}')):
                self.assertIsNone(backup.visibility("x/harmonicfitness-me"))

    def test_a_push_that_hangs_gives_up(self):
        with mock.patch.object(backup.subprocess, "run", side_effect=subprocess.TimeoutExpired(["git"], 1)):
            out = backup._push(self.home, ["push"])
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("no answer", out.stderr)

    def test_a_token_authenticates_the_api_read(self):
        seen = {}

        class Answer:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"private": true, "visibility": "private"}'

        def fake_urlopen(req, timeout=None):
            seen["auth"] = req.get_header("Authorization")
            return Answer()
        import types
        with mock.patch.dict(os.environ, {"GH_TOKEN": "ghp_test_token"}), \
                mock.patch.object(backup.net, "opener", lambda follow: types.SimpleNamespace(open=fake_urlopen)):
            self.assertEqual(backup._api_visibility("x/harmonicfitness-me"), "PRIVATE")
        self.assertEqual(seen["auth"], "Bearer ghp_test_token")

    def test_git_never_waits_on_a_credential_prompt(self):
        with mock.patch.object(backup.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], 0, "", "")) as run_:
            backup.git(self.home, "status")
        self.assertEqual(run_.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(run_.call_args.kwargs["env"]["GIT_SSH_COMMAND"], "ssh -o BatchMode=yes")   # nor on ssh's
        with mock.patch.dict(os.environ, {"GIT_SSH_COMMAND": "ssh -i ~/.ssh/other"}), \
                mock.patch.object(backup.subprocess, "run",
                                  return_value=subprocess.CompletedProcess([], 0, "", "")) as run_:
            backup.git(self.home, "status")
        self.assertEqual(run_.call_args.kwargs["env"]["GIT_SSH_COMMAND"], "ssh -i ~/.ssh/other")   # the listener's own


    def test_github_slug(self):
        self.assertEqual(backup.github_slug("https://github.com/RNC/harmonicfitness-me.git\n"), "RNC/harmonicfitness-me")
        self.assertEqual(backup.github_slug("git@github.com:RNC/harmonicfitness-me.git"), "RNC/harmonicfitness-me")
        self.assertEqual(backup.github_slug("https://github.com/RNC/harmonicfitness-me"), "RNC/harmonicfitness-me")
        self.assertIsNone(backup.github_slug("/srv/git/me.git"))


@unittest.skipUnless(shutil.which("git"), "git not installed")
class TwoComputers(unittest.TestCase):
    """Two computers sharing a private repo and no web account: backup brings in the other's changes, merged by kind."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.remote = os.path.join(self.tmp, "remote.git")
        git(self.tmp, "init", "-q", "--bare", self.remote)
        self.a = os.path.join(self.tmp, "a")
        shutil.copytree(paths.EXAMPLE, self.a)
        new_repo(self.a)
        git(self.a, "remote", "add", "origin", self.remote)
        self.unlinked = mock.patch("websync.linked", return_value=False)
        self.unlinked.start()
        self.addCleanup(self.unlinked.stop)
        self.assertEqual(run(self.a)[0], cli.OK)
        self.b = os.path.join(self.tmp, "b")
        git(self.tmp, "clone", "-q", self.remote, self.b)
        for k, v in (("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false")):
            git(self.b, "config", k, v)

    def add(self, home, rel, text):
        path = os.path.join(home, rel)
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)

    def read(self, home, rel):
        with open(os.path.join(home, rel), encoding="utf-8") as f:
            return f.read()

    def test_each_computers_logs_come_together(self):
        self.add(self.a, "workouts/research/told.jsonl", '{"date": "2026-12-01", "title": "From A"}\n')
        self.assertEqual(run(self.a)[0], cli.OK)
        self.add(self.b, "workouts/research/told.jsonl", '{"date": "2026-12-01", "title": "From B"}\n')
        code, out = run(self.b)
        self.assertEqual(code, cli.OK, out)
        self.assertIn("Brought in", out)
        told = self.read(self.b, "workouts/research/told.jsonl")
        self.assertIn("From A", told)
        self.assertIn("From B", told)
        self.assertEqual(run(self.a)[0], cli.OK)                          # and A gets B's
        self.assertIn("From B", self.read(self.a, "workouts/research/told.jsonl"))

    def test_health_changed_on_both_is_never_merged_or_pushed_until_settled(self):
        import syncrules
        self.add(self.a, "health.md", "\nLeft knee: delicate.\n")
        self.assertEqual(run(self.a)[0], cli.OK)
        self.add(self.b, "health.md", "\nRight shoulder: delicate.\n")
        code, out = run(self.b)
        self.assertEqual(code, cli.ISSUES, out)
        self.assertIn("health.md changed here and on another computer", out)
        self.assertIn("Right shoulder", self.read(self.b, "health.md"))       # B's limit isn't lost
        self.assertNotIn("Right shoulder", git(self.remote, "show", "HEAD:health.md"))   # nor pushed over A's
        self.assertIsNotNone(syncrules.open_health_conflict(self.b))       # and no workout is planned
        self.assertEqual(run(self.b)[0], cli.ISSUES)                       # still waiting
        self.add(self.b, "health.md", "Left knee: delicate.\n")           # the listener: both hold
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = backup.backup(self.b, "Settled", settled=True)
        self.assertEqual(code, cli.OK, out.getvalue())
        pushed = git(self.remote, "show", "HEAD:health.md")
        self.assertIn("Right shoulder", pushed)
        self.assertIn("Left knee", pushed)
        self.assertIsNone(syncrules.open_health_conflict(self.b))

    def test_a_file_no_rule_merges_takes_the_other_computers_and_keeps_this_ones_aside(self):
        os.makedirs(os.path.join(self.a, "workouts", "w"))
        self.add(self.a, "workouts/w/w.draft.txt", "first\n")
        self.assertEqual(run(self.a)[0], cli.OK)
        self.assertEqual(run(self.b)[0], cli.OK)                           # B has it
        with open(os.path.join(self.a, "workouts/w/w.draft.txt"), "w", encoding="utf-8") as f:
            f.write("A's\n")
        self.assertEqual(run(self.a)[0], cli.OK)
        with open(os.path.join(self.b, "workouts/w/w.draft.txt"), "w", encoding="utf-8") as f:
            f.write("B's\n")
        code, out = run(self.b)
        self.assertEqual(code, cli.OK, out)
        self.assertEqual(self.read(self.b, "workouts/w/w.draft.txt"), "A's\n")
        aside = [os.path.join(r, n) for r, _, ns in os.walk(os.path.join(self.b, "web")) for n in ns]
        self.assertEqual(len(aside), 1)
        with open(aside[0], encoding="utf-8") as f:
            self.assertEqual(f.read(), "B's\n")

    def test_a_computer_linked_to_the_web_app_only_pushes(self):
        self.add(self.a, "workouts/research/told.jsonl", '{"date": "2026-12-01", "title": "From A"}\n')
        self.assertEqual(run(self.a)[0], cli.OK)
        self.add(self.b, "workouts/research/told.jsonl", '{"date": "2026-12-01", "title": "From B"}\n')
        with mock.patch("websync.linked", return_value=True):
            code, out = run(self.b)
        self.assertNotIn("Brought in", out)
        self.assertNotIn("From A", self.read(self.b, "workouts/research/told.jsonl"))   # the web app brings it


class Template(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git") and os.path.isdir(os.path.join(ROOT, ".git")), "not a git checkout")
    def test_every_template_file_is_committed(self):
        """The template's own .gitignore keeps a listener's per-computer files out of their backup; it must never
        keep the template's files out of the engine (0.101.0 shipped without this-computer.toml at first)."""
        tracked = set(git(ROOT, "ls-files", "-z", "me.example").split("\0"))
        on_disk = {os.path.relpath(os.path.join(r, n), ROOT).replace(os.sep, "/")
                   for r, _, names in os.walk(paths.EXAMPLE) for n in names if n != ".DS_Store"}
        self.assertEqual(sorted(on_disk - tracked), [])


    def test_example_gitignore_keeps_the_pace_and_drops_clips(self):
        with open(os.path.join(paths.EXAMPLE, ".gitignore"), encoding="utf-8") as f:
            lines = f.read().split("\n")
        for rule in ("workouts/.audio-cache/*", "!workouts/.audio-cache/voice-pace.json", "*.mp3"):
            self.assertIn(rule, lines)

    def test_the_computers_note_of_its_private_remote_is_never_pushed(self):
        """backup.py's own note (0.77.2): the template leaves it out, and setup adds the rule to an older folder's."""
        rule = "workouts/.logs/backup-remote.json"
        with open(os.path.join(paths.EXAMPLE, ".gitignore"), encoding="utf-8") as f:
            self.assertIn(rule, f.read().split("\n"))
        with open(os.path.join(paths.ROOT, "tools", "setup.sh"), encoding="utf-8") as f:
            self.assertIn(f"grep -qxF '{rule}'", f.read())
        self.assertTrue(backup._memory_path("/h").replace(os.sep, "/").endswith(rule))


if __name__ == "__main__":
    unittest.main()
