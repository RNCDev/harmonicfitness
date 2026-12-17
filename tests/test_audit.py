"""What a workout made on this computer took (`./harmonicfitness audit`): read from the assistant's own session log,
a request counted once however many lines it took, a subagent's under its own name, only the session that made the
workout (one that just looked at it isn't), only its share of the session, and never a word of the listener's in
what it prints."""
import json
import os
import tempfile
import unittest

import helpers  # noqa: F401 - puts tools/ on the path
import audit
import errors
import records

PRIVATE = "PRIVATEWORD"
CLAUDE_STEM = "2026-12-01-strength-30"
CODEX_STEM = "2026-12-02-cardio-20"


def _t(minute, second=0):
    return f"2026-12-01T10:{minute:02d}:{second:02d}Z"


def _write(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write((row if isinstance(row, str) else json.dumps(row)) + "\n")


def _prompt(t, text):
    return {"type": "user", "timestamp": t, "message": {"role": "user", "content": text}}


def _asst(t, req, parts=(), out=10, model="claude-sonnet-5-5"):
    return {"type": "assistant", "timestamp": t, "requestId": req,
            "message": {"id": "m" + req, "model": model, "role": "assistant", "content": list(parts),
                        "usage": {"input_tokens": 5, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 20,
                                  "output_tokens": out, "output_tokens_details": {"thinking_tokens": 3},
                                  "server_tool_use": {"web_search_requests": 0, "web_fetch_requests": 0}}}}


def _bash(tid, command):
    return {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": command}}


def _result(t, tid):
    return {"type": "user", "timestamp": t, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": PRIVATE}]}}


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.root = os.path.join(tmp, "checkout")
        os.makedirs(self.root)
        self.env = {"CLAUDE_CONFIG_DIR": os.path.join(tmp, "claude"), "CODEX_HOME": os.path.join(tmp, "codex")}
        self.log = os.path.join(tmp, "builds.jsonl")
        draft = f"me/workouts/{CLAUDE_STEM}/{CLAUDE_STEM}.draft.txt"
        project = os.path.join(self.env["CLAUDE_CONFIG_DIR"], "projects", audit._project_folder(self.root))
        _write(os.path.join(project, "s1.jsonl"), [
            _prompt(_t(0), f"a workout please, my {PRIVATE} knee"),
            _asst(_t(1), "r1", [_bash("tu1", f"./harmonicfitness brief --save {draft}")], out=4),
            _asst(_t(1, 5), "r1", [], out=12),   # the same request's next line: its usage so far
            _result(_t(2), "tu1"),
            _asst(_t(3), "r2", [{"type": "tool_use", "id": "tu2", "name": "Write",
                                 "input": {"file_path": f"/x/{draft}", "content": PRIVATE}}]),
            _result(_t(4), "tu2"),
            {"type": "user", "timestamp": _t(4, 30), "origin": {"kind": "task-notification"},
             "message": {"role": "user", "content": PRIVATE}},   # not a turn the listener typed
            _asst(_t(5), "r3", [_bash("tu3", f'./harmonicfitness check && ./harmonicfitness build {draft} "{PRIVATE}" '
                                            f'--lint-only; git commit -m "harmonicfitness {PRIVATE.lower()} fixed"')]),
            _result(_t(6), "tu3"),
            _asst(_t(7), "r4", [_bash("tu4", f'./harmonicfitness build {draft} "{PRIVATE}"')]),
            _result(_t(9), "tu4"),
            _asst(_t(10), "r5", [{"type": "text", "text": PRIVATE}]),
            _prompt(_t(20), f"something else entirely, {PRIVATE}"),
            _asst(_t(21), "r6"),
            {"type": "cost-state", "totalCostUSD": 1.23, "modelUsage": {"claude-sonnet-5-5": {
                "inputTokens": 50, "cacheReadInputTokens": 1000, "cacheCreationInputTokens": 200, "outputTokens": 90,
                "thinkingTokens": 30, "webSearchRequests": 0, "costUSD": 1.23}}},
            "not json",
        ])
        _write(os.path.join(project, "s1", "subagents", "agent-a.jsonl"),
               [_asst(_t(3, 30), "sub1", model="claude-haiku-5-5")])
        _write(os.path.join(project, "s1", "subagents", "agent-a.meta.json"), [{"agentType": "web-fetch"}])
        # a session that only looked at the workout afterwards
        _write(os.path.join(project, "s2.jsonl"), [
            _prompt(_t(30), "how did that go"),
            _asst(_t(31), "q1", [_bash("tq1", f"./harmonicfitness audit workout {CLAUDE_STEM}")]),
        ])
        cdraft = f"me/workouts/{CODEX_STEM}/{CODEX_STEM}.draft.txt"
        usage = lambda n: {"input_tokens": 1000 * n, "cached_input_tokens": 800 * n, "output_tokens": 50 * n,  # noqa: E731
                           "reasoning_output_tokens": 20 * n, "total_tokens": 1050 * n}
        tc = lambda t, n, total: {"timestamp": t, "type": "event_msg", "payload": {  # noqa: E731
            "type": "token_count", "info": {"last_token_usage": usage(n), "total_token_usage": usage(total)}}}
        _write(os.path.join(self.env["CODEX_HOME"], "sessions", "2026", "12", "02", "rollout-a.jsonl"), [
            {"timestamp": _t(0), "type": "session_meta", "payload": {"id": "cx1", "cwd": self.root}},
            {"timestamp": _t(0), "type": "turn_context", "payload": {"model": "gpt-test"}},
            {"timestamp": _t(0), "type": "event_msg", "payload": {"type": "user_message", "message": PRIVATE}},
            tc(_t(1), 1, 1),
            {"timestamp": _t(1), "type": "response_item", "payload": {
                "type": "function_call", "name": "shell", "call_id": "c1",
                "arguments": json.dumps({"command": ["bash", "-lc", f"./harmonicfitness brief --save {cdraft}"]})}},
            {"timestamp": _t(2), "type": "response_item", "payload": {"type": "function_call_output", "call_id": "c1"}},
            tc(_t(2), 1, 1),   # a repeat with a rate-limit update: no new request
            tc(_t(3), 1, 2),
            {"timestamp": _t(3), "type": "response_item", "payload": {
                "type": "custom_tool_call", "name": "apply_patch", "call_id": "c2",
                "input": f"*** Begin Patch\n*** Add File: {cdraft}\n+{PRIVATE}\n*** End Patch"}},
            tc(_t(4), 2, 4),
            {"timestamp": _t(4), "type": "response_item", "payload": {
                "type": "function_call", "name": "shell", "call_id": "c3",
                "arguments": json.dumps({"command": ["bash", "-lc", f'./harmonicfitness build {cdraft} "x"']})}},
            {"timestamp": _t(6), "type": "response_item", "payload": {"type": "function_call_output", "call_id": "c3"}},
        ])
        _write(os.path.join(self.env["CODEX_HOME"], "sessions", "2026", "12", "02", "rollout-other.jsonl"), [
            {"timestamp": _t(0), "type": "session_meta", "payload": {"id": "cx2", "cwd": "/elsewhere"}},
            {"timestamp": _t(1), "type": "response_item", "payload": {
                "type": "function_call", "name": "shell", "call_id": "c1",
                "arguments": json.dumps({"command": f"./harmonicfitness build {cdraft}"})}},
        ])

        def build(stem, bid, started, route="local", kind="mp3"):
            rec = {"kind": kind, "draft": f"me/workouts/{stem}/{stem}.draft.txt", "draft_sha256": bid,
                   "build_id": bid, "started_at": started, "render_s": 60.0, "voice": "Coach Test", "route": route}
            return dict(rec, failed=True) if kind == "failed" else rec
        _write(self.log, [
            build(CLAUDE_STEM, "b1", "2026-12-01T10:08:00+00:00"),
            {"kind": "outcome", "event": "delivered", "build_id": "b1"},
            build(CODEX_STEM, "b2", "2026-12-02T10:05:00+00:00"),
            build("2026-12-03-mobility-15", "b3", "2026-12-03T10:00:00+00:00", route=records.REMOTE_ROUTE),
            dict(build("2026-11-20-strength-30", "b5", "2026-11-20T10:00:00+00:00", route="openrouter"),
                 draft="/tmp/wt-job-abc123/workouts/2026-11-20-strength-30/2026-11-20-strength-30.draft.txt"),
            {"kind": "mp3", "draft": "knowledge/smoke-test.draft.txt", "draft_sha256": "s", "build_id": "b4",
             "started_at": "2026-12-04T00:00:00+00:00"},
        ])

    def sessions(self):
        return audit.Sessions(self.root, self.env)

    def test_a_claude_code_workout_counts_its_share_once_with_its_subagent(self):
        w = audit.workout(CLAUDE_STEM, self.sessions(), self.log)
        self.assertEqual([s["session"] for s in w["sessions"]], ["s1"])   # never the session that only looked
        self.assertEqual(w["requests"], 6)   # r1 to r5 and the subagent's; not r6, after the next message
        self.assertEqual(w["tokens_out"], 12 + 10 * 4 + 10)   # r1 at its last line's count, never added twice
        self.assertEqual(w["tokens_in"], 6 * 125)
        self.assertEqual(w["rounds"], {"prompts": 1, "drafts": 1, "lints": 1, "builds": 1})
        self.assertEqual({(g["who"], g["phase"]) for g in w["groups"]},
                         {("session", "check-in"), ("session", "brief"), ("subagent: web-fetch", "brief"),
                          ("session", "lint"), ("session", "build")})
        self.assertEqual(w["wall_s"], 600.0)
        self.assertEqual(w["made_on"], "here")
        s = w["sessions"][0]
        self.assertEqual((s["whole"], s["own_count"]["usd"], s["own_count"]["tokens_in"]), (False, 1.23, 1250))
        self.assertIsNone(s["background"])   # the session was more than this workout: no share of it is known

    def test_a_chained_shell_line_is_each_of_its_commands_and_a_stray_word_is_never_a_phase(self):
        w = audit.workout(CLAUDE_STEM, self.sessions(), self.log)
        phases = {g["phase"] for g in w["groups"]}
        self.assertIn("lint", phases)   # the build after `check &&`, not only the first command
        self.assertNotIn(PRIVATE.lower(), phases)
        self.assertLessEqual(phases, audit._commands() | {"check-in", "other"})

    def test_a_whole_session_shows_what_its_log_doesnt_itemize(self):
        project = os.path.join(self.env["CLAUDE_CONFIG_DIR"], "projects", audit._project_folder(self.root))
        draft = f"me/workouts/{CLAUDE_STEM}/{CLAUDE_STEM}.draft.txt"
        os.remove(os.path.join(project, "s1.jsonl"))
        _write(os.path.join(project, "s3.jsonl"), [
            _prompt(_t(0), "go"),
            _asst(_t(1), "r1", [_bash("tu1", f'./harmonicfitness build {draft} "x"')]),
            _result(_t(2), "tu1"),
            {"type": "cost-state", "totalCostUSD": 0.5, "modelUsage": {"claude-haiku-5-5": {
                "inputTokens": 1000, "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0, "outputTokens": 40}}},
        ])
        s = audit.workout(CLAUDE_STEM, self.sessions(), self.log)["sessions"][0]
        self.assertTrue(s["whole"])
        self.assertEqual((s["background"]["tokens_in"], s["background"]["tokens_out"]), (1000 - 125, 40 - 10))

    def test_a_codex_workout_counts_each_request_once(self):
        w = audit.workout(CODEX_STEM, self.sessions(), self.log)
        self.assertEqual([(s["harness"], s["session"]) for s in w["sessions"]], [("Codex", "rollout-a")])
        self.assertEqual(w["requests"], 3)
        self.assertEqual((w["tokens_in"], w["tokens_cached"], w["tokens_thinking"]), (4000, 3200, 80))
        self.assertEqual(w["rounds"], {"prompts": 1, "drafts": 1, "lints": 0, "builds": 1})
        self.assertEqual(w["groups"][0]["models"], ["gpt-test"])
        self.assertEqual(w["tool_s"], 180.0)

    def test_nothing_the_listener_wrote_is_printed(self):
        sessions = self.sessions()
        for stem in (CLAUDE_STEM, CODEX_STEM):
            w = audit.workout(stem, sessions, self.log)
            self.assertNotIn(PRIVATE, audit._json(w))
            self.assertNotIn(PRIVATE, audit.show_workout(w))
        rows = audit.recent(10, sessions, self.log)
        self.assertNotIn(PRIVATE, audit._json(rows) + audit.show_recent(rows))

    def test_recent_lists_the_workouts_that_made_an_mp3_and_says_where(self):
        rows = audit.recent(10, self.sessions(), self.log)
        self.assertEqual([(r["workout"], r["made_on"]) for r in rows],
                         [("2026-12-03-mobility-15", "web app"), (CODEX_STEM, "here"), (CLAUDE_STEM, "here"),
                          ("2026-11-20-strength-30", "web app")])   # the site's worker folder, before its own voice
        self.assertEqual(len(audit.recent(1, self.sessions(), self.log)), 1)

    def test_a_workout_is_found_by_build_id_and_an_unknown_one_is_refused(self):
        self.assertEqual(audit.workout("b2", self.sessions(), self.log)["workout"], CODEX_STEM)
        self.assertEqual(audit.workout(None, self.sessions(), self.log)["workout"], "2026-12-03-mobility-15")
        with self.assertRaises(errors.UsageError):
            audit.workout("2099-01-01-none-10", self.sessions(), self.log)

    def test_with_no_session_log_it_says_so(self):
        sessions = audit.Sessions(self.root, {"CLAUDE_CONFIG_DIR": "/nowhere", "CODEX_HOME": "/nowhere"})
        w = audit.workout(CLAUDE_STEM, sessions, self.log)
        self.assertEqual((w["made_on"], w["requests"], w["sessions"]), ("unknown", 0, []))
        self.assertTrue(w["not_tracked"][0].startswith("no session log"))
        audit.show_workout(w)


if __name__ == "__main__":
    unittest.main()
