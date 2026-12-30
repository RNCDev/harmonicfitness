"""The decision model (agent/judge.py): what it's sent goes only to a host that keeps nothing, its charge is counted, and
no answer leaves the writers as they were."""
import asyncio
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import httpx
from webapp import costs, hosted
from webapp.agent import judge, writers

PAIRS = [("told", "new"), ("told", "other")]


def deps(key="sk-test"):
    return SimpleNamespace(keys={hosted.KEY_VAR: key} if key else {}, log=None)


class Judge(unittest.TestCase):
    def run_with(self, answer, d=None, pairs=PAIRS):
        """(what retold finds, the bodies sent, the meter), OpenRouter answering `answer(body)`."""
        import json
        sent, meter, client = [], costs.Metered("test"), httpx.AsyncClient

        def handle(request):
            sent.append(json.loads(request.content))
            return answer(sent[-1])
        with mock.patch.object(judge, "ON", True), mock.patch.object(
                httpx, "AsyncClient", lambda **k: client(transport=httpx.MockTransport(handle), **k)):
            return asyncio.run(judge.retold(d or deps(), meter, pairs)), sent, meter

    @staticmethod
    def says(p):
        return lambda body: httpx.Response(200, json={"answers": {"same": {"noul": p}}, "usage": {"cost": 0.00001}})

    def test_sent_only_where_nothing_is_kept_and_its_charge_counted(self):
        got, sent, meter = self.run_with(self.says(0.95))
        self.assertEqual(got, [True, True])
        for body in sent:
            self.assertEqual((body["provider"]["data_collection"], body["provider"]["zdr"]), ("deny", True))
        self.assertEqual(meter.usd, Decimal("0.00002"))
        self.assertEqual(len(meter.items), 2)

    def test_no_whole_answer_is_no_answer(self):
        for answer in (lambda b: httpx.Response(500), lambda b: httpx.Response(200, text="?"),
                       lambda b: httpx.Response(200, json={"answers": {}}),
                       lambda b: self.says(0.95)(b) if b["state"]["new"] == "new" else httpx.Response(429)):
            self.assertIsNone(self.run_with(answer)[0])

    def test_without_a_key_nothing_is_sent(self):
        got, sent, _ = self.run_with(self.says(0.95), deps(key=None))
        self.assertIsNone(got)
        self.assertEqual(sent, [])

    def test_stories_stand_in_the_old_order_without_answers(self):
        tales = [SimpleNamespace(title=t, kind="story", material="", ending="", surprise="") for t in ("flat", "good")]
        with mock.patch.object(judge, "ask", mock.AsyncMock(return_value={})):
            got = asyncio.run(judge.best(deps(), None, tales, "", {"flat"}))
        self.assertEqual([t.title for t in got], ["good", "flat"])

    def test_what_they_say_of_their_health_stays_here(self):
        """The first screen's request names an injury, and a small model read "the left knee stays light" as something to hear."""
        got = judge.subjects(["To hear something about Pompeii.", "Be told the left knee stays light, with no jumping.",
                              "Be told working the hips helps a sore knee.", "Go easy on my lower back"])
        self.assertEqual(got, "To hear something about Pompeii.")

    def test_a_set_among_the_stories_is_never_scored(self):
        """Scored as no loss to the story, "Bent-over row, set two of three, sixteen kilograms" was the first thing cut."""
        said = {16: [("story", "Bent-over row, set two of three, sixteen kilogram kettlebell."), ("story", "Hungary arrived unbeaten.")]}
        self.assertEqual(judge.stories_said(said), [["Hungary arrived unbeaten."]])


if __name__ == "__main__":
    unittest.main()
