import contextlib
import datetime
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import psycopg

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp import config, db, folder, heartbeat, hosted, jobs, minutes, prefs, store, upkeep, worker  # noqa: E402
from webtests import dbcase  # noqa: E402
from webtests.dbcase import MASTER, DBCase, enqueue  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def now() -> str:
    """The listener's clock as the page sends it: the server's own (UTC), so it is never more than 14 hours
    off, whatever the hour the tests run at (a fixed 08:00 was 14.5 hours off after 22:30 UTC)."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %A %H:%M")


SITE_KEY = "sk-or-site-0123456789abcdef"   # the site's own OpenRouter key: the only key there is
VOICE_URL = "http://harmonicfitness-voice.flycast"   # the site's voice service (never reached: builds are faked)
VOICE_TOKEN = "voice-token-0123456789abcdef"
SITE_ENV = {"OPENROUTER_API_KEY": SITE_KEY, hosted.URL_VAR: VOICE_URL, hosted.TOKEN_VAR: VOICE_TOKEN}   # key_env
COACH = "Coach Mike"   # the site's default coach, a stock local one the voice service speaks (hosted.speaks)
PRICED = json.dumps({"service": hosted.VOICE_ROUTE, "model": "kyutai/pocket-tts-without-voice-cloning",
                     "usd": 0.007, "speech_s": 900.0, "pending_design": False})


class JobsCase(DBCase):
    def setUp(self):
        self.settings = config.Settings(database_url=dbcase.URL, master_key=MASTER,
                                        base_url="http://localhost", role="worker", engine_root=ROOT,
                                        openrouter_key=SITE_KEY, voice_url=VOICE_URL, voice_token=VOICE_TOKEN)
        self.conn.rollback()
        self.conn.execute("delete from jobs")   # each test starts with an empty queue
        self.conn.commit()

    def connect(self):
        return db.connect(dbcase.URL, schema=self.schema)

    def run_one(self, lane="main"):
        return worker.run_one(self.conn, self.settings, connect=self.connect, lane=lane)

    def seeded_user(self):
        user_id, uk = self.make_user()
        self.assertEqual(store.write_back(self.conn, uk, folder.seed(ROOT), {}), [])
        self.conn.commit()
        return user_id, uk

    def brief_args(self, **over):
        args = {"goal": "strength", "minutes": 20, "preset": "bodyweight", "today": today()}
        args.update(over)
        return args

    def state(self, job_id):
        return self.conn.execute("select state, error from jobs where id = %s", (job_id,)).fetchone()


class Queue(JobsCase):
    def test_a_job_not_yet_due_waits_and_one_queued_after_it_runs(self):
        _, uk = self.make_user()
        later = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
        first = jobs.add(self.conn, uk, "brief", {"x": 1}, not_before=later)
        second = jobs.add(self.conn, uk, "brief", {"x": 2})
        self.conn.commit()
        self.assertEqual(jobs.claim(self.conn).id, second)
        self.assertEqual(self.state(first), ("queued", None))
        self.assertEqual(jobs.due_at(self.conn, first), later)
        self.assertTrue(jobs.cancel_queued(self.conn, uk, first))
        self.assertFalse(jobs.cancel_queued(self.conn, uk, second))   # running: Stop's to end
        self.conn.commit()
        self.assertEqual(self.state(first), ("failed", "cancelled"))

    def test_args_and_events_are_sealed(self):
        _, uk = self.make_user()
        job = enqueue(self.conn, uk, "brief", {"goal": "strength", "secret": "left ankle"})
        raw = bytes(self.conn.execute("select args from jobs where id = %s", (job,)).fetchone()[0])
        self.assertNotIn(b"left ankle", raw)
        self.assertEqual(jobs.args(self.conn, uk, job)["secret"], "left ankle")
        jobs.event(self.conn, uk, job, {"stage": "folder", "note": "left ankle"})
        raw = bytes(self.conn.execute("select body from job_events where job_id = %s",
                                      (job,)).fetchone()[0])
        self.assertNotIn(b"left ankle", raw)
        self.assertEqual([b for _, b in jobs.events(self.conn, uk, job)],
                         [{"stage": "folder", "note": "left ankle"}])
        self.conn.rollback()

    def test_one_job_per_user(self):
        _, a = self.make_user()
        _, b = self.make_user()
        first = enqueue(self.conn, a, "brief", {})
        enqueue(self.conn, a, "brief", {})
        claimed = jobs.claim(self.conn)
        self.assertEqual(claimed.id, first)
        self.assertIsNone(jobs.claim(self.conn))
        other = enqueue(self.conn, b, "brief", {})
        self.assertEqual(jobs.claim(self.conn).id, other)
        self.assertIsNone(jobs.claim(self.conn))

    def test_stale_running_job_fails_and_frees_user(self):
        _, uk = self.make_user()
        stale = enqueue(self.conn, uk, "brief", {})
        self.assertEqual(jobs.claim(self.conn).id, stale)
        later = enqueue(self.conn, uk, "brief", {})
        self.conn.execute("update jobs set heartbeat_at = now() - interval '5 minutes' where id = %s",
                          (stale,))
        self.conn.commit()
        self.assertIsNone(jobs.claim(self.conn))
        self.assertEqual(jobs.reap(self.conn), [stale])
        self.assertEqual(self.state(stale), ("failed", "interrupted"))
        self.assertFalse(jobs.finish(self.conn, uk, stale, {"x": 1}))   # a finish after the reap changes nothing
        self.assertEqual(self.state(stale), ("failed", "interrupted"))
        self.assertEqual(jobs.claim(self.conn).id, later)
        self.assertEqual(self.state(stale)[0], "failed")   # never requeued
        self.conn.rollback()

    def test_fresh_heartbeat_is_not_reaped(self):
        _, uk = self.make_user()
        job = enqueue(self.conn, uk, "brief", {})
        jobs.claim(self.conn)
        self.conn.execute("update jobs set heartbeat_at = now() - interval '5 minutes' where id = %s",
                          (job,))
        self.conn.commit()
        jobs.heartbeat(self.conn, job)
        self.assertEqual(jobs.reap(self.conn), [])
        self.assertEqual(self.state(job)[0], "running")
        jobs.fail(self.conn, uk, job, "test over")


class Worker(JobsCase):
    def test_bad_args_never_run_the_engine(self):
        """Every job kind refuses arguments it can't use before the engine or the model runs; an unknown kind fails."""
        _, uk = self.seeded_user()
        bad = [("brief", "main", self.brief_args(minutes=999)), ("brief", "main", self.brief_args(minutes="20")),
               ("brief", "main", self.brief_args(minutes=True)), ("brief", "main", self.brief_args(goal="nap")),
               ("brief", "main", self.brief_args(preset="moon-base")),
               ("brief", "main", self.brief_args(today="2001-01-01")),
               ("brief", "main", self.brief_args(today="not a date")),
               ("brief", "main", {"goal": "strength"}),
               ("turn", "main", {"conversation_id": "1"}),
               ("enrich", "enrich", {"ref": "../x", "text": "hi", "today": today()}),
               ("enrich", "enrich", {"ref": "ccc333", "text": " ", "today": today()}),
               ("enrich", "enrich", {"ref": "ccc333", "text": "hi", "today": "soon"})]
        self.assertEqual({kind for kind, _, _ in bad}, set(worker.HANDLERS))   # every kind the worker runs
        with mock.patch.object(worker.engine, "run", side_effect=AssertionError("engine ran")), \
                mock.patch.object(providers, "model_for", side_effect=AssertionError("the model ran")):
            for kind, lane, args in bad:
                with self.subTest(kind=kind, args=args):
                    job = enqueue(self.conn, uk, kind, args)
                    self.assertTrue(self.run_one(lane))
                    state, error = self.state(job)
                    self.assertEqual(state, "failed")
                    self.assertTrue(error.startswith("invalid request: "), error)
            job = enqueue(self.conn, uk, "nonsense", {})
            self.assertTrue(self.run_one())
            self.assertEqual(self.state(job), ("failed", "unknown job kind"))
        self.conn.rollback()

    def test_brief_gets_the_sites_key_and_an_engine_failure_writes_nothing(self):
        _, uk = self.seeded_user()
        _, other = self.seeded_user()
        before = store.read_all(self.conn, uk)
        seen = []

        def record(root, home, argv, extra_env={}, timeout=120, cancel=None):
            seen.append(dict(extra_env))
            return worker.engine.Result(1, "", "something about the listener\n")
        with mock.patch.object(worker.engine, "run", side_effect=record):
            job = enqueue(self.conn, uk, "brief", self.brief_args())
            self.run_one()
            enqueue(self.conn, other, "brief", self.brief_args())
            self.run_one()
        self.assertEqual(seen, [SITE_ENV] * 2)
        self.assertEqual(self.state(job), ("failed", "the engine stopped (exit 1)"))
        self.assertEqual(jobs.result(self.conn, uk, job), {"stderr": "something about the listener\n"})
        self.assertEqual(store.read_all(self.conn, uk), before)
        self.conn.rollback()

    def test_key_in_engine_output_is_scrubbed(self):
        # engine_root stays the real engine, so the request validates; only the run is pointed at a fake root
        from webtests.test_engine import stub
        fake = stub('echo "$OPENROUTER_API_KEY" >&2; exit 1')
        real_run = worker.engine.run
        _, uk = self.seeded_user()
        job = enqueue(self.conn, uk, "brief", self.brief_args())
        with mock.patch.object(worker.engine, "run",
                               side_effect=lambda root, *a, **k: real_run(fake, *a, **k)):
            self.run_one()
        self.assertEqual(self.state(job)[0], "failed")
        detail = jobs.result(self.conn, uk, job)
        self.assertIn("<key>", detail["stderr"])
        self.assertNotIn(SITE_KEY, detail["stderr"])
        self.conn.rollback()

    def test_folder_is_removed(self):
        _, uk = self.seeded_user()
        homes = []
        real = worker.HANDLERS["brief"]

        def ok(ctx):
            homes.append(ctx.home)
            return real(ctx)

        def boom(ctx):
            homes.append(ctx.home)
            raise RuntimeError("something personal")

        with mock.patch.dict(worker.HANDLERS, {"brief": ok, "boom": boom}):
            good = enqueue(self.conn, uk, "brief", self.brief_args())
            self.assertTrue(self.run_one())
            bad = enqueue(self.conn, uk, "boom", {})
            with mock.patch("sys.stderr") as err:
                self.assertTrue(self.run_one())
        self.assertEqual(self.state(good)[0], "done")
        self.assertEqual(self.state(bad), ("failed", "the job stopped unexpectedly"))
        logged = "".join(str(c) for c in err.mock_calls)
        self.assertNotIn("something personal", logged)
        self.assertIn("RuntimeError", logged)
        self.assertIn(f"job {bad} ", logged)
        self.assertEqual(len(homes), 2)
        for home in homes:
            self.assertFalse(os.path.exists(home))
        self.conn.rollback()

    def test_heartbeat_runs_on_its_own_connection(self):
        _, uk = self.make_user()
        seen = []

        def slow(ctx):
            import time
            start = self.conn.execute("select heartbeat_at from jobs where id = %s",
                                      (ctx.job_id,)).fetchone()[0]
            ctx.conn.commit()
            time.sleep(0.5)
            seen.append(self.conn.execute("select heartbeat_at from jobs where id = %s",
                                          (ctx.job_id,)).fetchone()[0] > start)
            ctx.conn.commit()
            return {}

        with mock.patch.dict(worker.HANDLERS, {"slow": slow}), \
                mock.patch.object(heartbeat, "HEARTBEAT_EVERY", 0.1):
            job = enqueue(self.conn, uk, "slow", {})
            self.run_one()
        self.assertEqual(seen, [True])
        self.assertEqual(self.state(job)[0], "done")
        self.conn.rollback()


