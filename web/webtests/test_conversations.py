import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from unittest import mock  # noqa: E402

from webapp import conversations  # noqa: E402
from webtests.dbcase import DBCase  # noqa: E402

QUESTION = {
    "questions": [
        {"id": "limits", "prompt": "Limits?", "options": [{"label": "Nothing new"},
                                                           {"label": "Knee"}],
         "multi": True, "other": True},
        {"id": "length", "prompt": "Length", "options": [{"label": "25 min"}],
         "multi": False, "other": False},
    ],
    "tool_call_id": "call_1",
}


class Conversations(DBCase):
    def raw(self, cid):
        return bytes(self.conn.execute("select body from conversations where id = %s",
                                       (cid,)).fetchone()[0])

    def test_the_history_reads_in_either_form_and_a_save_never_drops_one_it_didnt_read(self):
        _, uk = self.make_user()
        cid = conversations.create(self.conn, uk, "a 25 minute workout")
        c = conversations.load(self.conn, uk, cid)
        c.history = '[{"said": "the model\'s side"}]'
        with mock.patch.object(conversations, "HISTORY_APART", False):   # a row saved before 0.111.1
            self.assertTrue(conversations.save(self.conn, uk, c, c.version))
        self.conn.commit()
        with self.subTest("as 0.110.0 wrote it: inside the body, read with or without asking"):
            for asked in (True, False):
                self.assertEqual(conversations.load(self.conn, uk, cid, with_history=asked).history, c.history)
        with mock.patch.object(conversations, "HISTORY_APART", True):
            c = conversations.load(self.conn, uk, cid)
            self.assertTrue(conversations.save(self.conn, uk, c, c.version))
            self.conn.commit()
            body, apart = self.conn.execute("select body, history from conversations where id = %s",
                                            (cid,)).fetchone()
            self.assertNotIn(b"the model", bytes(apart))                # sealed
            with self.subTest("apart: read only when asked for"):
                self.assertEqual(conversations.load(self.conn, uk, cid).history, c.history)
                shown = conversations.load(self.conn, uk, cid, with_history=False)
                self.assertIsNone(shown.history)
            with self.subTest("a save of one read without it keeps the history"):
                shown.lines.append({"role": "agent", "text": "Here it is."})
                self.assertTrue(conversations.save(self.conn, uk, shown, shown.version))
                self.conn.commit()
                self.assertEqual(conversations.load(self.conn, uk, cid).history, c.history)
        with self.subTest("switched off again (a rollback): still read, and written inside the body"), \
                mock.patch.object(conversations, "HISTORY_APART", False):
            shown = conversations.load(self.conn, uk, cid, with_history=False)
            self.assertTrue(conversations.save(self.conn, uk, shown, shown.version))
            self.conn.commit()
            self.assertEqual(conversations.load(self.conn, uk, cid).history, c.history)
            full = conversations.load(self.conn, uk, cid)
            self.assertTrue(conversations.save(self.conn, uk, full, full.version))
            self.conn.commit()
            self.assertIsNone(self.conn.execute("select history from conversations where id = %s",
                                                (cid,)).fetchone()[0])
            self.assertEqual(conversations.load(self.conn, uk, cid, with_history=False).history, c.history)

    def test_create_load_roundtrip_sealed(self):
        _, uk = self.make_user()
        self.assertIsNone(conversations.latest(self.conn, uk))
        cid = conversations.create(self.conn, uk, "a 25 minute workout")
        self.conn.commit()
        c = conversations.load(self.conn, uk, cid)
        self.assertEqual((c.id, c.state, c.version), (cid, "working", 1))
        self.assertEqual(c.lines, [{"role": "user", "text": "a 25 minute workout"}])
        self.assertIsNone(c.history)
        self.assertIsNone(c.question)
        self.assertIsNone(c.plan)
        self.assertIsNone(c.stem)
        self.assertEqual(conversations.latest(self.conn, uk).id, cid)
        cid2 = conversations.create(self.conn, uk, "another")
        self.conn.commit()
        self.assertEqual(conversations.latest(self.conn, uk).id, cid2)
        cid = conversations.create(self.conn, uk, "my secret knee story")
        self.conn.commit()
        self.assertNotIn(b"knee", self.raw(cid))
        self.assertNotIn(b"lines", self.raw(cid))

    def test_other_user_is_lookup_error(self):
        _, a = self.make_user()
        _, b = self.make_user()
        cid = conversations.create(self.conn, a, "hi")
        self.conn.commit()
        with self.assertRaises(LookupError):
            conversations.load(self.conn, b, cid)
        self.assertIsNone(conversations.latest(self.conn, b))
        self.assertFalse(conversations.begin_turn(self.conn, b, cid, "x", None))
        self.assertEqual(conversations.load(self.conn, a, cid).state, "working")

    def test_save_version_check(self):
        _, uk = self.make_user()
        cid = conversations.create(self.conn, uk, "hi")
        c = conversations.load(self.conn, uk, cid)
        c.state = "waiting"
        c.history = '[{"x": 1}]'
        c.question = QUESTION
        c.plan = {"title": "t"}
        c.stem = "2026-10-28-strength-25"
        c.lines.append({"role": "agent", "text": "ok"})
        self.assertTrue(conversations.save(self.conn, uk, c, 1))
        self.conn.commit()
        got = conversations.load(self.conn, uk, cid)
        self.assertEqual((got.state, got.version, got.history, got.question, got.plan, got.stem),
                         ("waiting", 2, '[{"x": 1}]', QUESTION, {"title": "t"},
                          "2026-10-28-strength-25"))
        self.assertEqual(len(got.lines), 2)
        before = self.raw(cid)
        c.state = "idle"
        self.assertFalse(conversations.save(self.conn, uk, c, 1))
        self.conn.commit()
        self.assertEqual(self.raw(cid), before)
        self.assertEqual(conversations.load(self.conn, uk, cid).state, "waiting")

    def job(self, uk, state):
        return self.conn.execute("insert into jobs (user_id, kind, args, state) values "
                                 "(%s, 'turn', %s, %s) returning id",
                                 (uk.user_id, b"", state)).fetchone()[0]

    def test_set_job_kept_through_save(self):
        _, uk = self.make_user()
        cid = conversations.create(self.conn, uk, "hi")
        self.assertIsNone(conversations.load(self.conn, uk, cid).job_id)
        job = self.job(uk, "queued")
        conversations.set_job(self.conn, uk, cid, job)
        c = conversations.load(self.conn, uk, cid)
        self.assertEqual((c.job_id, c.version), (job, 1))
        c.state = "idle"
        self.assertTrue(conversations.save(self.conn, uk, c, c.version))
        self.assertEqual(conversations.latest(self.conn, uk).job_id, job)
        _, other = self.make_user()
        conversations.set_job(self.conn, other, cid, None)   # another user's: nothing
        self.assertEqual(conversations.load(self.conn, uk, cid).job_id, job)
        self.conn.execute("delete from jobs where id = %s", (job,))
        self.assertIsNone(conversations.load(self.conn, uk, cid).job_id)
        self.conn.rollback()

    def test_heal(self):
        _, uk = self.make_user()
        for job_state, heals in (("queued", False), ("running", False), ("failed", True),
                                 ("done", True), (None, True)):
            with self.subTest(job_state=job_state):
                cid = conversations.create(self.conn, uk, "hi")
                if job_state:
                    conversations.set_job(self.conn, uk, cid, self.job(uk, job_state))
                c = conversations.load(self.conn, uk, cid)
                c.question = {"questions": [], "tool_call_id": "x"}
                conversations.save(self.conn, uk, c, c.version)
                healed = conversations.heal(self.conn, uk, conversations.load(self.conn, uk, cid))
                stored = conversations.load(self.conn, uk, cid)
                self.assertEqual((healed.state, stored.state), ("failed",) * 2 if heals else ("working",) * 2)
                if heals:
                    self.assertEqual(stored.lines[-1], {"role": "agent", "text": "That didn't work: interrupted"})
                    self.assertIsNone(stored.question)
                    self.assertEqual(healed.version, stored.version)
                self.conn.rollback()
        cid = conversations.create(self.conn, uk, "hi")
        c = conversations.load(self.conn, uk, cid)
        c.state = "idle"
        conversations.save(self.conn, uk, c, c.version)
        self.assertEqual(conversations.heal(self.conn, uk, c).state, "idle")   # only working heals
        stale = conversations.load(self.conn, uk, cid)
        stale.state = "working"
        conversations.save(self.conn, uk, stale, stale.version)
        old = conversations.load(self.conn, uk, cid)
        newer = conversations.load(self.conn, uk, cid)
        conversations.save(self.conn, uk, newer, newer.version)   # moved on meanwhile
        got = conversations.heal(self.conn, uk, old)              # the version check fails: as stored
        self.assertEqual((got.state, got.version), ("working", newer.version))
        self.assertEqual(conversations.load(self.conn, uk, cid).lines, [{"role": "user", "text": "hi"}])
        self.conn.rollback()


