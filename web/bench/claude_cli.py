"""A Claude model reached through the Claude Code CLI (`claude -p`), for the bench only: the writers' room's own code
runs against it with no key and no provider bill, so a change to the room's structure can be tried many times before
a paid run confirms it on the site's model. Never the site's writer.

Each request is one headless CLI call: the writer's instructions as the system prompt, the conversation flattened
to one prompt, the writer's output type as the CLI's JSON schema, and the CLI's own web search where the room
offers search. An answer is kept by what was asked (model, instructions, prompt, schema, search, salt), so an arm of
a comparison that asks a writer the same thing gets the same answer back, and two arms differ only in the step under
test. A different `salt` asks afresh.
"""
import asyncio
import hashlib
import json
import os
import tempfile
import time

from pydantic_ai.messages import (ModelRequest, ModelResponse, NativeToolCallPart, RetryPromptPart, TextPart,
                                  ToolCallPart, ToolReturnPart, UserPromptPart)
from pydantic_ai.models import Model
from pydantic_ai.usage import RequestUsage

AT_ONCE = 4          # CLI calls running at once in this process
SECONDS = 900        # the longest one call is waited for
TRIES = 2            # a call that fails or returns no structured answer is asked once more


def flatten(messages) -> str:
    """The conversation as one prompt: a single request as it stands, a longer one as a labelled transcript."""
    turns = []
    for m in messages:
        if isinstance(m, ModelRequest):
            for p in m.parts:
                if isinstance(p, UserPromptPart):
                    text = p.content if isinstance(p.content, str) else " ".join(c for c in p.content if isinstance(c, str))
                    turns.append(("request", text))
                elif isinstance(p, RetryPromptPart):
                    turns.append(("request", "Your last answer was refused: " + p.model_response()))
                elif isinstance(p, ToolReturnPart):
                    if p.content == "Final result processed.":   # the output tool's own: nothing to read
                        continue
                    content = p.content
                    if hasattr(content, "model_dump"):
                        content = content.model_dump()
                    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, default=str)
                    turns.append(("result", f"What {p.tool_name} returned:\n\n{text}"))
        else:
            for p in m.parts:
                if isinstance(p, ToolCallPart):
                    args = p.args if isinstance(p.args, str) else json.dumps(p.args, ensure_ascii=False)
                    turns.append(("answer", args if p.tool_name == "final_result" else f"(you called {p.tool_name}) {args}"))
                elif isinstance(p, TextPart):
                    turns.append(("answer", p.content))
    if len(turns) == 1:
        return turns[0][1]
    out = []
    for i, (kind, text) in enumerate(turns):
        last = i == len(turns) - 1
        head = "# Now" if last else {"request": "# An earlier request", "answer": "# Your answer to it",
                                     "result": "# What your tool call returned"}[kind]
        out.append(f"{head}\n\n{text}")
    return "\n\n".join(out)


def tools_prompt(functions) -> str:
    """An agent's tools as its instructions name them, each with its description and JSON schema, and how to answer."""
    out = ["\n\n## Your tools, and how to answer\n\nYou have no tools to call directly. Answer with one JSON object "
           "and nothing else: {\"calls\": [{\"tool\": \"<name>\", \"args\": {...}}]} to have the site run tools "
           "now (usually one call; each tool's arguments match its schema below), after which you see what each "
           "returned; or {\"say\": \"<your reply to the listener>\"}, which ends your turn and runs nothing. Saying you "
           "will run something runs nothing: put it in `calls`."]
    for f in functions:
        out.append(f"\n### {f.name}\n\n{(f.description or '').strip()}\n\nArguments (JSON schema): "
                   + json.dumps(f.parameters_json_schema, ensure_ascii=False))
    return "\n".join(out)