class Reconnect(unittest.TestCase):
    def test_the_worker_opens_its_connection_again_when_it_drops_ages_or_is_replaced(self):
        with self.subTest("the database closed it"):
            stopping = threading.Event()
            opened, closed = [], []

            class Conn:
                def __init__(self, n):
                    self.n = n

                def notifies(self, timeout, stop_after):
                    if self.n == 0:
                        raise psycopg.OperationalError("SSL connection has been closed unexpectedly")
                    stopping.set()
                    return iter(())

                def close(self):
                    closed.append(self.n)

            def connect(settings):
                n = len(opened)
                opened.append(n)
                return Conn(n), Conn(n)
            with mock.patch.object(worker, "RECONNECT_WAIT", 0):
                worker.serve(None, stopping, connect=connect, run=lambda conn, settings: False)
            self.assertEqual(opened, [0, 1])          # connected again after the drop, rather than exiting
            self.assertEqual(sorted(closed), [0, 0, 1, 1])
        with self.subTest("an old or replaced connection, between jobs"):
            stopping = threading.Event()
            opened, runs = [], []

            class Healthy:
                closed, broken = False, False

                def notifies(self, timeout, stop_after):
                    return iter(())

                def close(self):
                    self.closed = True

            def connect(settings):
                opened.append(1)
                return Healthy(), Healthy()

            def run(conn, settings):
                runs.append(conn)
                if len(runs) == 2:
                    conn.closed = True    # a job replaced it (Ctx.fresh closes the dropped one)
                if len(runs) == 4:
                    stopping.set()
                return True
            with mock.patch.object(worker, "MAX_CONNECTION_AGE", 3600):
                worker.serve(None, stopping, connect=connect, run=run)
            self.assertEqual(len(opened), 2)           # once at the start, once after the job closed it
            self.assertIs(runs[0], runs[1])
            self.assertIsNot(runs[1], runs[2])
            opened.clear(), runs.clear(), stopping.clear()
            with mock.patch.object(worker, "MAX_CONNECTION_AGE", -1):   # every connection is too old by the next job
                worker.serve(None, stopping, connect=connect, run=run)
            self.assertEqual(len(opened), 4)


