"""The Logs page's calls (webapp/workouts.py), against the real engine in a temporary folder, no database;
and, with one, the routes."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import folder, store, workouts  # noqa: E402
from webtests import test_api  # noqa: E402
from webtests.dbcase import enqueue  # noqa: E402
from webtests.test_api import ROOT  # noqa: E402

LINE = "- 2026-10-30 | 15 min | home | Coach Reed | easy spin | Sixers | format: intervals | build: ccc333\n"
STEM = "workouts/2026-10-30-conditioning-15"


def listener_files() -> dict[str, bytes]:
    files = dict(folder.seed(ROOT))
    log = files["log.md"].decode().replace("## Sessions\n", "## Sessions\n\n" + LINE, 1)
    files["log.md"] = log.encode()
    files[f"{STEM}/Workout.build.json"] = json.dumps({"build_id": "ccc333",
                                                      "draft": "/tmp/old/me/x.draft.txt"}).encode()
    files[f"{STEM}/Workout.txt"] = b"Evening. Fifteen minutes on the bike.\n"
    files[f"{STEM}/2026-10-30-conditioning-15.draft.txt"] = b"movements: easy spin\n"
    return files


class Calls(unittest.TestCase):
    def test_refusals_and_all_is_never_a_workout(self):
        files = listener_files()
        for call, args in ((workouts.script, ("zzz999",)), (workouts.rate, ("ccc333", "great")),
                           (workouts.add_feedback, ("ccc333", "   ")), (workouts.delete, ("../x",))):
            with self.subTest(call=call.__name__), self.assertRaises(workouts.Refused):
                call(ROOT, files, *args)
        for ref in ("all", "ALL", "All"):
            for call, args in ((workouts.delete, (ref,)), (workouts.rate, (ref, "positive")),
                               (workouts.add_feedback, (ref, "fine")), (workouts.script, (ref,))):
                with self.subTest(ref=ref, call=call.__name__), self.assertRaises(workouts.Refused):
                    call(ROOT, files, *args)
        self.assertEqual(len(workouts.listing(ROOT, files)), 1)

    def test_an_engine_crash_never_reaches_the_page(self):
        from unittest import mock
        crash = workouts.engine.Result(70, "", "Traceback (most recent call last):\nKeyError: 'my knee'\n")
        with mock.patch.object(workouts.engine, "run", return_value=crash):
            with self.assertRaises(workouts.Refused) as got:
                workouts.listing(ROOT, listener_files())
        self.assertEqual((str(got.exception), got.exception.kind), (workouts.DIDNT_WORK, "failed"))


class Routes(test_api.ApiCase):
    def test_feedback_is_saved_and_queues_one_enrichment(self):
        _, uk = self.signed_in()
        store.write_back(self.conn, uk, listener_files(), {})
        self.conn.commit()
        r = self.client.post("/api/workouts/ccc333/feedback", json={"text": "too long"}, headers=self.origin())
        self.assertEqual(r.status_code, 202)
        self.assertIsInstance(r.json()["job_id"], int)
        self.assertEqual(self.conn.execute("select count(*) from jobs where kind = 'enrich'").fetchone()[0], 1)
        self.conn.rollback()

    def test_feedback_counts_only_enrichment_in_the_queue_and_is_saved_when_it_is_full(self):
        from webapp import jobs
        _, uk = self.signed_in()
        store.write_back(self.conn, uk, listener_files(), {})
        self.conn.commit()
        for _ in range(jobs.MAX_QUEUED):   # turns waiting don't hold feedback back: it runs in a lane of its own
            enqueue(self.conn, uk, "turn", {})
        r = self.client.post("/api/workouts/ccc333/feedback", json={"text": "too long"}, headers=self.origin())
        self.assertEqual((r.status_code, r.json()["queued"]), (202, True))
        for _ in range(jobs.MAX_QUEUED - 1):
            enqueue(self.conn, uk, "enrich", {})
        r = self.client.post("/api/workouts/ccc333/feedback", json={"text": "and loud"}, headers=self.origin())
        self.assertEqual((r.status_code, r.json()), (202, {"job_id": None, "queued": False}))
        self.assertIn("and loud", self.client.get("/api/workouts").text + str(store.read_all(self.conn, uk)))
        self.conn.rollback()

    def test_a_workout_that_isnt_there_is_404_by_the_engines_kind_not_its_words(self):
        _, uk = self.signed_in()
        store.write_back(self.conn, uk, listener_files(), {})
        self.conn.commit()
        r = self.client.get("/api/workouts/fff999/script")
        self.assertEqual((r.status_code, r.json()["code"]), (404, "not_found"))
        self.assertIn("no logged workout", r.json()["detail"])

    def test_a_script_downloads_as_a_file_and_the_list_says_where_it_was_made(self):
        _, uk = self.signed_in()
        files = listener_files()
        files[f"{STEM}/Workout.build.json"] = json.dumps({"build_id": "ccc333", "built_on": "Kitchen Mac"}).encode()
        store.write_back(self.conn, uk, files, {})
        self.conn.commit()
        r = self.client.get("/api/workouts/ccc333/script", params={"download": 1})
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r.headers["content-disposition"])
        self.assertIn("Fifteen minutes on the bike", r.text)
        self.assertEqual(self.other_client().get("/api/workouts/ccc333/script?download=1").status_code, 401)
        self.assertEqual(self.client.get("/api/workouts").json()["workouts"][0]["built_on"], "Kitchen Mac")

    def test_a_deleted_workout_takes_its_mp3_with_it(self):
        from webapp import media, minutes
        _, uk = self.signed_in()
        store.write_back(self.conn, uk, listener_files(), {})
        mp3 = bytes(range(256)) * 40
        mine = media.put(self.conn, uk, "Workout", mp3, build_id="ccc333")
        other = media.put(self.conn, uk, "Another", mp3, build_id="ddd444")
        minutes.grant(self.conn, uk.user_id, 40, "gift")
        script = minutes.tag(uk, STEM.split("/")[-1])
        minutes.hold(self.conn, uk.user_id, 1, 15, script)
        minutes.keep(self.conn, uk.user_id, 1)
        self.assertEqual(minutes.owed(self.conn, uk.user_id, script, 15), 0)
        self.conn.commit()
        r = self.client.delete("/api/workouts/ccc333", headers=self.origin())
        self.assertEqual(r.status_code, 204, r.text)
        kept = media.kept_workouts(self.conn, uk)
        self.assertNotIn("ccc333", kept)
        self.assertIn("ddd444", kept)
        self.assertEqual(minutes.owed(self.conn, uk.user_id, script, 15), 15)   # its name earns no free recording
        self.assertEqual(media.gone(self.conn, uk, [{"audio": mine}, {"audio": other}]), {mine["id"]})
        self.conn.rollback()

    def test_the_logs_routes_need_a_session_and_same_origin(self):
        self.assertEqual(self.client.get("/api/workouts").status_code, 401)
        self.signed_in()
        self.assertEqual(self.client.delete("/api/workouts/ccc333").status_code, 403)


if __name__ == "__main__":
    unittest.main()
