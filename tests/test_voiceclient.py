"""A stock local coach speaking through the voice service (HARMONICFITNESS_VOICE_URL): the clips and their take
check's verdicts land in the clip cache as the local path leaves them, a cold or dropped service is tried once more
and then stops the build cleanly, the cache key comes from the pins, and only the configured voice URL may be plain
http (on Fly's private network). No network: net.opener is faked, or a fake service runs on this computer."""
import base64
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import helpers  # noqa: E402,F401  (puts tools/ on the path)

import cli  # noqa: E402
import clipcache  # noqa: E402
import coachpick  # noqa: E402
import coaches  # noqa: E402
import engines  # noqa: E402
import errors  # noqa: E402
import net  # noqa: E402
import paths  # noqa: E402
import personas  # noqa: E402
import routes  # noqa: E402
import verify  # noqa: E402
import voiceclient  # noqa: E402
import voices  # noqa: E402
from fakes import FakeService, tone_pcm  # noqa: E402

URL = "http://harmonicfitness-voice.flycast"
TOKEN = "voice-token-NEVERPRINT-42"
NO_LOCAL = {"local": "no", "local_hw": "no", "local_engine": "", "local_reason": "nothing local on the site"}


def verdict_for(text, seed, takes=1, ok=True, missed=()):
    return {"ok": ok, "missed_cues": list(missed), "problems": [], "heard": text, "seed": seed, "takes": takes,
            "checker": verify.checker_id()}


def answer_for(voice, body, busy_s=1.5, takes=1, **verdict):
    """The service's answer to request `body` (a dict), every clip a short tone with a verdict."""
    clips = []
    for c in body["clips"]:
        pcm = tone_pcm(0.4)
        clips.append({"text": c["text"], "seed": c["seed"] + takes - 1, "pcm_b64": base64.b64encode(pcm).decode(),
                      "verdict": verdict_for(c["text"], c["seed"] + takes - 1, takes=takes, **verdict),
                      "speech_s": len(pcm) / 2 / engines.SR})
    return {"runtime": engines.runtime(voice), "busy_s": busy_s, "clips": clips}


class _Response(io.BytesIO):
    status = 200

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class FakeOpener:
    """Stands in for net.opener(): each open() takes the next of `script` (an exception to raise, or "ok" for an
    answer made from the request), and keeps what was sent."""

    def __init__(self, voice, script, **answer):
        self.voice, self.script, self.answer, self.sent = voice, list(script), answer, []

    def open(self, req, timeout=None):
        body = json.loads(req.data)
        self.sent.append((req, body, timeout))
        step = self.script.pop(0) if self.script else "ok"
        if isinstance(step, BaseException):
            raise step
        return _Response(json.dumps(answer_for(self.voice, body, **self.answer)).encode())