def json_object(text: str) -> dict | None:
    """The one JSON object in a reply (a code fence around it allowed), or None."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        got = json.loads(text[start:end + 1])
    except ValueError:
        return None
    return got if isinstance(got, dict) and ("calls" in got or "say" in got) else None


class ClaudeCLI(Model):
    """`claude -p` as a pydantic-ai model: structured output only, with web search when the request offers it."""

    def __init__(self, name: str = "claude-sonnet-5-5", cache: str | None = None, salt: str = "", effort=None,
                 record=None):
        """`effort` is the CLI's effort level, or a function that gives it for the call about to be made."""
        super().__init__()
        self._name, self.cache, self.salt, self.effort, self.record = name, cache, salt, effort, record
        self._gate = None

    @property
    def model_name(self) -> str:
        return self._name

    @property
    def system(self) -> str:
        return "anthropic"

    @classmethod
    def supported_native_tools(cls):
        from pydantic_ai import WebSearchTool  # noqa: PLC0415
        return frozenset({WebSearchTool})

    async def request(self, messages, model_settings, model_request_parameters) -> ModelResponse:
        params = model_request_parameters
        last = next((m for m in reversed(messages) if isinstance(m, ModelRequest)), None)
        instructions = (last.instructions if last is not None else None) or ""
        prompt = flatten(messages)
        tool = params.output_tools[0] if params and params.output_tools else None
        schema = tool.parameters_json_schema if tool is not None else None
        search = bool(params and params.native_tools)
        functions = list(params.function_tools or []) if params else []
        if functions and tool is None:   # an agent with tools: its answer is its tool calls, or its reply, as JSON
            instructions += tools_prompt(functions)   # in plain text: no schema, so one API request a call
            search = False   # the site's agent searches nothing itself with three writers: the researcher does
        effort = self.effort() if callable(self.effort) else self.effort
        key = hashlib.sha256(json.dumps([self._name, effort, instructions, prompt, schema, search, self.salt],
                                        sort_keys=True).encode()).hexdigest()
        began = time.monotonic()
        got, cached = self._cached(key), True
        if got is None:
            cached = False
            if self._gate is None:
                self._gate = asyncio.Semaphore(AT_ONCE)
            async with self._gate:
                got = await self._call(instructions, prompt, schema, search, effort,
                                       expect_json=bool(functions and tool is None))
            self._keep(key, got)
        usage = got.get("usage") or {}
        # the CLI's search runs on a small model of its own, counted under that model's usage
        searches = int((usage.get("server_tool_use") or {}).get("web_search_requests") or 0) + sum(
            int(m.get("webSearchRequests") or 0) for m in (got.get("modelUsage") or {}).values())
        answer = got.get("structured_output")
        parts: list = [NativeToolCallPart("web_search", {}) for _ in range(searches)]
        if functions and tool is None:
            answer = got.get("reply") or {}
            calls = [c for c in (answer or {}).get("calls") or [] if isinstance(c, dict) and c.get("tool")]
            parts += [ToolCallPart(c["tool"], c.get("args") or {}) for c in calls]
            if not calls:
                parts.append(TextPart((answer or {}).get("say") or got.get("result") or ""))
        else:
            parts.append(ToolCallPart(tool.tool_name if hasattr(tool, "tool_name") else tool.name, answer)
                         if tool is not None else TextPart(got.get("result") or ""))
        sent = (usage.get("input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0) \
            + (usage.get("cache_read_input_tokens") or 0)
        # what one API request would have sent: the CLI's first iteration (a schema adds a second, which sends it
        # all again to hand back the structured answer; a search adds more); every iteration's output counts
        steps = usage.get("iterations") or []
        first = (sum((steps[0].get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                      "cache_read_input_tokens")) if steps else sent)
        if self.record is not None:
            self.record({"model": self._name, "cached": cached, "seconds": round(time.monotonic() - began, 2),
                         "asked_seconds": round((got.get("duration_ms") or 0) / 1000, 1),
                         "instructions_chars": len(instructions), "prompt_chars": len(prompt),
                         "input_tokens": sent, "output_tokens": usage.get("output_tokens") or 0,
                         "searches": searches, "turns": got.get("num_turns"), "key": key[:12]})
        return ModelResponse(parts=parts, model_name=self._name,
                             usage=RequestUsage(input_tokens=sent, output_tokens=usage.get("output_tokens") or 0),
                             provider_details={"cli_cost": got.get("total_cost_usd"), "cached_answer": cached,
                                               "first_input": first, "iterations": len(steps),
                                               "turns": got.get("num_turns"),
                                               "cache_read": usage.get("cache_read_input_tokens") or 0,
                                               "cache_write": usage.get("cache_creation_input_tokens") or 0,
                                               "server_tool_use": {"web_search_requests": searches}})

    def _cached(self, key: str) -> dict | None:
        if not self.cache:
            return None
        try:
            with open(os.path.join(self.cache, key + ".json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _keep(self, key: str, got: dict) -> None:
        if not self.cache:
            return
        os.makedirs(self.cache, exist_ok=True)
        tmp = os.path.join(self.cache, f".{key}.{os.getpid()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(got, f)
        os.replace(tmp, os.path.join(self.cache, key + ".json"))

    async def _call(self, instructions: str, prompt: str, schema: dict | None, search: bool,
                    effort: str | None = None, expect_json: bool = False) -> dict:
        why = ""
        for _ in range(TRIES):
            with tempfile.TemporaryDirectory() as tmp:   # an empty folder: the CLI reads no project's files
                system = os.path.join(tmp, "system.txt")
                with open(system, "w", encoding="utf-8") as f:
                    f.write(instructions or "Answer the request.")
                argv = ["claude", "-p", "--model", self._name, "--system-prompt-file", system,
                        "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
                        "--no-session-persistence", "--output-format", "json"]
                argv += ["--tools", "WebSearch", "--allowedTools", "WebSearch"] if search else ["--tools", ""]
                if effort:
                    argv += ["--effort", effort]
                if schema is not None:
                    argv += ["--json-schema", json.dumps(schema)]
                proc = await asyncio.create_subprocess_exec(
                    *argv, cwd=tmp, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE)
                try:
                    out, err = await asyncio.wait_for(proc.communicate(prompt.encode()), SECONDS)
                except asyncio.TimeoutError:
                    proc.kill()
                    why = "timed out"
                    continue
            try:
                got = json.loads(out.decode())
            except ValueError:
                why = (err.decode() or out.decode())[:300]
                continue
            if got.get("is_error") or (schema is not None and not isinstance(got.get("structured_output"), dict)):
                why = str(got.get("result"))[:300]
                continue
            if expect_json:   # an agent's answer: one JSON object in the text, or asked once more
                reply = json_object(got.get("result") or "")
                if reply is None:
                    why = "no JSON object: " + str(got.get("result"))[:200]
                    prompt += ("\n\n(Your last answer wasn't one JSON object. Answer with only the JSON object: "
                               "{\"calls\": [...]} or {\"say\": \"...\"}.)")
                    continue
                got["reply"] = reply
            return got
        raise RuntimeError(f"claude -p gave no answer: {why}")
