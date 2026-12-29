"""A block draft's plan made in code (webapp/agent/planner.py): what it may never let through, and what it falls back to."""
import asyncio
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from pydantic_ai.exceptions import ModelHTTPError  # noqa: E402
from pydantic_ai.messages import ModelRequest, ModelResponse, ToolCallPart, ToolReturnPart  # noqa: E402

from webapp import agent  # noqa: E402
from webapp.agent import blockwriter, planner, tools, writers  # noqa: E402
from webapp.agent.shared import hosting, planning  # noqa: E402,F401

BRIEF = ("# Today's brief: strength, 30 minutes\n\n## The listener\n- Level: experienced, in their words.\n\n"
         "## Safe menu\n### squat\n"
         "- **goblet squat** (`goblet-squat`): standing; dumbbells; experienced; quads, glutes.\n"
         "- **knee circles** (`knee-circles`, unused): mobility, standing; bodyweight; novice; quads.\n"
         "- **a line nobody can sort** (`odd-one`)\n"
         "LIGHT ONLY today marks a movement that loads a limited area.\n\n### Healthy side only\nOnly the named side works.\n"
         "- **step-up** (`step-up`): standing, right side only; chair; novice; quads, glutes.\n"
         "- Loads on hand: dumbbells 20, 35, 70 lb (heaviest 70).\n\n## Programming guide\n- strength: Sets.\n")
MENU = {"request": {"goal": "strength", "level": "experienced"}, "weights": {"unit": "lb", "dumbbells": [20, 35, 70]}, "movements": [
    {"id": "goblet-squat", "level": "experienced", "main": ["strength", "conditioning"], "loaded": True, "easy": False},
    {"id": "knee-circles", "level": "novice", "main": [], "loaded": False, "easy": True},
    {"id": "step-up", "level": "novice", "main": ["strength"], "loaded": False, "easy": False, "side": "right"}]}
SKELETON = "movements: goblet-squat\nclock: blocks\n\n@@ 60 | talk | Welcome\n\n@@ 60 | work goblet-squat 1 | Goblet squat\n"


def part(load: str) -> tools.PlanPart:
    return tools.PlanPart.model_validate({"name": "Main", "rounds": 1, "items": [{"movement": "goblet-squat", "seconds": 60, "load": load}]})


class Planner(unittest.TestCase):
    def plan(self, answers):
        """(planner.plan's answer, the prompts it sent), its requests answered in turn."""
        prompts, answers = [], list(answers)

        async def asked(deps, who, agent, model, prompt, usage, history=None):
            prompts.append((who, prompt))
            out = answers.pop(0)
            if isinstance(out, Exception):
                raise out
            return type("R", (), {"output": out, "all_messages": lambda self: []})()
        deps = tools.Deps(engine_root=".", home=".", keys={}, today="2026-12-27", now="2026-12-27 Sunday 08:00")
        with mock.patch.object(planner, "_asked", asked), mock.patch.object(planner, "_brief", lambda *a: BRIEF), \
                mock.patch.object(planning, "saved_menu", lambda *a: MENU), \
                mock.patch.object(tools, "plan_skeleton", lambda *a: tools.ToolResult(code=0, output=SKELETON)):
            return asyncio.run(planner.plan(deps, None, None, "me/x.draft.txt", [])), prompts

    def test_a_weight_they_dont_own_is_never_planned(self):
        heavy, light = (planner.Plan(thinking="", format="strength", parts=[part(x)]) for x in ("75 lb", "70 lb"))
        (skeleton, made), prompts = self.plan([heavy, light, planner.Misses(misses=[])])
        self.assertIs(made, light)
        self.assertIn("don't own a 75", prompts[1][1])

    def test_a_plan_of_mostly_easy_work_is_sent_back(self):
        small = SKELETON + "\n@@ 400 | work knee-circles 1 | Warm-up: Knee circles\n"
        made = planner.Plan(thinking="", format="strength", parts=[part("70 lb")])
        with mock.patch(f"{__name__}.SKELETON", small), mock.patch(f"{__name__}.BRIEF", BRIEF + "they're moving for 450 to 500 s"):
            got, prompts = self.plan([made, made, made, planner.Misses(misses=[])])
        self.assertIsNotNone(got)
        self.assertEqual([who for who, _ in prompts], ["plan"] * (planner.PUSHES + 1) + ["check-plan"])
        self.assertIn("60 s of it in the main sets", prompts[1][1])

    def test_with_no_plan_the_agent_plans(self):
        got, _ = self.plan([writers.UnexpectedModelBehavior("no answer")])
        self.assertIsNone(got)

    def test_sorting_the_menu_loses_no_movement_side_or_rule(self):
        page = planning.sorted_menu(BRIEF, MENU)
        for once in ("`goblet-squat`", "`knee-circles`", "`odd-one`", "`step-up`", "right side only", "LIGHT ONLY today",
                     "Only the named side works", "Loads on hand: dumbbells 20, 35, 70 lb"):
            self.assertEqual(page.count(once), 1, once)