def http_error(code, body=b'{"detail": "no"}'):
    return urllib.error.HTTPError(URL + "/render", code, "status", {}, io.BytesIO(body))


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(helpers.home(os.path.join(self.d, "me")))
        os.makedirs(paths.CACHE, exist_ok=True)
        stack.enter_context(mock.patch.object(paths, "VOICE_URL", URL))
        stack.enter_context(mock.patch.object(voiceclient, "RETRY_WAIT", 0))
        stack.enter_context(mock.patch.dict(os.environ, {"HARMONICFITNESS_VOICE_URL": URL,
                                                         "HARMONICFITNESS_VOICE_TOKEN": TOKEN}))
        self.voice = personas.voice_for(personas.lookup("Coach Mike"), "local")
        self.cache_path = clipcache.clip_cache(self.voice, 42)

    def render(self, opener, todo, check=True):
        with mock.patch.object(net, "opener", return_value=opener), contextlib.redirect_stdout(io.StringIO()):
            return voiceclient.render(self.voice, todo, self.cache_path, check=check)

    def test_a_local_coach_speaks_remotely_when_a_voice_url_is_set(self):
        self.assertEqual(self.voice["backend"], "remote")
        with mock.patch.object(paths, "VOICE_URL", None):
            plain = personas.voice_for(personas.lookup("Coach Mike"), "local")
        self.assertEqual(set(plain), set(self.voice))   # the same shape: the address is read from paths, not the dict
        self.assertEqual(plain["backend"], "phonon")
        with mock.patch.object(engines, "_version", return_value=voices.PHONON_VERSION):   # a pinned local install
            self.assertEqual(clipcache.clip_cache(plain, 42)("Hello."), self.cache_path("Hello."))   # one clip, either way

    def test_remote_clips_land_in_the_cache_with_their_verdicts(self):
        todo = [("Set your feet, and press.", 42), ("Good. Rest now.", 42)]
        opener = FakeOpener(self.voice, ["ok"], takes=2)
        got = self.render(opener, todo)
        req, body, timeout = opener.sent[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.full_url, URL + "/render")
        self.assertEqual(req.get_header("Authorization"), f"Bearer {TOKEN}")
        self.assertEqual(body["coach"], self.voice["persona"])
        self.assertEqual([(c["text"], c["seed"]) for c in body["clips"]], todo)
        self.assertTrue(body["check"])
        self.assertEqual(body["key"], self.voice["key"])   # the key its clips are cached under, for the service to match
        self.assertIsNotNone(timeout)
        for text, _ in todo:
            self.assertTrue(clipcache.cached(self.cache_path(text)))
            with open(self.cache_path(text), "rb") as f:
                self.assertEqual(f.read(), tone_pcm(0.4))
            v = clipcache.verdict(clipcache.check_path(self.cache_path, text))
            self.assertIsNotNone(v, text)   # where, and as, the local take check leaves it
            self.assertEqual(v["takes"], 2)
        self.assertEqual(got["retakes"], 2)
        self.assertGreater(got["busy_s"], 0)
        self.assertGreater(got["speech_s"], 0)

    def test_a_batch_holds_a_bounded_number_of_clips(self):
        todo = [(f"Line number {n}, and breathe.", 42) for n in range(voiceclient.BATCH + 3)]
        opener = FakeOpener(self.voice, [])
        self.render(opener, todo)
        self.assertEqual(len(opener.sent), 2)
        self.assertTrue(all(len(body["clips"]) <= voiceclient.BATCH for _, body, _ in opener.sent))

    def test_batches_close_on_predicted_speech_as_well_as_count(self):
        short = [(f"Line {n}, go.", 42) for n in range(12)]
        long = [(f"Line {n}: " + "keep the hips square and the ribs down, breathing slow and steady, " * 8, 42)
                for n in range(12)]
        rate = voices.pace(self.voice)[0]
        per = voices.clip_seconds(long[0][0], self.voice, rate)
        cap = voiceclient.BATCH_SECONDS
        with mock.patch.object(voiceclient, "BATCH_SECONDS", max(cap, 3.5 * per)):   # some long lines share a batch
            sent = {}
            for name, todo in (("short", short), ("long", long)):
                opener = FakeOpener(self.voice, [])
                self.render(opener, todo)
                sent[name] = [body["clips"] for _, body, _ in opener.sent]
                self.assertEqual([(c["text"], c["seed"]) for b in sent[name] for c in b], todo)   # every line, in order
                for batch in sent[name]:
                    self.assertLessEqual(len(batch), voiceclient.BATCH)
                    secs = [voices.clip_seconds(c["text"], self.voice, rate) for c in batch]
                    self.assertTrue(len(batch) == 1 or sum(secs) <= voiceclient.BATCH_SECONDS, name)
            self.assertGreater(len(sent["long"]), len(sent["short"]))
        with mock.patch.object(voiceclient, "BATCH_SECONDS", per / 2):   # a line over the cap goes alone
            opener = FakeOpener(self.voice, [])
            self.render(opener, long[:3])
            self.assertEqual([len(body["clips"]) for _, body, _ in opener.sent], [1, 1, 1])

    def test_a_retry_waits_a_moment_first(self):
        todo = [("Set your feet, and press.", 42)]
        with mock.patch.object(voiceclient.time, "sleep") as slept:
            self.render(FakeOpener(self.voice, [ConnectionResetError("reset")]), todo)
        slept.assert_called_once_with(voiceclient.RETRY_WAIT)

    def test_a_line_the_voice_cant_speak_is_the_scripts_to_fix_not_the_service_down(self):
        todo = [("Set your feet, and press.", 42)]
        body = json.dumps({"error": 'a line came out empty ("Set your feet, and press....): reword it'}).encode()
        for given in (body, b"not json"):
            opener = FakeOpener(self.voice, [http_error(422, given)])
            with self.assertRaises(errors.RenderStopped) as e:
                self.render(opener, todo)
            self.assertEqual(len(opener.sent), 1)   # never sent twice
            self.assertNotIsInstance(e.exception, errors.VoiceServiceError)
            self.assertNotIn(errors.VoiceServiceError.DOWN.casefold(), str(e.exception).casefold())
        self.assertIn("Set your feet", str(self._refused(body)))

    def _refused(self, body):
        with self.assertRaises(errors.RenderStopped) as e:
            self.render(FakeOpener(self.voice, [http_error(422, body)]), [("Set your feet, and press.", 42)])
        return e.exception

    def test_a_cold_or_dropped_voice_service_retries_once_then_fails(self):
        todo = [("Set your feet, and press.", 42)]
        for drop in (urllib.error.URLError(ConnectionRefusedError("refused")), ConnectionResetError("reset"),
                     TimeoutError("timed out"), http_error(503)):
            opener = FakeOpener(self.voice, [drop])
            self.render(opener, todo)
            self.assertEqual(len(opener.sent), 2, drop)
            self.assertTrue(clipcache.cached(self.cache_path(todo[0][0])))
            os.remove(self.cache_path(todo[0][0]))
        opener = FakeOpener(self.voice, [ConnectionResetError("reset"), ConnectionResetError("reset")])
        with self.assertRaises(errors.VoiceServiceError) as e:   # the web app tells the listener it isn't answering
            self.render(opener, todo)
        self.assertTrue(str(e.exception).startswith(errors.VoiceServiceError.DOWN))
        self.assertEqual(len(opener.sent), 2)
        self.assertFalse(clipcache.cached(self.cache_path(todo[0][0])))

    def test_a_refused_token_or_request_is_never_retried(self):
        todo = [("Set your feet, and press.", 42)]
        for code in (401, 400, 404, 409, 422):
            opener = FakeOpener(self.voice, [http_error(code)])
            with self.assertRaises(errors.RenderStopped if code == 422 else errors.EngineError) as e:
                self.render(opener, todo)
            self.assertEqual(len(opener.sent), 1, code)
            self.assertNotIn(TOKEN, str(e.exception))
        opener = FakeOpener(self.voice, [net.Redirected("https://elsewhere.example/render", 302)])
        with self.assertRaises(errors.EngineError):
            self.render(opener, todo)
        self.assertEqual(len(opener.sent), 1)

    def test_a_voice_key_the_service_doesnt_share_caches_nothing(self):
        todo = [("Set your feet, and press.", 42)]
        opener = FakeOpener(self.voice, [http_error(409, b'{"error": "the voice here differs"}')])
        with self.assertRaises(errors.VoiceServiceError) as e:
            self.render(opener, todo)
        self.assertIn("409", str(e.exception))
        self.assertIn("the voice here differs", str(e.exception))
        self.assertEqual(len(opener.sent), 1)
        self.assertFalse(clipcache.cached(self.cache_path(todo[0][0])))

    def test_the_token_is_scrubbed_like_a_key(self):
        import redact
        self.assertNotIn(TOKEN, redact.scrub(f"Authorization: Bearer {TOKEN}"))

    def test_no_token_sends_nothing(self):
        opener = FakeOpener(self.voice, [])
        with mock.patch.dict(os.environ, {"HARMONICFITNESS_VOICE_TOKEN": ""}):
            with self.assertRaises(errors.EngineError):
                self.render(opener, [("Set your feet, and press.", 42)])
        self.assertEqual(opener.sent, [])

    def test_a_voice_url_off_the_private_network_sends_nothing(self):
        opener = FakeOpener(self.voice, [])
        for bad in ("http://voice.example.org", "ftp://harmonicfitness-voice.flycast"):
            with mock.patch.object(paths, "VOICE_URL", bad), mock.patch.dict(os.environ, {"HARMONICFITNESS_VOICE_URL": bad}):
                with self.assertRaises(errors.EngineError):
                    self.render(opener, [("Set your feet, and press.", 42)])
        self.assertEqual(opener.sent, [])

    def test_an_answer_that_doesnt_fit_caches_nothing(self):
        todo = [("Set your feet, and press.", 42), ("Good. Rest now.", 42)]

        def broken(change):
            opener = FakeOpener(self.voice, [])
            real = opener.open

            def open_(req, timeout=None):
                answer = json.loads(real(req, timeout).read())
                change(answer)
                return _Response(json.dumps(answer).encode())
            opener.open = open_
            return opener
        for change in (lambda a: a.update(runtime="ptts 9.9.9 other"),
                       lambda a: a.update(clips=[]),
                       lambda a: a["clips"][0].update(text="Something else."),
                       lambda a: a["clips"][0].update(pcm_b64="not base64!"),
                       lambda a: a["clips"][0].update(pcm_b64=base64.b64encode(b"\x00\x01\x02").decode()),
                       lambda a: a["clips"][0].update(verdict={"ok": True}),
                       lambda a: a["clips"][0].update(verdict={"ok": False, "missed_cues": [],
                                                               "checker": verify.checker_id()}),
                       lambda a: a["clips"][-1]["verdict"].update(takes="2"),
                       lambda a: a["clips"][-1]["verdict"].update(takes=True),
                       lambda a: a["clips"][-1]["verdict"].update(takes=0),
                       lambda a: a.pop("busy_s")):
            with self.assertRaises(errors.HarmonicFitnessError):
                self.render(broken(change), todo)
            for text, _ in todo:   # checked before any is cached: not even the first, when the last doesn't fit
                self.assertFalse(clipcache.cached(self.cache_path(text)))

    def test_a_line_too_long_for_one_request_sends_nothing(self):
        opener = FakeOpener(self.voice, [])
        with self.assertRaises(errors.RenderStopped):
            self.render(opener, [("word " * (voiceclient.MAX_CHARS // 5 + 1), 42)])
        self.assertEqual(opener.sent, [])

    def test_remote_runtime_comes_from_the_pins(self):
        with mock.patch.object(engines, "_version", return_value=None):
            missing = engines.runtime(self.voice)
        with mock.patch.object(engines, "_version", return_value="0.0.1"):
            other = engines.runtime(self.voice)
        self.assertEqual(missing, other)
        self.assertIn(voices.PHONON_VERSION, missing)
        local = dict(self.voice, backend="phonon")
        with mock.patch.object(engines, "_version", return_value=voices.PHONON_VERSION):
            self.assertEqual(engines.runtime(local), missing)   # the clip a pinned local install would cache


class Network(unittest.TestCase):
    def test_voice_url_http_allowed_only_for_flycast_or_internal_and_only_as_configured(self):
        for url in ("http://harmonicfitness-voice.flycast", "http://harmonicfitness-voice.internal:8080",
                    "http://HARMONICFITNESS-VOICE.FLYCAST/"):
            self.assertTrue(net.allowed_base(url, voice_url=url), url)
            self.assertFalse(net.allowed_base(url), url)   # any other caller: https or this computer only
        configured = "http://harmonicfitness-voice.flycast"
        self.assertTrue(net.allowed_base(configured + "/", voice_url=configured))
        self.assertFalse(net.allowed_base("http://other.flycast", voice_url=configured))   # only the one configured
        for url in ("http://x.flycast.evil.com", "http://x.flycast@evil.com", "http://evil.com/a.flycast",
                    "http://evil.com", "ftp://harmonicfitness-voice.flycast", "http://.flycast"):
            self.assertFalse(net.allowed_base(url, voice_url=configured), url)
            self.assertFalse(net.allowed_base(url, voice_url=url), url)   # never, even when it's the one configured
        for url in ("https://x", "http://localhost:8000"):   # what was allowed stays allowed
            self.assertTrue(net.allowed_base(url, voice_url=configured), url)


class WebMode(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(helpers.home(os.path.join(self.d, "me")))
        os.makedirs(paths.PERSONAS, exist_ok=True)
        stack.enter_context(mock.patch.object(paths, "WEB", True))
        stack.enter_context(mock.patch.object(routes, "local_installed", return_value=False))
        stack.enter_context(mock.patch.object(routes, "computer", return_value=NO_LOCAL))

    def listed(self):
        return {c["slug"]: c for c in coaches.listing()}

    def test_web_mode_offers_a_local_coach_only_with_a_voice_service(self):
        mike = personas.lookup("Coach Mike")
        with mock.patch.object(paths, "VOICE_URL", None):
            self.assertFalse(routes.usable("local", mike)[0])
            self.assertFalse(self.listed()[mike.slug]["speaks_here"])
            self.assertTrue(coachpick.default().is_web)
            with self.assertRaises(errors.RouteUnavailable):
                coachpick.pick(["local"], mike)
        with mock.patch.object(paths, "VOICE_URL", URL):
            self.assertTrue(routes.usable("local", mike)[0])
            self.assertTrue(self.listed()[mike.slug]["speaks_here"])
            self.assertEqual(coachpick.default().slug, coachpick.STAND_IN)
            self.assertEqual(coachpick.pick(["local"], mike), "local")
            self.assertEqual(personas.voice_for(mike, "local")["backend"], "remote")


DRAFT = os.path.join(ROOT, "tests", "fixtures", "example.draft.txt")


class RemoteCost(unittest.TestCase):
    """What a recording on the voice service is offered at: its speech, at the bench's machine time a second of
    speech, at the machine's price. Busy time is unknown until the render, so this is the house estimate."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        home = os.path.join(self.d, "me")
        shutil.copytree(os.path.join(ROOT, "me.example"), home)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(helpers.home(home))

    def test_a_remote_coach_is_priced_by_its_speech(self):
        import cost
        mike = personas.lookup("Coach Mike")
        with mock.patch.object(paths, "VOICE_URL", URL):
            got = cost.cost("Coach Mike", 6000)
            rate, _ = voices.pace(personas.voice_for(mike, "local"))
        self.assertEqual(got["service"], "voice-service")
        self.assertEqual(got["chars"], 6000)
        self.assertFalse(got["pending_design"])
        self.assertAlmostEqual(got["speech_s"], 6000 / rate, places=0)
        self.assertAlmostEqual(got["usd"], got["speech_s"] * voices.VOICE_BUSY_SHARE * voices.VOICE_USD_PER_SECOND,
                               places=4)
        with mock.patch.object(paths, "VOICE_URL", None), self.assertRaises(errors.UsageError):
            cost.cost("Coach Mike", 6000)   # spoken on this computer: nothing to price


class RemoteRender(unittest.TestCase):
    """render.run with a stock local coach on a voice service (a fake one on this computer): the record says the
    route, the estimate and the service's take check; a line that lost its cue in every take stops the build."""

    def setUp(self):
        import render
        self.render = render
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.home = os.path.join(self.d, "me")
        shutil.copytree(os.path.join(ROOT, "me.example"), self.home)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(helpers.home(self.home))
        stack.enter_context(mock.patch.object(render, "preflight", return_value="ffmpeg"))
        stack.enter_context(mock.patch.object(voiceclient, "RETRY_WAIT", 0))
        stack.enter_context(mock.patch.object(render, "encode", side_effect=self.fake_encode))
        stack.enter_context(mock.patch.object(engines, "speaker", side_effect=AssertionError("spoke locally")))
        stack.enter_context(mock.patch.object(engines, "listener", side_effect=AssertionError("heard locally")))
        with open(DRAFT, encoding="utf-8") as f:
            self.text = f.read()

    @staticmethod
    def fake_encode(pcm, out, title):
        with open(out, "wb") as f:
            f.write(b"an mp3")

    def run_on(self, answer):
        import draft
        with FakeService(answer) as fake:
            with mock.patch.object(paths, "VOICE_URL", fake.url), \
                    mock.patch.dict(os.environ, {"HARMONICFITNESS_VOICE_URL": fake.url,
                                                 "HARMONICFITNESS_VOICE_TOKEN": TOKEN}):
                voice = personas.voice_for(personas.lookup("Coach Mike"), "local")
                self.voice = voice

                def main():
                    self.render.run(draft.parse(self.text), voice, os.path.join(self.d, "x.mp3"), DRAFT,
                                    hashlib.sha256(self.text.encode("utf-8")).hexdigest())
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                    code = cli.run(main)
        return code, out.getvalue(), fake.requests

    def record(self):
        with open(os.path.join(self.home, "workouts", ".logs", "builds.jsonl"), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()][-1]

    def serve(self, **verdict):
        def answer(req):
            if req.headers.get("authorization") != f"Bearer {TOKEN}":
                return 401, {}, b"{}"
            body = json.loads(req.body)
            return 200, {"Content-Type": "application/json"}, json.dumps(
                answer_for(self.voice, body, busy_s=2.0, **verdict)).encode()
        return answer

    def test_a_remote_render_records_its_route_cost_and_check(self):
        code, out, sent = self.run_on(self.serve())
        self.assertEqual(code, cli.OK, out)
        self.assertNotIn(TOKEN, out)
        rec = self.record()
        self.assertEqual(rec["route"], "voice-service")
        self.assertAlmostEqual(rec["usd_estimate"], 2.0 * len(sent) * voices.VOICE_USD_PER_SECOND, places=6)
        self.assertTrue(rec["check"]["checked"])
        self.assertEqual(rec["check"]["missed_cues"], [])
        # a second build finds every clip cached and checked: nothing is sent
        code, out, again = self.run_on(self.serve())
        self.assertEqual(code, cli.OK, out)
        self.assertEqual(again, [])
        self.assertEqual(self.record()["usd_estimate"], 0)

    def failed(self):
        log = os.path.join(self.home, "workouts", ".logs", "builds.jsonl")
        if not os.path.exists(log):
            return []
        with open(log, encoding="utf-8") as f:
            return [r for r in map(json.loads, filter(str.strip, f)) if r.get("kind") == "failed"]

    def test_a_remote_render_that_stops_partway_records_its_machine_time(self):
        import records
        answered = []

        def first_only(req):
            if answered:
                return 503, {}, b"{}"
            answered.append(req)
            return self.serve()(req)
        with mock.patch.object(voiceclient, "BATCH", 1):
            code, out, sent = self.run_on(first_only)
        self.assertNotEqual(code, cli.OK, out)
        self.assertEqual(len(sent), 3)   # one batch answered, the next tried twice
        failed = self.failed()
        self.assertEqual(len(failed), 1, out)
        self.assertIsNotNone(records.parse(failed[0]))
        self.assertEqual(failed[0]["route"], "voice-service")
        self.assertAlmostEqual(failed[0]["usd_estimate"], 2.0 * voices.VOICE_USD_PER_SECOND, places=6)
        self.assertNotIn(TOKEN, json.dumps(failed[0]))

    def test_a_remote_render_with_no_mp3_after_it_records_its_machine_time(self):
        with mock.patch.object(self.render, "encode", side_effect=OSError("disk full")):
            code, out, sent = self.run_on(self.serve())
        self.assertNotEqual(code, cli.OK, out)
        failed = self.failed()
        self.assertEqual(len(failed), 1, out)
        self.assertAlmostEqual(failed[0]["usd_estimate"], 2.0 * len(sent) * voices.VOICE_USD_PER_SECOND, places=6)

    def test_a_remote_render_keeps_to_the_approved_characters(self):
        import draft
        with FakeService(self.serve()) as fake:
            with mock.patch.object(paths, "VOICE_URL", fake.url), \
                    mock.patch.dict(os.environ, {"HARMONICFITNESS_VOICE_URL": fake.url,
                                                 "HARMONICFITNESS_VOICE_TOKEN": TOKEN}):
                self.voice = personas.voice_for(personas.lookup("Coach Mike"), "local")
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(errors.RenderStopped):
                    self.render.run(draft.parse(self.text), self.voice, os.path.join(self.d, "x.mp3"), DRAFT,
                                    hashlib.sha256(self.text.encode("utf-8")).hexdigest(), max_chars=10)
            self.assertEqual(fake.requests, [])   # nothing sent, nothing spent
        self.assertEqual(self.failed(), [])

    def test_a_story_s_number_lost_in_every_take_never_stops_the_build(self):
        story = "In nineteen sixty-nine, two people walked on the Moon while a third circled overhead, waiting to fly them home."
        self.assertIn(story, self.text)
        self.text = self.text.replace(story, f"[story] {story} [/story]")

        def older_service(req):   # an older voice service: it ignores cues, so the story's "nineteen" misses in every take
            body = json.loads(req.body)
            answer = answer_for(self.voice, body, busy_s=2.0)
            for c in answer["clips"]:
                if "nineteen" in c["text"]:
                    c["verdict"].update(ok=False, missed_cues=["nineteen"], takes=4)
            return 200, {"Content-Type": "application/json"}, json.dumps(answer).encode()
        code, out, sent = self.run_on(older_service)
        self.assertEqual(code, cli.OK, out)
        clips = [c for r in sent for c in json.loads(r.body)["clips"]]
        told = [c for c in clips if "nineteen" in c["text"]]
        self.assertEqual([c.get("cues") for c in told], ["Small circles forward, slow and smooth."])
        self.assertTrue(all("cues" not in c for c in clips if "nineteen" not in c["text"]))
        self.assertEqual(self.record()["check"]["missed_cues"], [])

    def test_a_cue_lost_in_every_remote_take_stops_the_build(self):
        code, out, _ = self.run_on(self.serve(ok=False, missed=["rest"], takes=4))
        self.assertEqual(code, cli.ISSUES, out)
        self.assertNotIn("Traceback", out)
        self.assertRegex(out, r"(?m)^\s+#1 \S")   # the line's segment, as the site finds it (writers.SEGMENT_ISSUE)


class CheckerPrecision(unittest.TestCase):
    """The int8 take checker heard gibberish on an x86 processor without VNNI (the voice machine, 2026-12-20)
    unless onnxruntime multiplies exactly: it must load with voices.CHECK_SESSION, and verdicts made without it
    must not be trusted."""

    def test_the_checker_loads_with_its_session_options(self):
        got = {}

        class Options:
            def add_session_config_entry(self, k, v):
                got[k] = v

        fake_ort = mock.MagicMock(SessionOptions=Options)
        fake_asr = mock.MagicMock()
        try:   # CI's engine environment has no numpy, which listener() imports before anything else
            import numpy
        except ImportError:
            numpy = mock.MagicMock()
        with mock.patch.dict(sys.modules, {"onnx_asr": fake_asr, "onnxruntime": fake_ort, "numpy": numpy}), \
                mock.patch.object(voices, "checker_present", return_value=True):
            engines.listener()
        self.assertEqual(got, voices.CHECK_SESSION)
        self.assertIn("session.x64quantprecision", got)
        self.assertIsInstance(fake_asr.load_model.call_args.kwargs["sess_options"], Options)

    def test_a_verdict_made_without_them_is_heard_again(self):
        now = verify.checker_id()
        with mock.patch.object(voices, "CHECK_SESSION", {}):
            self.assertNotEqual(verify.checker_id(), now)
        with mock.patch.object(voices, "CHECK_QUANT", "fp32"):
            self.assertNotEqual(verify.checker_id(), now)


if __name__ == "__main__":
    unittest.main()
