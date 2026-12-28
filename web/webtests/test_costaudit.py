"""What a workout costs, itemized (0.105.0, docs/cost-design.md): every request a job makes is an item, a writer's
under its own name and a request that raised too, never with a charge it didn't report; a job's items add up to its
books rows and carry its workout; the audit finds a workout by its conversation or its build, and says when the
books and the items disagree or a reply's charge never came; and OpenRouter's own count is set against the writing
alone, the voice being Fly's."""
import datetime
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import books, costaudit, costs, worker  # noqa: E402
from webtests.dbcase import DBCase  # noqa: E402


def _model(usd=None, raises=None, tokens=(100, 20)):
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.usage import RequestUsage

    def reply(messages, info):
        if raises:
            raise raises
        return ModelResponse(parts=[TextPart("ok")], usage=RequestUsage(input_tokens=tokens[0],
                                                                         output_tokens=tokens[1]),
                             provider_details={"cost": usd} if usd is not None else None)
    return FunctionModel(reply)


class Items(unittest.TestCase):
    def run_agent(self, model, prompt="one"):
        from pydantic_ai import Agent
        return Agent(model).run_sync(prompt)

    def test_each_request_is_an_item_under_who_asked_and_in_which_phase(self):
        meter = costs.Metered(_model(0.01))
        phase = ["check-in"]
        meter.phase = lambda: phase[0]
        self.run_agent(meter)
        phase[0] = "writing"
        writer = meter.beside(_model(0.002))
        with costs.asking("host"):
            self.run_agent(writer)
        usd, items = meter.snapshot()
        self.assertEqual(usd, Decimal("0.012"))
        self.assertEqual([(i["who"], i["phase"], i["usd"], i["reported"]) for i in items],
                         [("agent", "check-in", Decimal("0.01"), True), ("host", "writing", Decimal("0.002"), True)])
        self.assertEqual((items[0]["tokens_in"], items[0]["tokens_out"]), (100, 20))
        self.assertEqual(writer.snapshot()[1], items)   # a writer's meter reads the job's one list

    def test_a_request_that_raised_is_an_item_with_no_charge(self):
        meter = costs.Metered(_model(raises=RuntimeError("upstream went away")), who="enrich")
        with self.assertRaises(RuntimeError):
            self.run_agent(meter)
        usd, items = meter.snapshot()
        self.assertEqual((usd, meter.replies), (Decimal(0), 0))
        self.assertEqual(len(items), 1)
        self.assertEqual((items[0]["who"], items[0]["usd"], items[0]["reported"]), ("enrich", Decimal(0), False))
        self.assertEqual(items[0]["error"], "RuntimeError")

    def test_a_reply_that_said_no_charge_is_marked_unreported(self):
        meter = costs.Metered(_model(None))
        self.run_agent(meter)
        _, items = meter.snapshot()
        self.assertFalse(items[0]["reported"])
        self.assertEqual(items[0]["usd"], Decimal(0))

    def test_an_item_holds_no_words(self):
        from pydantic_ai.exceptions import ModelHTTPError
        for error, kept in ((ValueError("the listener's left knee"), "ValueError"),
                            (ModelHTTPError(400, "some/model", {"error": "the listener's left knee"}),
                             "ModelHTTPError 400")):
            meter = costs.Metered(_model(raises=error))
            with self.assertRaises(type(error)):
                self.run_agent(meter, "a prompt about the listener's left knee")
            _, items = meter.snapshot()
            self.assertEqual(items[0]["error"], kept)   # its kind and status, never the provider's words
            self.assertNotIn("knee", json.dumps(items[0], default=str))
            self.assertFalse(set(items[0]) - set(costs.ITEM_COLUMNS))