class Varied(unittest.TestCase):
    """A plan isn't the last few over again, and a full body trains all of it, where the menu allows."""
    def said(self, uses: dict, chosen: list[str], asked="a full body workout", goal="general"):
        patterns = {"goblet-squat": "squat", "front-squat": "squat", "deadlift": "hinge", "floor-press": "horizontal-push",
                    "bent-over-row": "horizontal-pull", "woodchop": "rotation"}
        menu = {"request": {"goal": goal, "level": "novice"}, "movements": [
            {"id": i, "name": i.replace("-", " "), "aliases": [], "level": "novice", "main": ["strength"], "loaded": True, "easy": False,
             "patterns": [p], "used": uses.get(i, 0)} for i, p in patterns.items()]}
        items = [{"movement": i, "seconds": 45} for i in chosen]
        return planning.samey(menu, [tools.PlanPart.model_validate({"name": "Main", "items": items})], asked)

    ALL = ["goblet-squat", "deadlift", "floor-press", "bent-over-row", "woodchop"]

    def test_a_movement_done_again_and_again_rests_where_another_can_stand_in(self):
        said = self.said({"goblet-squat": 2, "deadlift": 4}, self.ALL)
        self.assertEqual(len(said), 1)   # the deadlift has no other hinge here
        self.assertIn("front-squat", said[0])
        self.assertEqual(self.said({"goblet-squat": 1}, self.ALL), [])
        self.assertEqual(self.said({"goblet-squat": 4}, self.ALL, asked="full body, heavy squats"), [])

    def test_a_hand_is_dealt_afresh_and_holds_what_they_asked_for(self):
        menu = {"request": {"goal": "general", "level": "novice"}, "movements": [
            {"id": f"squat-{i}", "name": f"drill number{i}", "level": "novice", "main": ["strength"], "loaded": True, "easy": False,
             "patterns": ["squat"], "used": 0} for i in range(20)]}
        hands = {frozenset(planning.deal("", menu, "a full body with number7")) for _ in range(20)}
        self.assertGreater(len(hands), 5)
        for out in hands:
            self.assertNotIn("squat-7", out)
            self.assertIn(20 - len(out), (planning.HAND, planning.HAND + 1))

    def test_a_plan_from_outside_its_hand_is_sent_back(self):
        menu = {**MENU, "movements": [{**e, "patterns": ["squat"]} for e in MENU["movements"]]}
        prompts, step = [], tools.PlanPart.model_validate({"name": "Main", "items": [{"movement": "step-up", "seconds": 60}]})
        answers = [planner.Plan(thinking="", format="strength", parts=[p]) for p in (part("70 lb"), step)] + [planner.Misses(misses=[])]

        async def asked(deps, who, agent, model, prompt, usage, history=None):
            prompts.append(prompt)
            return type("R", (), {"output": answers.pop(0), "all_messages": lambda self: []})()
        deps = tools.Deps(engine_root=".", home=".", keys={}, today="2026-12-29", now="2026-12-29 Tuesday 08:00")
        with mock.patch.object(planner, "_asked", asked), mock.patch.object(planner, "_brief", lambda *a: BRIEF), \
                mock.patch.object(planning, "saved_menu", lambda *a: menu), mock.patch.object(planning, "deal", lambda *a: {"goblet-squat"}), \
                mock.patch.object(tools, "plan_skeleton", lambda *a: tools.ToolResult(code=0, output=SKELETON)):
            _, made = asyncio.run(planner.plan(deps, None, None, "me/x.draft.txt", []))
        self.assertIs(made.parts[0], step)
        self.assertNotIn("`goblet-squat`", prompts[0])
        self.assertIn("goblet-squat: not on the menu", prompts[1])

    def test_a_full_body_leaves_nothing_out(self):
        self.assertIn("woodchop", self.said({}, self.ALL[:-1])[0])
        self.assertEqual(self.said({}, self.ALL[:-1], goal="strength"), [])