class LostJobs(JobsCase):
    def files_and_events(self, uk, job):
        return set(store.read_all(self.conn, uk)), [b["stage"] for _, b in jobs.events(self.conn, uk, job)]

    def test_job_reaped_before_completion_writes_nothing(self):
        _, uk = self.seeded_user()
        before = set(store.read_all(self.conn, uk))
        real = worker.HANDLERS["brief"]

        def reaped_meanwhile(ctx):
            out = real(ctx)   # the engine has run and the files are harvested
            self.conn.execute("update jobs set state = 'failed', error = 'interrupted', "
                              "finished_at = now() where id = %s", (ctx.job_id,))
            self.conn.commit()
            return out

        with mock.patch.dict(worker.HANDLERS, {"brief": reaped_meanwhile}), \
                mock.patch("sys.stderr") as err:
            job = enqueue(self.conn, uk, "brief", self.brief_args())
            self.assertTrue(self.run_one())
        files, stages = self.files_and_events(uk, job)
        self.assertEqual(files, before)
        self.assertNotIn("saved", stages)
        self.assertEqual(self.state(job), ("failed", "interrupted"))
        self.assertIn(f"job {job} was no longer running", "".join(str(c) for c in err.mock_calls))
        self.conn.rollback()

    def test_a_lost_heartbeat_skips_the_write_back(self):
        """Whether the heartbeat finds the job no longer running or can't connect at all, nothing is written back."""
        def broken():
            raise psycopg.OperationalError("no route")
        real_brief, real_run = worker.HANDLERS["brief"], worker.engine.run

        def slow(ctx):
            time.sleep(0.2)
            return real_brief(ctx)

        def slow_run(*a, **k):   # the job outlasts every heartbeat try
            time.sleep(0.4)
            return real_run(*a, **k)
        for name in ("no longer running", "can't connect"):
            with self.subTest(name):
                _, uk = self.seeded_user()
                before = set(store.read_all(self.conn, uk))
                if name == "no longer running":
                    patches = (mock.patch.dict(worker.HANDLERS, {"brief": slow}),
                               mock.patch.object(jobs, "heartbeat", return_value=False))
                    connect = self.connect
                else:
                    patches = (mock.patch.object(worker.engine, "run", side_effect=slow_run),)
                    connect = broken
                with contextlib.ExitStack() as stack:
                    for p in patches + (mock.patch.object(heartbeat, "HEARTBEAT_EVERY", 0.05),
                                        mock.patch.object(heartbeat, "HEARTBEAT_RETRY_WAIT", 0.05),
                                        mock.patch("sys.stderr")):
                        stack.enter_context(p)
                    job = enqueue(self.conn, uk, "brief", self.brief_args())
                    self.assertTrue(worker.run_one(self.conn, self.settings, connect=connect))
                files, stages = self.files_and_events(uk, job)
                self.assertEqual(files, before)
                if name == "no longer running":
                    self.assertNotIn("saved", stages)
                self.assertEqual(self.state(job), ("failed", "interrupted"))
                self.conn.rollback()

    def test_a_heartbeat_that_fails_once_is_tried_again(self):
        _, uk = self.seeded_user()
        tries = []
        real = self.connect

        def flaky():
            tries.append(1)
            if len(tries) == 1:
                raise psycopg.OperationalError("a moment's outage")
            return real()
        with mock.patch("sys.stderr"), mock.patch.object(heartbeat, "HEARTBEAT_RETRY_WAIT", 0.05), \
                mock.patch.object(heartbeat, "HEARTBEAT_EVERY", 0.1):
            job = enqueue(self.conn, uk, "brief", self.brief_args())
            self.assertTrue(worker.run_one(self.conn, self.settings, connect=flaky))
        self.assertEqual(self.state(job), ("done", None))
        self.conn.rollback()

    def test_the_heartbeat_connect_has_a_timeout_and_a_hung_one_never_blocks(self):
        _, uk = self.make_user()
        with mock.patch.dict(worker.HANDLERS, {"noop": lambda ctx: {}}), \
                mock.patch.object(worker.psycopg, "connect") as connect:
            enqueue(self.conn, uk, "noop", {})
            self.assertTrue(worker.run_one(self.conn, self.settings))
        self.assertEqual(connect.call_args.kwargs["connect_timeout"], worker.CONNECT_TIMEOUT)
        self.conn.rollback()
        release = threading.Event()
        self.addCleanup(release.set)

        def hung():
            release.wait(60)
            return mock.MagicMock()   # the halt is set by then: it closes and ends quietly

        with mock.patch.dict(worker.HANDLERS, {"noop": lambda ctx: {}}), \
                mock.patch.object(heartbeat, "CONNECT_TIMEOUT", 0), \
                mock.patch.object(heartbeat, "JOIN_SLACK", 0.2), mock.patch("sys.stderr"):
            job = enqueue(self.conn, uk, "noop", {})
            t = time.monotonic()
            self.assertTrue(worker.run_one(self.conn, self.settings, connect=hung))
        self.assertLess(time.monotonic() - t, 5)
        self.assertEqual(self.state(job)[0], "done")   # no heartbeat was missed in that time
        self.conn.rollback()


# ---- the turn job ---------------------------------------------------------------------------------

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic_ai import ModelHTTPError, UsageLimits  # noqa: E402
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from webapp import conversations, providers  # noqa: E402

STEM = f"{today()}-strength-20"
BRIEF_ARGV = ["brief", "--goal", "strength", "--minutes", "20", "--preset", "bodyweight",
              "--save", f"me/workouts/{STEM}/{STEM}.draft.txt"]


def returned(messages):
    return [p.tool_name for m in messages for p in m.parts if isinstance(p, ToolReturnPart)]


