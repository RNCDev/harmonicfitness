"""The voice service (web/voiceservice/app.py): its token, the coaches it speaks, its batch limits, its pins, and a take
check that leaves in the clip cache exactly what the local take check would. No database, network or models:
engines.speaker and engines.listener are faked, and the engine's own client (tools/voiceclient.py) talks to the
service through FastAPI's TestClient."""
import array
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from fastapi.testclient import TestClient  # noqa: E402

from voiceservice import app as service  # noqa: E402

engines, personas, render, verify, voiceclient, voices, clipcache, paths, net = (
    service.engines, service.personas, service.render, service.verify, service.voiceclient, service.voices,
    service.clipcache, service.paths, service.net)

TOKEN = "voice-token-NEVERPRINT-42"
SLUG = "coach-mike-local"
URL = "http://127.0.0.1:8080"
LINE = "Step to the left, and go."


def tone(seconds, seed):
    """A take of `seconds`: a steady square wave, its first sample marked by the seed so each take differs."""
    n = max(int(seconds * engines.SR), 1)
    a = array.array("h", (6000 if (k // 20) % 2 else -6000 for k in range(n)))
    a[0] = seed % 30000
    return a.tobytes()


class Fakes:
    """engines.speaker and engines.listener stand-ins: a take of the line's predicted length, and ears that drop
    "left" from the takes whose seed is in `mishear`."""

    def __init__(self, mishear=()):
        self.mishear, self.takes, self.loads, self.hears = set(mishear), {}, 0, 0

    def speaker(self, voice, trimmed=True, loaded=None):
        self.loads += 1

        def say(text, seed):
            pcm = tone(voices.clip_seconds(text, voice), seed)
            self.takes[pcm] = (text, seed)
            return pcm
        return say

    def listener(self, threads=None):
        self.hears += 1

        def hear(pcm):
            text, seed = self.takes[pcm]
            return text.replace("left", "") if seed in self.mishear else text
        return hear

    @contextlib.contextmanager
    def on(self):
        with mock.patch.object(engines, "speaker", self.speaker), mock.patch.object(engines, "listener", self.listener):
            yield


def app(**settings):
    return service.create_app(service.Settings(**{"token": TOKEN, "pins": lambda: [], **settings}))


def body(clips=None, coach=SLUG, check=True):
    return {"coach": coach, "slow": voices.SLOW, "check": check, "clips": clips or [{"text": LINE, "seed": 42}]}


def auth(token=TOKEN):
    return {"Authorization": f"Bearer {token}"}


class _Answer(io.BytesIO):
    status = 200

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class Through:
    """net.opener() for tools/voiceclient.py, sending each request into the service's TestClient."""

    def __init__(self, client):
        self.client = client

    def open(self, req, timeout=None):
        got = self.client.post("/render", content=req.data, headers=dict(req.header_items()))
        if got.status_code != 200:
            raise urllib.error.HTTPError(req.full_url, got.status_code, "refused", {}, io.BytesIO(got.content))
        return _Answer(got.content)


class VoiceService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def coach(self, remote):
        p = next(p for p in personas.load_all(paths.SHIPPED) if p.slug == SLUG)
        with mock.patch.object(paths, "VOICE_URL", URL if remote else None):
            return personas.voice_for(p, "local")

    def cache(self, name, voice, seed=42):
        where = tempfile.mkdtemp(prefix=name, dir=self.tmp)
        return lambda text: os.path.join(where, hashlib.sha256(f"{voice['key']}|{seed}|{text}".encode())
                                         .hexdigest()[:24] + ".pcm")

    def test_the_voice_service_refuses_without_its_token(self):
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            for headers in ({}, auth("wrong"), {"Authorization": TOKEN}, auth(TOKEN + "x")):
                got = c.post("/render", json=body(), headers=headers)
                self.assertEqual(got.status_code, 401, headers)
                self.assertNotIn(TOKEN, got.text)
            # an unparseable body is still refused for its token first: nothing about the request is read
            self.assertEqual(c.post("/render", content=b"{not json", headers=auth("wrong")).status_code, 401)
        with fakes.on(), TestClient(app(token="")) as c:   # no token set on the service: every request refused
            self.assertEqual(c.post("/render", json=body(), headers=auth("")).status_code, 401)
            self.assertEqual(c.post("/render", json=body(), headers={"Authorization": "Bearer "}).status_code, 401)
        self.assertEqual((fakes.loads, fakes.hears), (0, 0))   # nothing rendered or heard

    def test_a_slug_that_is_not_a_shipped_local_coach_is_refused(self):
        web_coach = next(p.slug for p in personas.load_all(paths.SHIPPED) if p.is_web)
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            for coach in (web_coach, "coach-nobody-local", "../coaches/" + SLUG, "Coach Mike", "", None, 7):
                got = c.post("/render", json=body(coach=coach), headers=auth())
                self.assertTrue(400 <= got.status_code < 500 and got.status_code != 401, (coach, got.status_code))
            self.assertEqual(c.post("/render", json=body(), headers=auth()).status_code, 200)

    def test_every_shipped_local_coach_speaks_at_its_own_pace(self):
        local = [p for p in personas.load_all(paths.SHIPPED) if not p.is_web]
        self.assertTrue(local)
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            for p in local:
                got = c.post("/render", json=dict(body(coach=p.slug), slow=personas.slow(p)), headers=auth())
                self.assertEqual(got.status_code, 200, p.slug)

    def test_batch_limits_are_enforced(self):
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            many = [{"text": f"Line {n}, and go.", "seed": 42} for n in range(voiceclient.BATCH + 1)]
            self.assertEqual(c.post("/render", json=body(many), headers=auth()).status_code, 413)
            long = [{"text": "a" * (voiceclient.MAX_CHARS + 1), "seed": 42}]
            self.assertEqual(c.post("/render", json=body(long), headers=auth()).status_code, 413)
            self.assertEqual(fakes.loads, 0)
            at_limit = [{"text": ("Go now. " * 80)[:voiceclient.MAX_CHARS], "seed": 42}]
            self.assertEqual(c.post("/render", json=body(at_limit, check=False), headers=auth()).status_code, 200)
            for bad in ([], [{"text": "", "seed": 1}], [{"text": "Go.", "seed": True}], [{"text": "Go."}], "x"):
                got = c.post("/render", json=dict(body(), clips=bad), headers=auth())
                self.assertTrue(400 <= got.status_code < 500 and got.status_code != 401, (bad, got.status_code))

    def check_matches_local(self, mishear):
        """The client's cache after the service checked LINE, and the local take check's after it did."""
        remote, local = self.coach(remote=True), self.coach(remote=False)
        fakes = Fakes(mishear)
        remote_cache, local_cache = self.cache("remote", remote), self.cache("local", local)
        with fakes.on(), TestClient(app()) as c, \
                mock.patch.object(paths, "VOICE_URL", URL), mock.patch.dict(os.environ, {voiceclient.TOKEN_VAR: TOKEN}), \
                mock.patch.object(voiceclient.net, "opener", lambda *a, **k: Through(c)), \
                contextlib.redirect_stdout(io.StringIO()):
            got = voiceclient.render(remote, [(LINE, 42)], remote_cache)
            say = engines.speaker(local)
            clipcache.render_clip(say, LINE, 42, local_cache)
            try:   # a line whose every take drops its cue stops a local build, its verdict cached first
                render.check_takes(local, [LINE], 42, local_cache, say=say)
            except service.errors.RenderStopped:
                self.assertTrue(mishear >= {42 + n for n in range(render.CHECK_TAKES)})
        for name in (remote_cache(LINE), local_cache(LINE)):
            self.assertTrue(os.path.exists(name))
        with open(remote_cache(LINE), "rb") as a, open(local_cache(LINE), "rb") as b:
            self.assertEqual(a.read(), b.read())   # the same take kept
        with open(clipcache.check_path(remote_cache, LINE), encoding="utf-8") as a, \
                open(clipcache.check_path(local_cache, LINE), encoding="utf-8") as b:
            there, here = json.load(a), json.load(b)
        self.assertEqual(there, here)
        return got, there

    def test_remote_take_check_matches_local(self):
        got, v = self.check_matches_local(mishear={42})          # the first take drops "left"; the second has it
        self.assertTrue(v["ok"])
        self.assertEqual((v["takes"], v["seed"], got["retakes"]), (2, 43, 1))
        self.assertGreaterEqual(got["busy_s"], 0)
        _, v = self.check_matches_local(mishear={42, 43, 44, 45})   # every take drops it: the best one stands
        self.assertFalse(v["ok"])
        self.assertIn("left", v["missed_cues"])
        self.assertEqual(v["takes"], render.CHECK_TAKES)

    def test_a_story_s_words_are_heard_for_clarity_never_as_cues(self):
        cues = "Turn to the right."
        line = (f"{cues} She left the stadium at noon that Sunday, waved once to the crowd in the stands, and never came "
                "back to that ground again.")   # long enough that one dropped word is still clear
        every = {42 + n for n in range(render.CHECK_TAKES)}   # every take drops "left"
        with Fakes(every).on(), TestClient(app()) as c:
            story = c.post("/render", json=body([{"text": line, "seed": 42, "cues": cues}]), headers=auth())
            plain = c.post("/render", json=body([{"text": line, "seed": 42}]), headers=auth())
            for bad in (7, line + " And more."):   # cues that aren't text, or more than the line
                got = c.post("/render", json=body([{"text": line, "seed": 42, "cues": bad}]), headers=auth())
                self.assertEqual(got.status_code, 400, bad)
        v = story.json()["clips"][0]["verdict"]
        self.assertEqual((v["missed_cues"], v["takes"]), ([], 1))   # the story's "left" forced no retake
        v = plain.json()["clips"][0]["verdict"]
        self.assertEqual((v["missed_cues"], v["takes"]), (["left"], render.CHECK_TAKES))   # without cues, as before

    def test_a_batch_spoken_at_once_answers_each_line_with_its_own_take_in_order(self):
        lines = ["Step to the left, and go." + " Steady now." * n for n in range(9)]   # each its own length, so its own take
        fakes = Fakes(mishear={42})   # every first take drops "left": each line is spoken again, out of step

        def jittery(voice, trimmed=True, loaded=None):
            plain = Fakes.speaker(fakes, voice, trimmed, loaded)

            def say(text, seed):
                time.sleep(0.001 * (hash(text) % 7))   # streams finish in another order than they started
                return plain(text, seed)
            return say
        with fakes.on(), mock.patch.object(engines, "speaker", jittery), TestClient(app()) as c:
            got = c.post("/render", json=body([{"text": t, "seed": 42} for t in lines]), headers=auth())
        self.assertEqual(got.status_code, 200)
        clips = got.json()["clips"]
        self.assertEqual([c["text"] for c in clips], lines)
        for clip in clips:
            pcm = service.base64.b64decode(clip["pcm_b64"])
            self.assertEqual(fakes.takes[pcm], (clip["text"], clip["seed"]))   # the take spoken for this line
            self.assertEqual((clip["verdict"]["ok"], clip["verdict"]["takes"], clip["seed"]), (True, 2, 43))

    def test_a_batch_without_the_check_hears_nothing(self):
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            got = c.post("/render", json=body(check=False), headers=auth())
            self.assertEqual(got.status_code, 200)
            self.assertIsNone(got.json()["clips"][0]["verdict"])
        self.assertEqual(fakes.hears, 0)

    def test_the_model_loads_once_and_stays(self):
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            self.assertEqual(fakes.loads, 0)   # nothing loads before the first request
            for _ in range(3):
                self.assertEqual(c.post("/render", json=body(), headers=auth()).status_code, 200)
        self.assertEqual((fakes.loads, fakes.hears), (service.SPEAKERS, service.HEARERS))   # one per stream

    def test_warm_needs_the_token_and_loads_what_the_first_batch_uses(self):
        fakes = Fakes()
        warm = {"coach": SLUG, "slow": voices.SLOW}
        with fakes.on(), TestClient(app()) as c:
            for headers in ({}, auth("wrong")):
                self.assertEqual(c.post("/warm", json=warm, headers=headers).status_code, 401)
            self.assertEqual(c.post("/warm", json=dict(warm, coach="../x"), headers=auth()).status_code, 404)
            self.assertEqual((fakes.loads, fakes.hears), (0, 0))
            self.assertEqual(c.post("/warm", json=warm, headers=auth()).status_code, 202)
            for _ in range(100):   # it loads in the background
                if fakes.hears:
                    break
                time.sleep(0.02)
            self.assertEqual(c.post("/render", json=body(), headers=auth()).status_code, 200)
        self.assertEqual((fakes.loads, fakes.hears), (service.SPEAKERS, service.HEARERS))   # what the warm loaded

    def test_a_voice_key_that_isnt_the_services_is_refused_and_none_is_spoken_as_before(self):
        fakes = Fakes()
        voice = self.coach(remote=True)
        with fakes.on(), TestClient(app()) as c:
            got = c.post("/render", json=dict(body(), key="0123456789ab"), headers=auth())
            self.assertEqual(got.status_code, 409)
            self.assertEqual(fakes.loads, 0)   # nothing spoken in a voice the client would cache wrongly
            self.assertEqual(c.post("/render", json=dict(body(), key=7), headers=auth()).status_code, 400)
            self.assertEqual(c.post("/render", json=dict(body(), key=voice["key"]), headers=auth()).status_code, 200)
            self.assertEqual(c.post("/render", json=body(), headers=auth()).status_code, 200)   # an older client

    def test_a_batch_whose_client_left_is_skipped_or_stopped(self):
        from starlette.requests import Request
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            with mock.patch.object(Request, "is_disconnected", mock.AsyncMock(return_value=True)):
                got = c.post("/render", json=body(), headers=auth())
            self.assertEqual(got.status_code, service.GONE)
            self.assertEqual((fakes.loads, fakes.takes), (0, {}))   # skipped before anything was spoken
        # through /render: the watcher sees the client go while the batch runs, and the rest isn't spoken
        looks, spoken = [], []

        async def leaves(self):
            looks.append(1)
            return len(looks) > 1   # there at the start, gone at the watcher's next look

        def slow_speaker(voice, trimmed=True, loaded=None):
            def say(text, seed):
                spoken.append(text)
                time.sleep(0.1)
                return tone(1.0, seed)
            return say
        many = [{"text": f"Line {n}, and go.", "seed": 42} for n in range(5)]
        with mock.patch.object(engines, "speaker", slow_speaker), mock.patch.object(service, "GONE_POLL", 0.01), \
                mock.patch.object(Request, "is_disconnected", leaves), TestClient(app()) as c:
            got = c.post("/render", json=body(many, check=False), headers=auth())
        self.assertEqual(got.status_code, service.GONE)
        self.assertLess(len(spoken), len(many))
        # mid-batch, on the Voices itself: the clips after the client left aren't spoken
        state = service.Voices(service._local_coaches())
        gone = service.threading.Event()
        spoken = []

        def speaker(voice, trimmed=True, loaded=None):
            def say(text, seed):
                spoken.append(text)
                gone.set()   # the client leaves while the first clip is spoken
                return tone(1.0, seed)
            return say
        lines = [(f"Line {n}, and go.", 42, None) for n in range(service.SPEAKERS + 3)]
        with mock.patch.object(engines, "speaker", speaker):
            with self.assertRaises(service.Refused) as e:
                state.render(SLUG, voices.SLOW, False, lines, gone)
        self.assertEqual(e.exception.status, service.GONE)
        # only the clips already being spoken when it left: one a stream at most
        self.assertLessEqual(len(spoken), service.SPEAKERS)
        self.assertNotIn(lines[-1][0], spoken)

    def test_one_voice_per_coach_and_a_warm_only_when_it_would_load_something(self):
        fakes = Fakes()
        warm = {"coach": SLUG, "slow": voices.SLOW}
        with fakes.on(), TestClient(app()) as c:
            self.assertEqual(c.post("/render", json=body(), headers=auth()).status_code, 200)
            with mock.patch.object(service.threading, "Thread") as thread:   # loaded already: no thread started
                self.assertEqual(c.post("/warm", json=warm, headers=auth()).status_code, 202)
                self.assertEqual(c.post("/warm", json=dict(warm, slow=voices.SLOW + 1e-9), headers=auth())
                                 .status_code, 202)
                thread.assert_not_called()
                other = dict(warm, slow=voices.SLOW + 0.1)
                for _ in range(3):   # a warm pending for the coach: only the first starts one
                    self.assertEqual(c.post("/warm", json=other, headers=auth()).status_code, 202)
                self.assertEqual(thread.call_count, 1)
            state = service.Voices(service._local_coaches())
            for slow in (0.4, 0.5, 0.4000000001, 0.6):
                state._say(SLUG, slow)
            self.assertEqual(len(state.says), 1)   # each pace replaced the last: one voice per coach
            self.assertEqual(state.says[SLUG][0], 0.6)

    def test_a_request_too_long_or_too_deep_is_refused_before_it_is_read_whole(self):
        fakes = Fakes()
        with fakes.on(), TestClient(app()) as c:
            big = b"x" * (service.MAX_BODY + 1)
            self.assertEqual(c.post("/render", content=big, headers=auth()).status_code, 413)   # Content-Length

            def chunks():   # no Content-Length: counted as it comes
                for _ in range(service.MAX_BODY // 4096 + 2):
                    yield b"x" * 4096
            self.assertEqual(c.post("/render", content=chunks(), headers=auth()).status_code, 413)
            deep = (b"[" * 50000) + (b"]" * 50000)   # well under MAX_BODY, too deep to parse: a 400, never a 500
            for path in ("/render", "/warm"):
                self.assertEqual(c.post(path, content=deep, headers=auth()).status_code, 400, path)
        self.assertEqual(fakes.loads, 0)

    def test_healthz_reports_a_pin_mismatch(self):
        folder = os.path.join(self.tmp, "phonon")
        checker = os.path.join(self.tmp, "checker")
        os.makedirs(folder)
        os.makedirs(checker)
        pins = {}
        for name in voices.PHONON_FILES:
            with open(os.path.join(folder, name), "wb") as f:
                f.write(name.encode())
            pins[name] = hashlib.sha256(name.encode()).hexdigest()
        checks = {}
        for name in voices.CHECK_FILES:
            with open(os.path.join(checker, name), "wb") as f:
                f.write(b"x")
            checks[name] = hashlib.sha256(b"x").hexdigest()
        installed = {"ptts": voices.PHONON_VERSION, "onnx-asr": "1"}

        def health():
            with mock.patch.object(engines, "_version", installed.get):
                got = TestClient(service.create_app(service.Settings(token=TOKEN))).get("/healthz")
                self.assertEqual(got.status_code, 200 if got.json()["ok"] else 503)
                return got.json()

        with mock.patch.object(voices, "PHONON_DIR", folder), mock.patch.object(voices, "CHECK_DIR", checker), \
                mock.patch.object(voices, "PHONON_FILES", pins), mock.patch.object(voices, "CHECK_FILES", checks):
            fine = health()
            self.assertIs(fine["ok"], True)
            self.assertIsInstance(fine["runtime"], str)
            installed["ptts"] = "0.0.1"
            self.assertIs(health()["ok"], False)
            installed["ptts"] = voices.PHONON_VERSION
            with open(os.path.join(folder, next(iter(pins))), "ab") as f:
                f.write(b"damaged")
            self.assertIs(health()["ok"], False)
            with mock.patch.object(engines, "speaker", Fakes().speaker), \
                    mock.patch.object(engines, "_version", installed.get):
                c = TestClient(service.create_app(service.Settings(token=TOKEN)))
                self.assertEqual(c.post("/render", json=body(), headers=auth()).status_code, 503)


if __name__ == "__main__":
    unittest.main()
