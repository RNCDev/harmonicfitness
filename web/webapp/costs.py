"""What the site's work costs, for the admin screen's books (0.87.0) and the cost audit (0.105.0,
docs/cost-design.md).

The writing: every model reply carries OpenRouter's own charge (usage.cost, which pydantic-ai keeps in the reply's
provider_details["cost"]); a job's model is wrapped once (`Metered`), so the conversation, the writers' room and the
enricher are all counted, and the job writes the total as it ends, however it ends. Beside the total, the meter keeps
a line item for every request (`Metered.items`): who asked (the agent or a writer, `WHO`), in which phase, the model,
its tokens, its searches, its seconds, what OpenRouter charged and whether it said; a request that raised is an item
too, with its error and no charge (it may have been billed: OpenRouter's own daily count, `read_spend`, shows that
as spend no job claimed).

The voice: since 0.96.0 the site's coaches speak on its own voice service, a Fly machine. The engine writes each
recording's estimate (the machine's busy seconds at its list price) to builds.jsonl, failed renders too; a job adds
the lines it made, as estimated, and each is a voice item with its build.

Nothing here commits: the worker, which owns its jobs' transactions, does."""
import contextvars
import datetime
import json
import os
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from decimal import Decimal

from pydantic_ai.models.wrapper import WrapperModel

BUILDS = os.path.join("workouts", ".logs", "builds.jsonl")   # under the job's home, as the engine writes it
KEY_URL = "https://openrouter.ai/api/v1/key"
RENDERS = ("mp3", "failed")   # the builds.jsonl lines that each stand for one render's characters (tools/records.py)
WHO: contextvars.ContextVar[str | None] = contextvars.ContextVar("costs_who", default=None)   # a writer, while it asks


@contextmanager
def asking(who: str):
    """The requests made inside are itemized as `who`'s (a writer's), not the agent's."""
    token = WHO.set(who)
    try:
        yield
    finally:
        WHO.reset(token)


def _cost(response) -> Decimal:
    details = getattr(response, "provider_details", None) or {}
    try:
        return max(Decimal(0), Decimal(str(details.get("cost") or 0)))
    except ArithmeticError:
        return Decimal(0)


