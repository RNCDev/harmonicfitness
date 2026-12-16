"""The lean harness against the site's, run by run: `.venv/bin/python web/bench/lean.py <run-dir>... [--json]`.

For each run (run_one.py's folder) it prints the requests (the agent's and each writer's), the tokens in and out,
what they would cost at the model's API rates with no cache (tokens.py), the CLI's own figure where the run went
through it (claude_cli.py, its cache included), and the error correction: plans or skeletons refused, the room's
checks that failed, the host's top-ups, the review's rounds and the agent's fixes after the room. Then the seconds
to the price, the length the final check predicts against the plan, and the characters of history a Record turn
would carry. Through the CLI a call with a schema (a writer's) is several API requests, each sending it all again,
so the cost at API rates counts each call's first request alone (claude_cli's `first_input`), as one request to the
site's provider would send it; the CLI's own total is the `in` column.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tokens  # noqa: E402

PREDICTED = re.compile(r"Predicted length ([\d.]+) min, ([+-][\d.]+)% of plan")


def _jsonl(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except OSError:
        return []


def row(run):
    with open(os.path.join(run, "result.json"), encoding="utf-8") as f:
        result = json.load(f)
    reqs = _jsonl(os.path.join(run, "requests.jsonl"))
    cmds = _jsonl(os.path.join(run, "commands.jsonl"))
    lean = any(s.startswith("LEAN=1") for s in result.get("set") or [])
    who = {}
    for r in reqs:
        who[r["who"]] = who.get(r["who"], 0) + 1
    tin = sum((r.get("usage") or {}).get("input_tokens") or 0 for r in reqs)
    one = [dict(r, usage=dict(r.get("usage") or {}, input_tokens=(r.get("provider_details") or {}).get(
        "first_input", (r.get("usage") or {}).get("input_tokens") or 0), cache_read_tokens=0, cache_write_tokens=0))
        for r in reqs]
    tout = sum((r.get("usage") or {}).get("output_tokens") or 0 for r in reqs)
    cli = [(r.get("provider_details") or {}).get("cli_cost") for r in reqs]
    lints = [c for c in cmds if c["argv"][:1] == ["build"] and "--lint-only" in c["argv"]]
    # a skeleton's lint (its budgets: "words still to write"; the log keeps only a report's end), and the room's
    # starts: a skeleton linted and not handed to the writers was refused (its issues, or the balance hold)
    skeleton_lints = [c for c in lints if "still to write" in c["output"]]
    starts = sum(1 for x in result.get("room") or [] if "straight to the writers" in x["line"])
    refused = sum(1 for c in cmds if c["argv"][:1] == ["skeleton"] and c["code"] != 0) \
        + max(len(skeleton_lints) - starts, 0)
    room_checks = [c for c in lints if c not in skeleton_lints and c.get("seconds") is not None]
    failed = sum(1 for c in room_checks if c["code"] != 0)
    fixes = sum(1 for e in result.get("events") or [] if e.get("tool") in ("edit_segments", "write_file")
                and e.get("code") is not None and e.get("step") is not None) - 1   # the skeleton's own write
    fixes = max(fixes, 0) if not lean else sum(1 for e in result.get("events") or []
                                                if e.get("tool") == "edit_segments" and e.get("code") is not None
                                                and e.get("step") is not None)
    m = PREDICTED.search(result.get("final_lint") or "")
    turns = result.get("turns") or []
    end = turns[-1]["start"] + turns[-1]["seconds"] if turns else None
    return {
        "run": run, "arm": "lean" if lean else "site", "priced": bool(result.get("offer")),
        "final_clean": result.get("final_lint_code") == 0,
        "requests": len(reqs), "agent": who.get("agent", 0),
        "writers": {k: v for k, v in sorted(who.items()) if k != "agent"},
        "tokens_in": tin, "tokens_in_one": sum(r["usage"]["input_tokens"] for r in one), "tokens_out": tout,
        "chars_sent": sum(r.get("chars_sent") or 0 for r in reqs),
        "usd_no_cache": round(sum(tokens.cost(r) for r in one), 4),
        "usd_cli": round(sum(c for c in cli if c), 4) if any(cli) else None,
        "plans_refused": refused, "checks_failed": failed, "top_ups": max(who.get("host", 0) - 1, 0),
        "review_rounds": who.get("review", 0), "agent_fixes": fixes,
        "seconds": round(end, 1) if end is not None else None,
        "predicted_min": float(m.group(1)) if m else None, "off_plan_pct": float(m.group(2)) if m else None,
        "planned_min": result.get("minutes"),
        "history_chars": len(result.get("history") or ""),
    }


COLUMNS = (("arm", "arm"), ("priced", "priced"), ("final_clean", "clean"), ("requests", "reqs"), ("agent", "agent"),
           ("tokens_in", "in"), ("tokens_in_one", "in-1"), ("chars_sent", "chars"), ("tokens_out", "out"), ("usd_no_cache", "$api"),
           ("usd_cli", "$cli"), ("plans_refused", "refused"), ("checks_failed", "fails"), ("top_ups", "topup"),
           ("review_rounds", "review"), ("agent_fixes", "fixes"), ("seconds", "secs"), ("off_plan_pct", "off%"),
           ("history_chars", "history"))


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    rows = [row(r) for r in args if os.path.exists(os.path.join(r, "result.json"))]
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1))
        return
    print("  ".join(f"{h:>8}" for _, h in COLUMNS) + "  run")
    for r in rows:
        print("  ".join(f"{str(r[k]) if r[k] is not None else '-':>8}" for k, _ in COLUMNS) + "  " + r["run"])
    for arm in ("site", "lean"):
        mine = [r for r in rows if r["arm"] == arm]
        if not mine:
            continue
        mean = {k: round(sum(r[k] or 0 for r in mine) / len(mine), 4) for k, _ in COLUMNS
                if isinstance(mine[0][k], (int, float)) and not isinstance(mine[0][k], bool)}
        print(f"{arm} mean of {len(mine)}: " + ", ".join(f"{k} {v}" for k, v in mean.items()))
        print(f"{arm} writers: " + "; ".join(json.dumps(r["writers"]) for r in mine))


if __name__ == "__main__":
    main()