def _builds(home, *lines):
    path = os.path.join(home, costs.BUILDS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for rec in lines:
            f.write(json.dumps(rec) + "\n")


class Audit(DBCase):
    def setUp(self):
        for t in ("cost_items", "costs", "provider_spend"):
            self.conn.execute(f"delete from {t}")
        self.conn.commit()
        self.user_id, self.uk = self.make_user()

    def end_job(self, job_id, meter=None, renders=(), conversation_id=None, build_id=None):
        home = tempfile.mkdtemp()
        _builds(home, {"kind": "mp3", "build_id": "earlier", "usd_estimate": 0.5})   # another job's render
        ctx = types.SimpleNamespace(conn=self.conn, uk=self.uk, job_id=job_id, home=home, meter=meter,
                                    builds_before=costs.builds_lines(home), db_lock=threading.RLock(),
                                    conversation_id=conversation_id, build_id=build_id)
        _builds(home, *renders)
        worker._record_costs(ctx)
        worker._record_costs(ctx)   # a second way out records nothing more

    def workout(self, ref):
        try:
            return costaudit.workout(self.conn, ref)
        finally:
            self.conn.rollback()

    def check(self):
        try:
            return costaudit.check(self.conn, 7)
        finally:
            self.conn.rollback()

    def a_workout(self):
        """Conversation 41: a check-in job, a recording job (a stopped render, then the MP3), and feedback on it."""
        from pydantic_ai import Agent
        first = costs.Metered(_model(0.03))
        Agent(first).run_sync("hello")
        self.end_job(901, first, conversation_id=41)
        second = costs.Metered(_model(0.05))
        Agent(second).run_sync("record")
        with costs.asking("research"):
            Agent(second.beside(_model(0.02))).run_sync("look it up")
        self.end_job(902, second, conversation_id=41, renders=(
            {"kind": "failed", "failed": True, "build_id": "b-41", "busy_s": 30.0, "usd_estimate": 0.0008},
            {"kind": "outcome", "event": "stopped", "build_id": "b-41", "usd_estimate": 9.0},
            {"kind": "mp3", "build_id": "b-41", "busy_s": 400.0, "usd_estimate": 0.0102}))
        feedback = costs.Metered(_model(0.004), who="enrich")
        Agent(feedback).run_sync("it was great")
        self.end_job(903, feedback, build_id="b-41")

    def test_a_workouts_cost_is_found_by_its_conversation_or_its_build_and_adds_up(self):
        self.a_workout()
        by_conv, by_build = self.workout("41"), self.workout("b-41")
        self.assertEqual(by_conv, by_build)
        self.assertEqual(by_conv["jobs"], [901, 902, 903])
        self.assertEqual(by_conv["builds"], ["b-41"])
        self.assertEqual(by_conv["write"], 0.104)   # the check-in, the recording's agent and writer, the feedback
        self.assertEqual(by_conv["voice"], 0.011)   # the stopped render and the MP3, never the outcome line
        self.assertEqual(by_conv["total"], 0.115)
        self.assertEqual({g["who"] for g in by_conv["groups"]}, {"agent", "research", "enrich", "render",
                                                                 "failed render"})
        self.assertIsNotNone(by_conv["voice_idle_upper"])   # said apart, never in the total
        self.assertTrue(by_conv["not_tracked"])
        books_total = self.conn.execute("select sum(usd) from costs where conversation_id = 41 "
                                        "or build_id = 'b-41'").fetchone()[0]
        self.conn.rollback()
        self.assertEqual(float(books_total), 0.115)
        with self.assertRaises(LookupError):
            self.workout("999999")

    def test_recent_lists_each_workout_that_made_an_mp3(self):
        self.a_workout()
        from pydantic_ai import Agent
        talk = costs.Metered(_model(0.01))   # a conversation that never recorded
        Agent(talk).run_sync("just asking")
        self.end_job(904, talk, conversation_id=42)
        try:
            rows = costaudit.recent(self.conn, 7, 10)
        finally:
            self.conn.rollback()
        self.assertEqual([(r["conversation_id"], r["mp3s"], r["total"]) for r in rows], [(41, 1, 0.111)])

    def test_the_check_holds_on_clean_books_and_names_what_breaks_them(self):
        self.a_workout()
        self.assertEqual(self.check()["problems"], [])
        from pydantic_ai import Agent
        unpriced = costs.Metered(_model(None))
        Agent(unpriced).run_sync("free?")
        self.end_job(905, unpriced, conversation_id=43)
        self.conn.execute("insert into costs (user_id, job_id, kind, usd) values (%s, 906, 'write', 0.2)",
                          (self.user_id,))   # a books row with no items behind it
        self.conn.commit()
        got = self.check()
        self.assertEqual(len(got["problems"]), 2)
        self.assertEqual([m["job_id"] for m in got["mismatched"]], [906])
        self.assertEqual([u["job_id"] for u in got["unreported"]], [905])

    def test_each_items_own_rounding_is_not_a_problem(self):
        from pydantic_ai import Agent
        meter = costs.Metered(_model(0.0000014))   # each item keeps 0.000001 of it, the job's total all five
        for _ in range(5):
            Agent(meter).run_sync("a small one")
        self.end_job(907, meter, conversation_id=44)
        self.assertEqual(self.check()["problems"], [])
        self.conn.execute("update costs set usd = usd + 0.0001 where job_id = 907")   # a small request missing
        self.conn.commit()
        self.assertEqual([m["job_id"] for m in self.check()["mismatched"]], [907])

    def test_a_request_that_raised_is_listed_not_a_problem(self):
        from pydantic_ai import Agent
        broken = costs.Metered(_model(raises=RuntimeError("timeout")))
        with self.assertRaises(RuntimeError):
            Agent(broken).run_sync("x")
        self.end_job(907, broken, conversation_id=44)
        got = self.check()
        self.assertEqual(got["problems"], [])
        self.assertEqual([r["job_id"] for r in got["raised"]], [907])

    def test_openrouters_count_is_set_against_the_writing_alone(self):
        self.a_workout()
        day = datetime.datetime.now(datetime.timezone.utc).date()
        self.conn.execute("insert into provider_spend (day, usd) values (%s, 0.2)", (day,))
        self.conn.commit()
        self.assertEqual(self.check()["daily"][0]["unclaimed"], 0.096)   # 0.2 less 0.104 of writing
        try:
            got = books.summary(self.conn, 7, books.Fly(None, why="no token"))["money"]
        finally:
            self.conn.rollback()
        self.assertEqual(got["unattributed"], 0.096)   # the voice is Fly's, never taken from OpenRouter's count

    def test_before_the_voice_moved_to_fly_it_was_openrouter_spend(self):
        day = books.VOICE_ON_FLY - datetime.timedelta(days=1)
        at = datetime.datetime.combine(day, datetime.time(12), datetime.timezone.utc)
        self.conn.execute("insert into costs (at, user_id, job_id, kind, usd) values (%s, %s, 1, 'write', 0.1), "
                          "(%s, %s, 1, 'voice', 0.3)", (at, self.user_id, at, self.user_id))
        self.conn.execute("insert into provider_spend (day, usd) values (%s, 0.5)", (day,))
        self.conn.commit()
        try:
            daily = costaudit.check(self.conn, 3650)["daily"]
            row = next(r for r in books.summary(self.conn, 0, books.Fly(None, why="no token"))["daily"]
                       if r["day"] == day.isoformat())
        finally:
            self.conn.rollback()
        self.assertEqual(daily[0]["unclaimed"], 0.1)   # 0.5 less the writing and the voice, both OpenRouter's then
        self.assertEqual(row["unattributed"], 0.1)

    def test_the_tool_answers_and_refuses_as_a_command(self):
        import contextlib
        import io
        self.a_workout()
        env = {"DATABASE_URL": f"{os.environ['HARMONICFITNESS_TEST_DATABASE_URL']}?options=-csearch_path%3D{self.schema}"}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(costaudit.main(["workout", "b-41", "--json"], env=env), 0)
        self.assertEqual(json.loads(out.getvalue())["total"], 0.115)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(costaudit.main(["check"], env=env), 0)
            self.assertEqual(costaudit.main(["recent", "--days", "7"], env=env), 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(costaudit.main(["workout", "nothing-here"], env=env), 1)
            self.assertEqual(costaudit.main(["recent", "--days", "0"], env=env), 64)
            self.assertEqual(costaudit.main(["check"], env={}), 64)


if __name__ == "__main__":
    unittest.main()