def _int(x) -> int:
    return int(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 else 0


def searches(response) -> int:
    """The web searches a reply made: OpenRouter counts them beside the reply, Gemini returns them as calls."""
    details = getattr(response, "provider_details", None) or {}
    counted = _int(((details.get("server_tool_use") or {}) if isinstance(details, dict) else {}).get(
        "web_search_requests"))
    return counted or sum(type(p).__name__ == "NativeToolCallPart" for p in getattr(response, "parts", ()) or ())


def item(response, *, who: str, phase: str | None, model: str | None, seconds: float,
         error: BaseException | None = None) -> dict:
    """One request's line: numbers, the model's name and ids only. `response` is None for a request that raised."""
    row = {"kind": "write", "who": who, "phase": phase or None, "model": model, "seconds": round(seconds, 2),
           "tokens_in": 0, "tokens_cached": 0, "tokens_cache_write": 0, "tokens_out": 0, "tokens_thinking": 0,
           "searches": 0, "usd": Decimal(0), "reported": False, "error": None}
    if error is not None:   # its kind and HTTP status only: a provider's words may echo the prompt, or a key
        status = getattr(error, "status_code", None)
        row["error"] = type(error).__name__ + (f" {status}" if isinstance(status, int) else "")
        return row
    u = getattr(response, "usage", None)
    details = (getattr(u, "details", None) or {}) if u is not None else {}
    provider = getattr(response, "provider_details", None) or {}
    row.update(model=getattr(response, "model_name", None) or model,
               tokens_in=_int(getattr(u, "input_tokens", 0)), tokens_cached=_int(getattr(u, "cache_read_tokens", 0)),
               tokens_cache_write=_int(getattr(u, "cache_write_tokens", 0)),
               tokens_out=_int(getattr(u, "output_tokens", 0)),
               tokens_thinking=_int(details.get("reasoning_tokens") or details.get("thoughts_tokens")),
               searches=searches(response), usd=_cost(response),
               reported=isinstance(provider, dict) and "cost" in provider)
    return row


class Metered(WrapperModel):
    """A model that adds up what OpenRouter charged for each of its replies, and keeps a line item for each request.
    A job has one total: a second model it writes with (a writer's own, writers.MODELS) is metered `beside` the
    first, into the same sum and the same items, so a cost never goes missing from the books because another model
    answered. `who` names the job's own asker (the agent, or the enricher); `phase`, when set, says the agent's phase
    as each request is made."""

    def __init__(self, wrapped, total: "Metered | None" = None, who: str = "agent"):
        super().__init__(wrapped)
        self._lock = threading.Lock()
        self._usd = Decimal(0)
        self.replies = 0
        self.items: list[dict] = []
        self.who = who
        self.phase = None   # a callable giving the agent's phase, set once the turn's state exists
        self._total = total   # the job's meter, when this one counts beside it: its own sum then stays at zero

    def beside(self, model) -> "Metered":
        """`model` metered into this total: what it's charged shows in this meter's `usd`, `replies` and `items`."""
        return Metered(model, total=self if self._total is None else self._total)

    @property
    def usd(self) -> Decimal:
        with self._lock:
            return self._usd

    def snapshot(self) -> tuple[Decimal, list[dict]]:
        """The job's total and its items, read together: a reply landing between two reads can't split them."""
        root = self._root()
        with root._lock:
            return root._usd, list(root.items)

    def supported_native_tools(self):
        """The wrapped model's (its web search): a wrapper that hid them would quietly take the research away."""
        return self.wrapped.supported_native_tools()

    def _root(self) -> "Metered":
        return self if self._total is None else self._total

    def _label(self) -> tuple[str, str | None]:
        root = self._root()
        try:
            phase = root.phase() if callable(root.phase) else None
        except Exception:  # noqa: BLE001 - a label never stops a request
            phase = None
        return WHO.get() or root.who, (str(phase)[:40] if phase else None)

    def _add(self, response, began: float, error: BaseException | None = None) -> None:
        who, phase = self._label()
        try:
            line = item(response, who=who, phase=phase, model=str(getattr(self, "model_name", "") or "") or None,
                        seconds=time.monotonic() - began, error=error)
        except Exception:  # noqa: BLE001 - an item that can't be read still counts the charge
            line = None
        root = self._root()
        with root._lock:
            if error is None:
                root._usd += _cost(response)
                root.replies += 1
            if line is not None:
                root.items.append(line)

    def decided(self, who: str, model: str, seconds: float, usage: dict, error: str | None = None) -> None:
        """A decision model's request (agent/judge.py), which no pydantic-ai model makes, in the same sum and items."""
        try:
            usd = max(Decimal(0), Decimal(str(usage.get("cost") or 0)))
        except ArithmeticError:
            usd = Decimal(0)
        line = {"kind": "write", "who": who, "phase": self._label()[1], "model": model, "seconds": round(seconds, 2),
                "tokens_in": _int(usage.get("input_tokens")), "tokens_cached": 0, "tokens_cache_write": 0,
                "tokens_out": _int(usage.get("output_tokens")), "tokens_thinking": 0, "searches": 0, "usd": usd,
                "reported": "cost" in usage, "error": error}
        root = self._root()
        with root._lock:
            root._usd += usd
            root.items.append(line)

    async def request(self, messages, model_settings, model_request_parameters):
        began = time.monotonic()
        try:
            response = await super().request(messages, model_settings, model_request_parameters)
        except BaseException as e:   # sent, and maybe billed: an item with its error and no charge
            self._add(None, began, e)
            raise
        self._add(response, began)
        return response

    @asynccontextmanager
    async def request_stream(self, messages, model_settings, model_request_parameters, run_context=None):
        began = time.monotonic()
        async with super().request_stream(messages, model_settings, model_request_parameters, run_context) as stream:
            try:
                yield stream
            finally:
                self._add(stream.get(), began)


def builds_lines(home: str) -> int:
    """How many lines builds.jsonl holds now: a job counts the ones it adds from here."""
    try:
        with open(os.path.join(home, BUILDS), encoding="utf-8") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def voice_items(home: str, before: int) -> list[dict]:
    """A voice item for each render line builds.jsonl gained since it held `before` (an MP3, or a render that
    stopped partway): its build, the voice machine's seconds and the estimate. An outcome line repeats no render."""
    out = []
    try:
        with open(os.path.join(home, BUILDS), encoding="utf-8") as f:
            for i, line in enumerate(f):
                if i < before:
                    continue
                try:
                    rec = json.loads(line)
                    usd = rec.get("usd_estimate")
                except (ValueError, AttributeError):
                    continue
                if rec.get("kind", "mp3") not in RENDERS:
                    continue
                busy = rec.get("busy_s")
                out.append({"kind": "voice", "who": "render" if rec.get("kind", "mp3") == "mp3" else "failed render",
                            "model": str(rec.get("voice") or "")[:60] or None,
                            "build_id": str(rec["build_id"])[:64] if isinstance(rec.get("build_id"), str) else None,
                            "busy_s": busy if isinstance(busy, (int, float)) and not isinstance(busy, bool) else None,
                            "usd": Decimal(str(usd)) if isinstance(usd, (int, float)) and not isinstance(usd, bool)
                            and usd > 0 else Decimal(0),
                            "reported": False, "estimated": True})
    except OSError:
        pass
    return out


def voice_usd(home: str, before: int) -> Decimal:
    """The estimates on the lines builds.jsonl gained since it held `before`: what this job's renders cost."""
    return sum((v["usd"] for v in voice_items(home, before)), Decimal(0))


def record(conn, user_id, job_id, kind: str, usd: Decimal, estimated: bool = False,
           conversation_id: int | None = None, build_id: str | None = None) -> None:
    """A cost row, when there's anything to record."""
    if usd <= 0:
        return
    conn.execute("insert into costs (user_id, job_id, kind, usd, estimated, conversation_id, build_id) "
                 "values (%s, %s, %s, %s, %s, %s, %s)",
                 (user_id, job_id, kind, usd, estimated, conversation_id, build_id))


ITEM_COLUMNS = ("kind", "who", "phase", "model", "tokens_in", "tokens_cached", "tokens_cache_write", "tokens_out",
                "tokens_thinking", "searches", "seconds", "busy_s", "usd", "reported", "estimated", "error", "build_id")


def record_items(conn, user_id, job_id, items: list[dict], conversation_id: int | None = None,
                 build_id: str | None = None) -> None:
    """A job's line items, each stamped with its job and workout (an item's own build wins over the job's)."""
    if not items:
        return
    cols = ("user_id", "job_id", "conversation_id") + ITEM_COLUMNS
    defaults = {"phase": None, "model": None, "tokens_in": 0, "tokens_cached": 0, "tokens_cache_write": 0,
                "tokens_out": 0, "tokens_thinking": 0, "searches": 0, "seconds": None, "busy_s": None,
                "usd": Decimal(0), "reported": False, "estimated": False, "error": None, "build_id": None}
    rows = []
    for it in items:
        row = {**defaults, **it}
        row["build_id"] = row["build_id"] or build_id
        rows.append((user_id, job_id, conversation_id) + tuple(row[c] for c in ITEM_COLUMNS))
    with conn.cursor() as cur:
        cur.executemany(f"insert into cost_items ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))})", rows)


def read_spend(conn, key: str, get=None) -> float | None:
    """OpenRouter's own count of what the site's key spent today (UTC), kept as today's provider_spend (each read
    replaces the last, so the day ends at its final reading). The dollars, or None when it couldn't be read."""
    if not key:
        return None
    try:
        data = (get or _get)(key)
        usd = float(data["data"]["usage_daily"])
    except Exception:  # noqa: BLE001 - a failed read leaves the day as it was, never as nothing spent
        return None
    if usd < 0:
        return None
    day = datetime.datetime.now(datetime.timezone.utc).date()
    conn.execute("insert into provider_spend (day, usd) values (%s, %s) on conflict (day) do update "
                 "set usd = greatest(provider_spend.usd, excluded.usd), read_at = now()", (day, usd))
    return usd


def _get(key: str) -> dict:
    import httpx
    r = httpx.get(KEY_URL, headers={"Authorization": f"Bearer {key}"}, timeout=10, follow_redirects=False)
    r.raise_for_status()
    return r.json()
