"""A block draft's plan made in code (webapp/agent/planner.py): what it may never let through, and what it falls back to."""
import asyncio
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from webapp.agent import planner, tools, writers  # noqa: E402

BRIEF = ("# Today's brief: strength, 30 minutes\n\n## The listener\n- Level: experienced, in their words.\n\n"
         "## Safe menu\n### squat\n"
         "- **goblet squat** (`goblet-squat`): standing; dumbbells; experienced; quads, glutes.\n"
         "- **knee circles** (`knee-circles`, unused): mobility, standing; bodyweight; novice; quads.\n"
         "- **a line nobody can sort** (`odd-one`)\n"
         "LIGHT ONLY today marks a movement that loads a limited area.\n\n### Healthy side only\nOnly the named side works.\n"
         "- **step-up** (`step-up`): standing, right side only; chair; novice; quads, glutes.\n"
         "- Loads on hand: dumbbells 20, 35, 70 lb (heaviest 70).\n\n## Programming guide\n- strength: Sets.\n")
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
                mock.patch.object(tools, "plan_skeleton", lambda *a: tools.ToolResult(code=0, output=SKELETON)):
            return asyncio.run(planner.plan(deps, None, None, "me/x.draft.txt", [])), prompts

    def test_a_weight_they_dont_own_is_never_planned(self):
        heavy, light = (planner.Plan(thinking="", format="strength", parts=[part(x)]) for x in ("75 lb", "70 lb"))
        (skeleton, made), prompts = self.plan([heavy, light, planner.Misses(misses=[])])
        self.assertIs(made, light)
        self.assertIn("don't own a 75", prompts[1][1])

    def test_with_no_plan_the_agent_plans(self):
        got, _ = self.plan([planner.UnexpectedModelBehavior("no answer")])
        self.assertIsNone(got)

    def test_sorting_the_menu_loses_no_movement_side_or_rule(self):
        page = planner.sorted_menu(BRIEF)
        for once in ("`goblet-squat`", "`knee-circles`", "`odd-one`", "`step-up`", "right side only", "LIGHT ONLY today",
                     "Only the named side works", "Loads on hand: dumbbells 20, 35, 70 lb"):
            self.assertEqual(page.count(once), 1, once)


class BlockModels(unittest.TestCase):
    def test_a_model_that_isnt_openrouters_stays_the_turns_own(self):
        """A test's or the bench's own model never starts paid requests to another."""
        deps = type("D", (), {"model_for": staticmethod(lambda x: self.fail("another model was made"))})()
        for who in writers.BLOCK_MODELS:
            self.assertEqual(writers.block_model(deps, who, "mine"), "mine")


if __name__ == "__main__":
    unittest.main()