class Turn(JobsCase):
    def setUp(self):
        super().setUp()
        self.homes = []
        real = worker.folder.materialize

        def record(files, home):
            self.homes.append(home)
            return real(files, home)
        patcher = mock.patch.object(worker.folder, "materialize", side_effect=record)
        patcher.start()
        self.addCleanup(patcher.stop)

    def user(self):
        """A listener with minutes to record with."""
        user_id, uk = self.seeded_user()
        minutes.grant(self.conn, user_id, 500, "gift")
        self.conn.commit()
        return uk

    def start(self, uk, line="a 20-minute strength workout"):
        cid = conversations.create(self.conn, uk, line)
        self.conn.commit()
        return cid

    def turn_args(self, cid, line=None, answer=None, **over):
        args = {"conversation_id": cid, "line": line, "answer": answer, "today": today(),
                "now": now()}
        args.update(over)
        return args

    def enqueue_turn(self, uk, cid, args):
        """A turn job recorded as the conversation's own, as the API queues one."""
        job = enqueue(self.conn, uk, "turn", args)
        conversations.set_job(self.conn, uk, cid, job)
        self.conn.commit()
        return job

    def run_turn(self, uk, script, cid, line=None, answer=None, **over):
        """Enqueue a turn and run it with `script` as the model; (job id, the conversation after)."""
        job = self.enqueue_turn(uk, cid, self.turn_args(cid, line, answer, **over))
        model = FunctionModel(script) if callable(script) else script
        with mock.patch.object(providers, "model_for", return_value=model) as model_for:
            self.assertTrue(self.run_one())
        self.model_for = model_for
        conv = conversations.load(self.conn, uk, cid)
        self.conn.rollback()
        return job, conv

    def test_a_recording_is_priced_then_approved_then_kept(self):
        from webapp import clipcache, media
        uk = self.user()
        cid = self.start(uk)
        real = worker.engine.run
        built = []

        def engine_run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            if argv[:2] == ["get", "cost"]:
                return worker.engine.Result(0, PRICED, "")
            if argv and argv[0] == "build":
                if "--max-chars" in argv and argv[argv.index("--max-chars") + 1] == "1":
                    return worker.engine.Result(64, "the script speaks 2,000 characters; at most 1", "")
                if "--lint-only" in argv:
                    return worker.engine.Result(0, "ok", "")
                built.append(argv)
                cache = os.path.join(home, "workouts", ".audio-cache")
                self.assertTrue(os.path.isfile(os.path.join(cache, "old.wav")) or len(built) == 1)
                os.makedirs(os.path.join(home, "workouts", "w"), exist_ok=True)
                with open(os.path.join(home, "workouts", "w", "Workout 5 min.mp3"), "wb") as f:
                    f.write(b"ID3fake-mp3")
                os.makedirs(cache, exist_ok=True)
                with open(os.path.join(cache, "old.wav"), "wb") as f:
                    f.write(b"RIFFclip")
                return worker.engine.Result(0, "built", "")
            return real(root, home, argv, extra_env=extra_env, timeout=timeout)

        BUILD = ["build", "me/workouts/w/w.draft.txt", "Workout 5 min", "--coach", COACH]

        def script(messages, info):
            if not [p for m in messages[-1:] for p in m.parts if isinstance(p, ToolReturnPart)]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": BUILD}, tool_call_id=f"b{len(messages)}")])
            return ModelResponse(parts=[TextPart("Done.")])
        with mock.patch.object(worker.engine, "run", side_effect=engine_run):
            job, conv = self.run_turn(uk, script, cid, line="just go")
            self.assertEqual(self.state(job), ("done", None))
            self.assertEqual(built, [])                       # priced, not recorded
            self.assertEqual(conv.offer["chars"], 2000)
            self.assertTrue(conversations.begin_turn(self.conn, uk, cid, "Yes, record it.", None))
            self.conn.commit()
            job, conv = self.run_turn(uk, script, cid, line="Yes, record it.", record=True)
        self.assertEqual(self.state(job), ("done", None))
        self.assertEqual(built[0][-2:], ["--max-chars", "2000"])
        self.assertIsNone(conv.offer)
        audio = conv.lines[-1]["audio"]
        self.assertEqual(audio["name"], "Workout 5 min")
        self.assertEqual(media.get(self.conn, uk, audio["id"])[1], b"ID3fake-mp3")
        self.conn.rollback()
        self.assertNotIn("workouts/w/Workout 5 min.mp3", store.read_all(self.conn, uk))   # never in the store
        self.conn.rollback()
        home = self.homes[-1]
        os.makedirs(home, exist_ok=True)
        self.assertEqual(list(clipcache.load(self.conn, uk, home)), ["old.wav"])   # kept for the next recording
        self.conn.rollback()

    def test_kept_clips_load_only_for_a_recording_and_are_whole_before_it(self):
        """A turn that records nothing never waits on the listener's clips (a full cache took 15 seconds, 2026-12-25),
        whatever Settings says; one that records has them all first, a load that failed tried again."""
        from webapp import clipcache
        uk = self.user()
        prefs.set_auto_record(self.conn, uk, True)
        for n in range(5):
            home = self.enterContext(tempfile.TemporaryDirectory())
            os.makedirs(os.path.join(home, clipcache.FOLDER))
            with open(os.path.join(home, clipcache.FOLDER, f"{n}.pcm"), "wb") as f:
                f.write(b"clip")
            clipcache.save(self.conn, uk, home, {})
        self.conn.commit()
        real_load, real_run, loads, seen = clipcache.load, worker.engine.run, [], []

        def load(*a, **k):
            loads.append(1)
            if len(loads) == 1:
                raise psycopg.OperationalError("gone")
            time.sleep(0.3)
            return real_load(*a, **k)
        with mock.patch.object(clipcache, "load", side_effect=load):
            job, _ = self.run_turn(uk, lambda m, i: ModelResponse(parts=[TextPart("Which side?")]), self.start(uk),
                                   line="just go")
            self.assertEqual((self.state(job), loads), (("done", None), []))
            recording = self.recording_engine([0])

            def engine_run(root, home, argv, **kw):
                if argv[0] == "build" and "--lint-only" not in argv:
                    seen.append(sorted(os.listdir(os.path.join(home, clipcache.FOLDER))))
                return recording(root, home, argv, **kw)
            with mock.patch.object(worker.engine, "run", side_effect=engine_run), mock.patch("sys.stderr"):
                job, conv = self.run_turn(uk, self.script, self.start(uk), line="just go")
        self.assertEqual(self.state(job), ("done", None))
        self.assertTrue(conv.lines[-1].get("audio"))
        self.assertEqual((seen, len(loads)), ([[f"{n}.pcm" for n in range(5)]], 2))

    def test_the_first_turn_after_the_site_planned_it_reads_what_was_asked(self):
        """A workout planned from the page's picks has had no turn: the one that writes it, or a change typed first, is
        given the request (its limits among it) with step 1's files."""
        asked = "Hey, coach Mike, I'd like a 40-minute strength workout at home, at 7:00 AM. Keep off my left knee at the moment."
        reply = "A 40-minute strength workout at home, and I'll keep off your left knee."
        for line, over in (("(From the site; the listener isn't here.) It's time for the workout they scheduled.",
                            {"scheduled": True, "offset": -300}), ("Make it easier.", {})):
            with self.subTest(line):
                uk = self.user()
                c = conversations.planned(self.conn, uk, asked, {"at": "2026-12-30T12:00:00+00:00", "picked": True,
                    "local": "2026-12-30 Wednesday 07:00", "offset": -300, "minutes": 40, "chars": 1, "ceiling_chars": 2}, reply)
                if over:
                    self.assertTrue(conversations.schedule(self.conn, uk, c.id, "Schedule it.", now()))
                else:
                    self.assertTrue(conversations.begin_turn(self.conn, uk, c.id, line, None))
                self.conn.commit()
                seen = []

                def script(messages, info):
                    seen.append(messages[-1].parts[-1].content)
                    return ModelResponse(parts=[TextPart("ok")])
                job, _ = self.run_turn(uk, script, c.id, line=line, **over)
                self.assertEqual(self.state(job), ("done", None))
                for part in (asked, reply, "content plan --minutes 40", "read me/health.md"):
                    self.assertIn(part, seen[0])
                self.assertTrue(seen[0].endswith(line))

    def test_a_load_nothing_will_use_ends_with_the_turn(self):
        from webapp import clipcache
        uk = self.user()
        home = self.enterContext(tempfile.TemporaryDirectory())
        entered = threading.Event()

        def load(conn, uk_, home_, stop):
            entered.set()
            self.assertTrue(stop.wait(10))
            return {}
        with mock.patch.object(clipcache, "load", side_effect=load):
            kept = clipcache.Kept(uk, home, self.connect)
            kept.begin()
            self.assertTrue(entered.wait(5))
            kept.close()
        self.assertFalse(kept._thread.is_alive())
        self.assertIsNone(kept.clips)   # nothing to compare with, so nothing is saved

    def test_record_without_asking_records_within_the_allowance_and_offers_record_past_it(self):
        from webapp import media, spend
        BUILD = ["build", "me/workouts/w/w.draft.txt", "Workout 5 min", "--coach", COACH]

        def script(messages, info):
            if not [p for m in messages[-1:] for p in m.parts if isinstance(p, ToolReturnPart)]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": BUILD}, tool_call_id=f"b{len(messages)}")])
            return ModelResponse(parts=[TextPart("Done.")])
        orig = spend.reserve

        def crowded(conn, uk_, day, chars, cap):   # another tab reserves the rest of today's allowance meanwhile
            orig(conn, uk_, day, 1000, cap)
            return orig(conn, uk_, day, chars, cap)
        # (name, characters the lint counts, whether the allowance is all but spent and another tab takes the rest)
        for name, chars, past in (("within the allowance", 2000, False), ("past the allowance", 900, True)):
            with self.subTest(name):
                uk = self.user()
                prefs.set_auto_record(self.conn, uk, True)
                if past:
                    self.assertTrue(spend.reserve(self.conn, uk, today(), self.settings.daily_chars - 1000,
                                                  self.settings.daily_chars))
                self.conn.commit()
                cid = self.start(uk)
                real = worker.engine.run
                built = []

                def engine_run(root, home, argv, extra_env={}, timeout=120, cancel=None):
                    if argv[:2] == ["get", "cost"]:
                        return worker.engine.Result(0, PRICED, "")
                    if argv and argv[0] == "build":
                        if "--lint-only" in argv:
                            return worker.engine.Result(0, f"ok\nSends {chars:,} characters to the voice service", "")
                        built.append(argv)
                        os.makedirs(os.path.join(home, "workouts", "w"), exist_ok=True)
                        with open(os.path.join(home, "workouts", "w", "Workout 5 min.mp3"), "wb") as f:
                            f.write(b"ID3fake-mp3")
                        return worker.engine.Result(0, "built", "")
                    return real(root, home, argv, extra_env=extra_env, timeout=timeout)
                with mock.patch.object(worker.engine, "run", side_effect=engine_run), \
                        mock.patch.object(spend, "reserve", side_effect=crowded if past else orig):
                    job, conv = self.run_turn(uk, script, cid, line="just go")
                self.assertEqual(self.state(job), ("done", None))
                if past:
                    self.assertEqual(built, [])                       # nothing sent
                    self.assertEqual(conv.offer["chars"], 900)        # the Record button, which says why
                else:
                    self.assertEqual(built[0][-2:], ["--max-chars", "2000"])   # recorded at once, within its price
                    self.assertIsNone(conv.offer)                                # no Record button
                    self.assertEqual(conv.state, "idle")
                    self.assertEqual(spend.used(self.conn, uk, today()), 2000)   # reserved, as the Record button does
                    audio = conv.lines[-1]["audio"]
                    self.assertEqual(media.get(self.conn, uk, audio["id"])[1], b"ID3fake-mp3")
                self.conn.rollback()

    def test_a_new_listeners_first_screen_records_their_first_workout_without_asking(self):
        """The first screen's form said the first workout records as soon as it's written: no Record card for it."""
        from webapp import spend
        uk = self.user()
        first = ("Hey, coach Reed, I'd like a 10-minute full-body workout at home, right now. No physical limitations "
                 "at the moment. About me: call me Sam. I'm new to this, or it's been a long while. At home I have no "
                 "equipment: bodyweight only.")
        cid = self.start(uk, first)
        real = worker.engine.run
        built = []

        def engine_run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            if argv[:2] == ["get", "cost"]:
                return worker.engine.Result(0, PRICED, "")
            if argv and argv[0] == "build":
                if "--lint-only" in argv:
                    return worker.engine.Result(0, "ok\nSends 1,500 characters to the voice service", "")
                built.append(argv)
                os.makedirs(os.path.join(home, "workouts", "w"), exist_ok=True)
                with open(os.path.join(home, "workouts", "w", "Workout 10 min.mp3"), "wb") as f:
                    f.write(b"ID3fake-mp3")
                return worker.engine.Result(0, "built", "")
            return real(root, home, argv, extra_env=extra_env, timeout=timeout)

        BUILD = ["build", "me/workouts/w/w.draft.txt", "Workout 10 min", "--coach", COACH]

        def script(messages, info):
            if not [p for m in messages[-1:] for p in m.parts if isinstance(p, ToolReturnPart)]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": BUILD}, tool_call_id=f"b{len(messages)}")])
            return ModelResponse(parts=[TextPart("Done.")])
        with mock.patch.object(worker.engine, "run", side_effect=engine_run):
            job, conv = self.run_turn(uk, script, cid, line=first)
        self.assertEqual(self.state(job), ("done", None))
        self.assertEqual(built[0][-2:], ["--max-chars", "1500"])   # recorded at once, within its price
        self.assertIsNone(conv.offer)
        self.assertEqual(spend.used(self.conn, uk, today()), 1500)
        self.conn.rollback()
        # the next workout in this conversation waits for Record, as every later one does
        built.clear()
        self.assertTrue(conversations.begin_turn(self.conn, uk, cid, "Another one, please.", None))
        self.conn.commit()
        with mock.patch.object(worker.engine, "run", side_effect=engine_run):
            job, conv = self.run_turn(uk, script, cid, line="Another one, please.")
        self.assertEqual(self.state(job), ("done", None))
        self.assertEqual(built, [])
        self.assertIsNotNone(conv.offer)

    def test_what_a_recording_made_is_kept_when_the_turn_then_fails(self):
        from webapp import clipcache, media
        uk = self.user()
        cid = self.start(uk)
        real = worker.engine.run

        def engine_run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            if argv[:2] == ["get", "cost"]:
                return worker.engine.Result(0, PRICED, "")
            if argv and argv[0] == "build":
                if "--max-chars" in argv and argv[argv.index("--max-chars") + 1] == "1":
                    return worker.engine.Result(64, "the script speaks 2,000 characters; at most 1", "")
                if "--lint-only" in argv:
                    return worker.engine.Result(0, "ok", "")
                os.makedirs(os.path.join(home, "workouts", "w"), exist_ok=True)
                with open(os.path.join(home, "workouts", "w", "Workout 5 min.mp3"), "wb") as f:
                    f.write(b"ID3fake-mp3")
                with open(os.path.join(home, "workouts", "w", "Workout 5 min.build.json"), "w", encoding="utf-8") as f:
                    f.write('{"build_id": "b0123"}')
                cache = os.path.join(home, "workouts", ".audio-cache")
                os.makedirs(cache, exist_ok=True)
                with open(os.path.join(cache, "clip.wav"), "wb") as f:
                    f.write(b"RIFFclip")
                return worker.engine.Result(2, "built, a little off plan", "")
            return real(root, home, argv, extra_env=extra_env, timeout=timeout)

        BUILD = ["build", "me/workouts/w/w.draft.txt", "Workout 5 min", "--coach", COACH]

        def price(messages, info):
            if not [p for m in messages[-1:] for p in m.parts if isinstance(p, ToolReturnPart)]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": BUILD}, tool_call_id=f"b{len(messages)}")])
            return ModelResponse(parts=[TextPart("Ready.")])

        def record_then_fail(messages, info):
            if not [p for m in messages[-1:] for p in m.parts if isinstance(p, ToolReturnPart)]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": BUILD}, tool_call_id="r1")])
            raise RuntimeError("the provider went away")
        with mock.patch.object(worker.engine, "run", side_effect=engine_run):
            job, conv = self.run_turn(uk, price, cid, line="just go")
            self.assertTrue(conversations.begin_turn(self.conn, uk, cid, "Yes, record it.", None))
            self.conn.commit()
            job, conv = self.run_turn(uk, record_then_fail, cid, line="Yes, record it.", record=True)
        self.assertEqual(self.state(job)[0], "failed")
        self.assertEqual(conv.state, "failed")
        self.assertIsNone(conv.offer)                       # the recording is spent: no Record button again
        audio = [l["audio"] for l in conv.lines if l.get("audio")]
        self.assertEqual([a["name"] for a in audio], ["Workout 5 min"])
        self.assertEqual(media.get(self.conn, uk, audio[0]["id"])[1], b"ID3fake-mp3")
        self.assertEqual(media.by_build(self.conn, uk), {"b0123": audio[0]})   # the Logs page can play it
        self.conn.rollback()
        home = self.homes[-1]
        os.makedirs(home, exist_ok=True)
        self.assertEqual(list(clipcache.load(self.conn, uk, home)), ["clip.wav"])
        self.conn.rollback()

    def test_stop_kills_the_turn_and_says_so(self):
        import threading
        from webapp import agent as agentmod
        uk = self.user()
        cid = self.start(uk)
        started = threading.Event()

        def engine_run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            started.set()
            self.assertTrue(cancel.wait(10))   # the Stop arrives through the heartbeat
            return worker.engine.Result(130, "", "stopped")

        def script(messages, info):
            if not [p for m in messages for p in m.parts if isinstance(p, ToolReturnPart)]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": ["coverage"]}, tool_call_id="c1")])
            return ModelResponse(parts=[TextPart("never")])
        job = self.enqueue_turn(uk, cid, self.turn_args(cid, "go"))
        jobs.request_stop(self.conn, uk, job)
        self.conn.commit()
        with mock.patch.object(heartbeat, "STOP_POLL", 0.05), \
                mock.patch.object(worker.engine, "run", side_effect=engine_run), \
                mock.patch.object(providers, "model_for", return_value=FunctionModel(script)), \
                mock.patch.object(agentmod, "prefetch", return_value=None):
            self.assertTrue(self.run_one())
        conv = conversations.load(self.conn, uk, cid)
        self.conn.rollback()
        self.assertEqual(conv.state, "failed")
        self.assertEqual(conv.lines[-1]["text"], "Stopped. Send a message when you want to carry on.")

    def fresh_queue(self):
        """An empty queue, as setUp leaves it: a row's leftover job would be the next one claimed."""
        self.conn.rollback()
        self.conn.execute("delete from jobs")
        self.conn.commit()

    def test_a_turn_says_only_that_the_service_is_down_when_the_sites_key_is_refused(self):
        from webapp import hosted

        def refuse(messages, info):
            raise ModelHTTPError(status_code=401, model_name="gemini-test",
                                 body={"error": f"invalid key {SITE_KEY}"})
        uk = self.user()
        cid = self.start(uk)
        with mock.patch("sys.stderr") as err:
            job, conv = self.run_turn(uk, refuse, cid, line="go")
        self.assertEqual(self.state(job), ("failed", hosted.DOWN))   # nothing the listener can fix: no key talk
        self.assertIsNone(jobs.status(self.conn, uk, job)["code"])
        self.assertEqual(conv.state, "failed")
        self.assertEqual(conv.lines[-1], {"role": "agent", "text": f"That didn't work: {hosted.DOWN}"})
        stored = repr((conv.lines, jobs.result(self.conn, uk, job), err.mock_calls))
        self.assertNotIn(SITE_KEY, stored)
        self.conn.rollback()

    def test_a_turn_that_runs_too_long_stops_at_its_usage_limit_or_its_time(self):
        import asyncio
        from webapp import agent
        message = "this turn ran too long; try again with less to do"
        for name in ("usage limit", "past its time"):
            with self.subTest(name):
                self.fresh_queue()
                uk = self.user()
                cid = self.start(uk)
                if name == "usage limit":
                    _, before = self.run_turn(uk, lambda m, i: ModelResponse(parts=[TextPart("Hello.")]), cid, line="hi")
                    self.assertEqual(before.state, "idle")
                    self.assertTrue(conversations.begin_turn(self.conn, uk, cid, "and again", None))
                    self.conn.commit()
                    n = iter(range(1000))

                    def forever(messages, info):
                        return ModelResponse(parts=[ToolCallPart("run", {"args": ["get", "coach"]},
                                                                 tool_call_id=f"c{next(n)}")])
                    with mock.patch.object(agent, "LIMITS", UsageLimits(request_limit=3)), \
                            mock.patch.object(worker.engine, "run",
                                              return_value=worker.engine.Result(0, "Coach Mike\n", "")):
                        job, conv = self.run_turn(uk, forever, cid, line="and again")
                    self.assertEqual(self.state(job), ("failed", message))
                    self.assertEqual(conv.state, "failed")
                    self.assertEqual(conv.history, before.history)
                    self.assertEqual(conv.lines[-2:], [{"role": "user", "text": "and again"},
                                                       {"role": "agent", "text": f"That didn't work: {message}"}])
                else:
                    calls = []

                    async def slow(messages, info):
                        calls.append(1)
                        await asyncio.sleep(1)
                        return ModelResponse(parts=[TextPart("Hello.")])
                    with mock.patch.object(agent, "TURN_SECONDS", 0.2):
                        job, conv = self.run_turn(uk, FunctionModel(slow), cid, line="go")
                    self.assertEqual(self.state(job), ("failed", message))
                    self.assertEqual(conv.state, "failed")
                    self.assertEqual(conv.lines[-1], {"role": "agent", "text": f"That didn't work: {message}"})
                    self.assertEqual(len(calls), 1)   # nothing retried
                self.conn.rollback()

    def test_the_engine_gets_the_sites_key_and_a_fetcher_none(self):
        uk = self.user()
        cid = self.start(uk)
        seen = []
        real = worker.engine.run

        def record(root, home, argv, extra_env={}, timeout=120, cancel=None):
            seen.append((argv[0], dict(extra_env)))
            return real(root, home, argv, extra_env=extra_env, timeout=timeout)

        def script(messages, info):
            names = returned(messages)
            if not names:
                return ModelResponse(parts=[ToolCallPart("run", {"args": ["get", "coach"]}, tool_call_id="c1")])
            if names == ["run"]:
                return ModelResponse(parts=[ToolCallPart("run", {"args": BRIEF_ARGV}, tool_call_id="b1")])
            return ModelResponse(parts=[TextPart("ok")])
        with mock.patch.object(worker.engine, "run", side_effect=record):
            job, conv = self.run_turn(uk, script, cid, line="go")
        self.assertEqual(self.state(job), ("done", None))
        # step 1 up front (5 runs and the route), then the model's two; and the story writer, which starts as the brief
        # is saved (its content plan and feeds), when it gets that far before the turn ends
        self.assertGreaterEqual(len(seen), 2 + 6)
        from webapp.agent import tools as agent_tools
        for command, env in seen:   # the site's key, and the listener's clock (TZ)
            # and no key at all for a command that fetches pages (0.76.0)
            want = {} if command in agent_tools.FETCHERS else SITE_ENV
            self.assertIn("TZ", env, command)
            self.assertEqual({k: v for k, v in env.items() if k != "TZ"}, want, command)
            self.assertRegex(env.get("TZ", ""), r"^LCL[+-]\d+(:\d\d)?$")
        self.conn.rollback()

    def test_conversation_not_working_is_left_alone(self):
        uk = self.user()
        cid = self.start(uk)
        _, before = self.run_turn(uk, lambda m, i: ModelResponse(parts=[TextPart("Hello.")]), cid, line="hi")
        job, conv = self.run_turn(uk, lambda m, i: self.fail("the model ran"), cid, line="again")
        self.assertEqual(self.state(job), ("failed", "the conversation moved on"))
        self.assertEqual((conv.state, conv.version, conv.lines), (before.state, before.version, before.lines))
        _, other = self.make_user()
        job = enqueue(self.conn, other, "turn", self.turn_args(cid, "mine now"))
        self.run_one()
        self.assertEqual(self.state(job), ("failed", "the conversation moved on"))
        self.conn.rollback()

    def test_a_turn_that_isnt_the_conversations_job_is_left_alone(self):
        # (name, the conversation's job instead of this one, this turn's own args)
        for name, other_job, over in (("another job's turn", True, {}), ("no job's turn", False, {"now": "08:00"})):
            with self.subTest(name):
                self.fresh_queue()
                uk = self.user()
                cid = self.start(uk)
                job = enqueue(self.conn, uk, "turn", self.turn_args(cid, line="go", **over))
                other = enqueue(self.conn, uk, "brief", {}) if other_job else None
                conversations.set_job(self.conn, uk, cid, other)   # still working, but not on this job's turn
                self.conn.commit()
                before = conversations.load(self.conn, uk, cid)
                self.conn.commit()
                with mock.patch.object(providers, "model_for", side_effect=AssertionError("the model ran")):
                    self.run_one()
                if other_job:
                    self.assertEqual(self.state(job), ("failed", "the conversation moved on"))
                else:
                    self.assertEqual(self.state(job)[0], "failed")
                conv = conversations.load(self.conn, uk, cid)
                self.assertEqual(conv.state, "working")
                if other_job:
                    self.assertEqual((conv.version, conv.lines), (before.version, before.lines))
                self.conn.rollback()

    def test_bad_turn_args_fail_the_conversation(self):
        uk = self.user()
        bad = [{"now": "08:00"}, {"now": f"{today()} Wednesday 08:00\n"}, {"today": "2001-01-01"},
               {"line": None}, {"line": "go", "answer": {"tool_call_id": "a1", "values": {}}},
               {"answer": {"tool_call_id": "a1"}, "line": None}, {"line": ""}]
        for over in bad:
            with self.subTest(over=over):
                cid = self.start(uk)
                args = dict({"line": "go"}, **over)
                job, conv = self.run_turn(uk, lambda m, i: self.fail("the model ran"), cid, **args)
                state, error = self.state(job)
                self.assertEqual(state, "failed")
                self.assertTrue(error.startswith("invalid request: "), error)
                self.assertEqual(conv.state, "failed")
        job = enqueue(self.conn, uk, "turn", {"conversation_id": "1"})
        self.run_one()
        self.assertTrue(self.state(job)[1].startswith("invalid request: "))
        self.conn.rollback()

    def test_lost_heartbeat_fails_the_conversation(self):
        import time
        uk = self.user()
        cid = self.start(uk)
        before = store.read_all(self.conn, uk)
        self.conn.commit()

        def slow(messages, info):
            time.sleep(0.3)
            return ModelResponse(parts=[TextPart("Hello.")])
        with mock.patch.object(heartbeat, "HEARTBEAT_EVERY", 0.05), \
                mock.patch.object(jobs, "heartbeat", return_value=False), mock.patch("sys.stderr"):
            job, conv = self.run_turn(uk, slow, cid, line="hi")
        self.assertEqual(self.state(job), ("failed", "interrupted"))
        self.assertEqual(conv.state, "failed")
        self.assertIsNone(conv.history)
        self.assertEqual(conv.lines[-1], {"role": "agent", "text": "That didn't work: interrupted"})
        self.assertEqual(store.read_all(self.conn, uk), before)
        self.conn.rollback()

    def lost_after_handler(self, uk, cid, after, **patches):
        """Run a turn whose handler finishes, then `after(ctx)`; (job, conversation)."""
        real = worker.HANDLERS["turn"]

        def handler(ctx):
            out = real(ctx)
            after(ctx)
            return out
        with mock.patch.dict(worker.HANDLERS, {"turn": handler}), mock.patch("sys.stderr"):
            return self.run_turn(uk, lambda m, i: ModelResponse(parts=[ToolCallPart(
                "run", {"args": BRIEF_ARGV}, tool_call_id="b1")]) if not returned(m) else ModelResponse(
                parts=[TextPart("ok")]), cid, line="go")

    def check_lost(self, uk, job, conv, before, error):
        self.assertEqual(self.state(job), ("failed", error))
        self.assertEqual(conv.state, "failed")
        self.assertIsNone(conv.history)
        self.assertEqual(conv.lines[-1], {"role": "agent", "text": f"That didn't work: {error}"})
        self.assertEqual(store.read_all(self.conn, uk), before)

    def test_a_turn_lost_after_its_work_fails_the_conversation_and_saves_nothing(self):
        """A turn whose handler finished, then lost its claim (the conversation moved, the job was reaped, the write-back
        failed) saves nothing; one reaped and replaced by a newer turn leaves that newer turn alone."""
        import contextlib
        for name in ("version moved", "reaped", "write-back failed", "reaped and replaced"):
            with self.subTest(name):
                self.fresh_queue()
                uk = self.user()
                cid = self.start(uk)
                before = store.read_all(self.conn, uk)
                self.conn.commit()
                newer = []

                def after(ctx):
                    if name == "version moved":
                        self.conn.execute("update conversations set version = version + 1 where id = %s", (cid,))
                    elif name.startswith("reaped"):
                        self.conn.execute("update jobs set state = 'failed', error = 'interrupted', "
                                          "finished_at = now() where id = %s", (ctx.job_id,))
                    if name == "reaped and replaced":
                        newer.append(enqueue(self.conn, uk, "turn", self.turn_args(cid, "again")))
                        conversations.set_job(self.conn, uk, cid, newer[0])   # healed and begun anew meanwhile
                    self.conn.commit()
                broken = (mock.patch.object(worker.store, "write_back", side_effect=RuntimeError("disk"))
                          if name == "write-back failed" else contextlib.nullcontext())
                with broken:
                    job, conv = self.lost_after_handler(uk, cid, after)
                if name == "reaped and replaced":
                    self.assertEqual(self.state(job), ("failed", "interrupted"))
                    self.assertEqual((conv.state, conv.job_id), ("working", newer[0]))
                    self.assertEqual(conv.lines, [{"role": "user", "text": "a 20-minute strength workout"}])
                else:
                    self.check_lost(uk, job, conv, before,
                                    "interrupted" if name == "reaped" else "the job stopped unexpectedly")
                self.conn.rollback()

    # A recording's minutes against the real ledger: the Record route's hold, then the worker's turn.
    RECORD = ["build", "me/workouts/w/w.draft.txt", "Workout 5 min", "--coach", COACH]

    def recording_engine(self, builds, during=None):
        """The engine for a priced script and its recording: `builds` the exit code of each recording in turn
        (0 stores an MP3 with its build record), `during` run as a recording starts."""
        real = worker.engine.run
        left = list(builds)

        def engine_run(root, home, argv, extra_env={}, timeout=120, cancel=None):
            if argv[:2] == ["get", "cost"]:
                return worker.engine.Result(0, PRICED, "")
            if argv and argv[0] == "build":
                if "--lint-only" in argv:
                    return worker.engine.Result(0, "ok\nSends 2,000 characters to the voice service", "")
                if during is not None:
                    during()
                code = left.pop(0) if left else 1
                if code != 0:
                    return worker.engine.Result(code, "the voice service didn't answer", "")
                folder_ = os.path.join(home, "workouts", "w")
                os.makedirs(folder_, exist_ok=True)
                with open(os.path.join(folder_, "Workout 5 min.mp3"), "wb") as f:
                    f.write(b"ID3fake-mp3")
                with open(os.path.join(folder_, "Workout 5 min.build.json"), "w", encoding="utf-8") as f:
                    f.write('{"build_id": "b0123"}')
                return worker.engine.Result(0, "built", "")
            return real(root, home, argv, extra_env=extra_env, timeout=timeout)
        return engine_run

    def script(self, messages, info):
        if not [p for m in messages[-1:] for p in m.parts if isinstance(p, ToolReturnPart)]:
            return ModelResponse(parts=[ToolCallPart("run", {"args": self.RECORD}, tool_call_id=f"b{len(messages)}")])
        return ModelResponse(parts=[TextPart("Done.")])

    def record_held(self, uk, cid, need=20, holder=None):
        """Record pressed: the turn queued and its minutes held, as the route does, then run; the job id."""
        self.assertTrue(conversations.begin_turn(self.conn, uk, cid, "Yes, record it.", None))
        self.conn.commit()
        job = self.enqueue_turn(uk, cid, self.turn_args(cid, "Yes, record it.", record=True))
        self.assertTrue(minutes.hold(self.conn, uk.user_id, job, need))
        self.conn.commit()
        self.assertEqual(self.balance(uk), 500 - need)
        if holder is not None:
            holder["job"] = job
        with mock.patch.object(providers, "model_for", return_value=FunctionModel(self.script)):
            self.assertTrue(self.run_one())
        return job

    def balance(self, uk):
        n = minutes.balance(self.conn, uk.user_id)
        total = self.conn.execute("select coalesce(sum(minutes), 0) from minute_ledger where user_id = %s",
                                  (uk.user_id,)).fetchone()[0]
        self.conn.rollback()
        self.assertEqual(total, n)   # the ledger's sum is the balance
        return n

    def test_a_recording_that_fails_after_its_hold_hands_the_minutes_back(self):
        uk = self.user()
        cid = self.start(uk)
        with mock.patch.object(worker.engine, "run", side_effect=self.recording_engine([1])):
            self.run_turn(uk, self.script, cid, line="just go")
            job = self.record_held(uk, cid)
        self.assertEqual(self.state(job), ("done", None))
        self.assertEqual(self.balance(uk), 500)

    def test_a_stored_recording_keeps_its_hold(self):
        uk = self.user()
        cid = self.start(uk)
        with mock.patch.object(worker.engine, "run", side_effect=self.recording_engine([0])):
            self.run_turn(uk, self.script, cid, line="just go")
            job = self.record_held(uk, cid)
        self.assertEqual(self.state(job), ("done", None))
        self.assertEqual(self.balance(uk), 480)

    def test_a_recording_stored_after_the_sweep_handed_its_hold_back_is_still_paid_for(self):
        uk = self.user()
        cid = self.start(uk)
        holder = {}

        def reaped_and_swept():   # the job reaped while it still runs, and its hold swept, on another connection
            with self.connect() as other:
                other.execute("update jobs set state = 'failed', error = 'interrupted', finished_at = now() "
                              "where id = %s", (holder["job"],))
                other.execute("update minute_ledger set at = now() - interval '1 hour' where user_id = %s",
                              (uk.user_id,))
                self.assertEqual(minutes.sweep(other), 1)
                other.commit()
        with mock.patch.object(worker.engine, "run", side_effect=self.recording_engine([0], reaped_and_swept)):
            self.run_turn(uk, self.script, cid, line="just go")
            self.record_held(uk, cid, holder=holder)
        self.assertEqual(self.state(holder["job"]), ("failed", "interrupted"))
        self.assertEqual(self.balance(uk), 480)   # held again as the MP3 was stored: not a free recording

    def test_a_turn_that_records_twice_on_its_own_holds_and_reserves_once(self):
        from webapp import spend
        uk = self.user()
        prefs.set_auto_record(self.conn, uk, True)
        self.conn.commit()
        cid = self.start(uk)
        calls = []

        def script(messages, info):   # the recording fails; the script is priced and recorded again
            calls.append(1)
            if len(calls) <= 2:
                return ModelResponse(parts=[ToolCallPart("run", {"args": self.RECORD}, tool_call_id=f"b{len(calls)}")])
            return ModelResponse(parts=[TextPart("Done.")])
        with mock.patch.object(worker.engine, "run", side_effect=self.recording_engine([1, 0])):
            job, conv = self.run_turn(uk, script, cid, line="just go")
        self.assertEqual(self.state(job), ("done", None))
        self.assertTrue(conv.lines[-1].get("audio"))
        self.assertEqual(spend.used(self.conn, uk, today()), 2000)   # one script's characters, not two
        self.conn.rollback()
        rows = self.conn.execute("select minutes, kept from minute_ledger where user_id = %s and kind = 'record'",
                                 (uk.user_id,)).fetchall()
        self.conn.rollback()
        self.assertEqual(len(rows), 1)   # one hold, kept with the recording
        self.assertTrue(rows[0][1])
        self.assertEqual(self.balance(uk), 500 + rows[0][0])

    def test_a_recording_on_its_own_refused_says_which_refused_and_a_failure_neither(self):
        from webapp import agent, spend
        real_reserve, real_run = spend.reserve, agent.run_turn
        seen = []

        def run_turn(model, deps, *a, **kw):
            seen.append(deps)
            return real_run(model, deps, *a, **kw)

        def full(conn, uk_, day, chars, cap):   # another tab took today's allowance
            real_reserve(conn, uk_, day, cap, cap)
            return real_reserve(conn, uk_, day, chars, cap)
        # (name, minutes on hand, spend.reserve's stand-in, (allowance_refused, minutes_refused))
        for name, have, reserve, flags in (
                ("the database failed", 500, mock.Mock(side_effect=psycopg.OperationalError("gone")), (False, False)),
                ("the allowance is spent", 500, full, (True, False)),
                ("too few minutes", 1, real_reserve, (False, True))):
            with self.subTest(name):
                user_id, uk = self.seeded_user()
                minutes.grant(self.conn, user_id, have, "gift")
                prefs.set_auto_record(self.conn, uk, True)
                self.conn.commit()
                cid = self.start(uk)
                seen.clear()
                with mock.patch.object(worker.engine, "run", side_effect=self.recording_engine([0])), \
                        mock.patch.object(spend, "reserve", side_effect=reserve), \
                        mock.patch.object(agent, "run_turn", side_effect=run_turn), \
                        mock.patch.object(worker.log, "failure") as failure:
                    job, conv = self.run_turn(uk, self.script, cid, line="just go")
                self.assertEqual(self.state(job), ("done", None))
                self.assertIsNotNone(conv.offer)   # the Record button
                self.assertEqual((seen[0].allowance_refused, seen[0].minutes_refused), flags)
                self.assertEqual(failure.called, name == "the database failed")   # a failure is logged
                self.assertEqual(self.balance(uk), have)   # nothing held