class Asked(unittest.TestCase):
    """What those who plan and write are told the listener asked for."""
    def test_the_request_outlives_the_check_in(self):
        first = "30 min strength, heavy goblet squats"
        self.assertEqual(agent.what_they_asked([first, "a", "b", "c", "no pain today"]), f"{first} / b / c / no pain today")
        self.assertTrue(agent.what_they_asked([first + " x" * 900, "make it shorter"]).endswith("/ make it shorter"))
        self.assertEqual(agent.what_they_asked([None, " "]), "")

    def test_a_change_is_planned_from_the_session_they_have(self):
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, "workouts", "x"))
            with open(os.path.join(home, "workouts", "x", "x.draft.txt"), "w", encoding="utf-8") as f:
                f.write(SKELETON)
            history = [ModelResponse(parts=[ToolCallPart("run", {"args": ["brief", "--save", "me/workouts/x/x.draft.txt"]})])]
            deps = tools.Deps(engine_root=".", home=home, keys={}, today="2026-12-27", now="", earlier=agent.earlier_draft(history))
            self.assertIn("work 60 s | Goblet squat", planner.before(deps))

    def test_the_next_request_sees_the_script_and_not_a_stub(self):
        """The brief's own call plans, writes and prices: a stub in its place would hide the price from the agent."""
        path = "me/workouts/x/x.draft.txt"
        with tempfile.TemporaryDirectory() as home:
            deps = tools.Deps(engine_root=".", home=home, keys={}, today="2026-12-27", now="", lean=True, content_for=path)
            deps.asks_job, deps.loop = mock.Mock(), mock.Mock()
            ctx = mock.Mock(deps=deps)
            made = planner.Plan(thinking="", format="strength", parts=[part("70 lb")])
            ok = tools.ToolResult(code=0, output="priced")
            with mock.patch.object(agent.asyncio, "run_coroutine_threadsafe", lambda job, loop: job.close()), \
                    mock.patch.object(agent, "_wait", lambda *a: (SKELETON, made)), mock.patch.object(agent, "_keep_log", lambda *a: ok), \
                    mock.patch.object(planner, "log_fields", lambda *a: None), mock.patch.object(agent, "_then_build", lambda *a: ok), \
                    mock.patch.object(agent, "_chain", lambda *a: ok), mock.patch.object(writers, "_read", lambda *a: BRIEF):
                got = agent._planned(ctx, ["brief", "--save", path])
        said = [ModelResponse(parts=[ToolCallPart("run", {"args": ["brief", "--save", path]}, tool_call_id="1")]),
                ModelRequest(parts=[ToolReturnPart("run", got, tool_call_id="1")])]
        self.assertIn("priced", agent.stub_brief(ctx, said)[1].parts[0].content.output)

    def test_no_brief_follows_a_recording(self):
        """It would pay for a plan, a researcher and a writer again, for a workout already made."""
        deps = tools.Deps(engine_root=".", home=".", keys={}, today="2026-12-27", now="", recorded="me/workouts/x/x.draft.txt")
        self.assertTrue(tools.run(deps, ["brief", "--save", "me/workouts/y/y.draft.txt"]).refused)


class BlockModels(unittest.TestCase):
    def test_another_model_takes_over_but_never_past_a_refused_key(self):
        def failed(code):
            return ModelHTTPError(status_code=code, model_name="m", body={"message": "quota"})
        for code, theirs in ((404, True), (403, True), (429, True), (401, False), (402, False)):
            with self.subTest(code=code):
                self.assertEqual(writers.stands_in(failed(code), "other", "own"), theirs)
        self.assertFalse(writers.stands_in(failed(404), "own", "own"))

    def test_a_story_left_out_is_not_logged_as_told(self):
        tale = blockwriter.Tale(number=1, topic="-", title="T", source="-", material="When it rained, nobody came. After that, They left "
                                "for Boston with Marlowe.")
        def told(line, used=()):
            return list(hosting.told_in(f"clock: blocks\n@@ 60 | talk | Welcome\n{line}\n", [tale], list(used)))
        self.assertEqual(told("When you wake. After that, They say hello."), [])
        self.assertEqual(told("So Marlowe went to Boston."), [1])
        self.assertEqual(told("Hello.", [1]), [1])

    def test_a_model_that_isnt_openrouters_stays_the_turns_own(self):
        """A test's or the bench's own model never starts paid requests to another."""
        deps = type("D", (), {"model_for": staticmethod(lambda x: self.fail("another model was made"))})()
        for who in writers.BLOCK_MODELS:
            self.assertEqual(writers.block_model(deps, who, "mine"), "mine")


if __name__ == "__main__":
    unittest.main()
