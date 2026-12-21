"""The worker's failure lines say where, never what was in hand (0.76.0)."""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import log  # noqa: E402


def _inner(words):
    raise ValueError(words)


def _outer(words):
    _inner(words)


class Failure(unittest.TestCase):
    def test_the_frames_are_logged_and_the_message_never(self):
        try:
            _outer("my left knee hurts, Sam")
        except ValueError as e:
            out = io.StringIO()
            with redirect_stderr(out):
                log.failure("job 7 stopped", e)
        raw = out.getvalue()
        self.assertEqual(raw.count("\n"), 1)
        entry = json.loads(raw)
        self.assertEqual((entry["level"], entry["exc"]), ("error", "ValueError"))
        line = entry["msg"]
        self.assertTrue(line.startswith("worker: job 7 stopped: ValueError ["), line)
        self.assertIn("web/webtests/test_log.py:", line)
        self.assertIn("_outer > web/webtests/test_log.py:", line)
        self.assertTrue(line.rstrip().endswith("_inner]"), line)
        self.assertNotIn("knee", raw)
        self.assertNotIn("Sam", raw)

    def test_a_bound_job_follows_its_lines_and_reaches_the_engine(self):
        from webapp import engine
        out = io.StringIO()
        with redirect_stderr(out), log.bound(req="abcd1234", job=7):
            log.event("worker: something")
            env = engine._env("/tmp/x", {})
        entry = json.loads(out.getvalue())
        self.assertEqual((entry["req"], entry["job"]), ("abcd1234", 7))
        self.assertEqual(env["HARMONICFITNESS_JOB_ID"], "7")
        self.assertNotIn("HARMONICFITNESS_JOB_ID", engine._env("/tmp/x", {}))


if __name__ == "__main__":
    unittest.main()