class Lanes(JobsCase):
    """An enrichment runs in a lane of its own (0.77.0), beside a turn, one at a time; the quick lane has no job kind
    of its own since 0.88.0 and claims nothing."""

    def test_enrichment_runs_beside_a_turn_one_at_a_time(self):
        _, uk = self.make_user()
        turn = enqueue(self.conn, uk, "turn", {})
        first = enqueue(self.conn, uk, "enrich", {})
        second = enqueue(self.conn, uk, "enrich", {})
        self.assertEqual(jobs.claim(self.conn).id, turn)                # the main lane never takes the others
        self.assertIsNone(jobs.claim(self.conn))
        self.assertEqual(jobs.claim(self.conn, "enrich").id, first)     # beside the running turn
        self.assertIsNone(jobs.claim(self.conn, "enrich"))              # but one enrichment at a time
        self.assertIsNone(jobs.claim(self.conn, "quick"))
        with self.assertRaises(ValueError):
            jobs.claim(self.conn, "side")
        self.conn.execute("update jobs set state = 'done' where id = %s", (first,))
        self.conn.commit()
        self.assertEqual(jobs.claim(self.conn, "enrich").id, second)

    def test_the_unique_index_holds_one_running_enrichment(self):
        _, uk = self.make_user()
        a, b = enqueue(self.conn, uk, "enrich", {}), enqueue(self.conn, uk, "enrich", {})
        self.conn.execute("update jobs set state = 'running' where id = %s", (a,))
        self.conn.commit()
        with self.assertRaises(psycopg.errors.UniqueViolation):
            self.conn.execute("update jobs set state = 'running' where id = %s", (b,))
        self.conn.rollback()


class Slots(JobsCase):
    """Several main-lane loops in one worker (HARMONICFITNESS_WORKER_SLOTS, 0.77.0)."""

    def test_two_listeners_turns_run_side_by_side(self):
        _, a = self.make_user()
        _, b = self.make_user()
        first, second = enqueue(self.conn, a, "turn", {}), enqueue(self.conn, b, "turn", {})
        other = self.connect()
        self.addCleanup(other.close)
        self.assertEqual(jobs.claim(self.conn).id, first)
        self.assertEqual(jobs.claim(other).id, second)   # a second slot isn't held up by the first's

    def test_only_the_upkeep_lane_reaps_and_sweeps(self):
        from unittest import mock
        with mock.patch.object(jobs, "reap") as reap, mock.patch.object(upkeep, "due", return_value=False):
            worker.run_one(self.conn, self.settings, connect=self.connect, upkeep=False)
            reap.assert_not_called()
            worker.run_one(self.conn, self.settings, connect=self.connect, lane="quick", upkeep=True)
            reap.assert_called_once()
            worker.run_one(self.conn, self.settings, connect=self.connect)   # the main lane alone, as before
            self.assertEqual(reap.call_count, 2)


class Resilience(JobsCase):
    """0.76.0: what a job made survives a dropped connection, events never commit the job's own work, a deploy stops a
    job cleanly, and the main lane outlives an unexpected error."""

    def handler(self, fn):
        patch = mock.patch.dict(worker.HANDLERS, {"brief": fn})
        patch.start()
        self.addCleanup(patch.stop)

    def test_what_a_job_saves_survives_a_dropped_connection_and_a_progress_line_never_commits_it(self):
        def dropped(ctx):
            ctx.conn.close()   # the database closed it mid-job, as it does now and then
            ctx.retrying(lambda: (store.put(ctx.conn, ctx.uk, "notes/made.md", b"paid for"), ctx.conn.commit()))
            ctx.save({}, {})
            return {"ok": True}

        def half_done(ctx):
            store.put(ctx.conn, ctx.uk, "notes/half.md", b"not yet")   # not committed
            ctx.say("step", text="Working", failed=False)
            ctx.conn.rollback()
            return {"ok": True}
        for name, fn in (("connection dropped", dropped), ("progress line", half_done)):
            with self.subTest(name):
                _, uk = self.seeded_user()
                job = enqueue(self.conn, uk, "brief", self.brief_args())
                with mock.patch.dict(worker.HANDLERS, {"brief": fn}):
                    if fn is dropped:
                        main = self.connect()
                        self.addCleanup(main.close)
                        with mock.patch("sys.stderr"):
                            self.assertTrue(worker.run_one(main, self.settings, connect=self.connect))
                    else:
                        self.assertTrue(self.run_one())
                if fn is dropped:
                    self.assertEqual(self.state(job), ("done", None))   # done now, not reaped two minutes on
                    self.assertEqual(store.read_one(self.conn, uk, "notes/made.md")[1], b"paid for")
                else:
                    self.assertIsNone(store.read_one(self.conn, uk, "notes/half.md"))
                    self.assertIn("step", [b["stage"] for _, b in jobs.events(self.conn, uk, job)])
                self.conn.rollback()

    def test_a_deploy_stops_a_long_job_cleanly(self):
        _, uk = self.make_user()

        def long(ctx):
            ctx.cancel.wait(10)
            raise worker.JobFailed(ctx.why_stopped())
        self.handler(long)
        stopping = threading.Event()
        stopping.set()   # SIGTERM came in while it ran
        job = enqueue(self.conn, uk, "brief", self.brief_args())
        with mock.patch("sys.stderr"), mock.patch.object(heartbeat, "DRAIN_SECONDS", 0.2), \
                mock.patch.object(heartbeat, "STOP_POLL", 0.05):
            began = time.monotonic()
            self.assertTrue(worker.run_one(self.conn, self.settings, connect=self.connect, stopping=stopping))
        self.assertLess(time.monotonic() - began, 5)
        self.assertEqual(self.state(job), ("failed", worker.RESTARTED))
        self.conn.rollback()

    def test_the_main_lane_outlives_an_unexpected_error(self):
        stopping = threading.Event()
        runs = []

        def serve(settings, stop, lane="main"):
            runs.append(lane)
            if len(runs) == 1:
                raise KeyError("a bug")
            stop.set()
        with mock.patch.object(worker, "serve", side_effect=serve), mock.patch.object(worker, "RECONNECT_WAIT", 0), \
                mock.patch("sys.stderr"):
            worker._lane(self.settings, stopping, "main")
        self.assertEqual(runs, ["main", "main"])
