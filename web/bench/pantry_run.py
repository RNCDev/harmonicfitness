"""Restock a listener's pantry, off any session (bench only, 2026-12-17: design B).

  .venv/bin/python web/bench/pantry_run.py <out-dir> <home> <count>

Copies <home> to <out-dir>/home (never writing the listener's own folder), asks the researcher once for <count>
cards for the coming sessions (pantry.restock, through OpenRouter as the site's room does), and writes them into the
copy's stock, research/reserve/. <out-dir>/stock/ keeps the sheets, for room.py --stock; requests.jsonl, as
room.py writes it, prices the restock (tokens.py).
"""
import argparse
import asyncio
import datetime
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("home")
    p.add_argument("count", type=int)
    a = p.parse_args()
    os.environ.setdefault("HARMONICFITNESS_PYTHON", os.path.join(REPO, ".venv", "bin", "python"))
    sys.path[:0] = [os.path.join(REPO, "web"), os.path.join(REPO, "tools"), HERE]
    from pydantic_ai.capabilities import NativeTool  # noqa: PLC0415
    from pydantic_ai.usage import RunUsage  # noqa: PLC0415
    from webapp import agent  # noqa: PLC0415
    from webapp.agent import pantry  # noqa: PLC0415

    import claude_cli  # noqa: PLC0415
    import room  # noqa: PLC0415
    import run_one  # noqa: PLC0415

    shutil.rmtree(a.out, ignore_errors=True)
    home = os.path.join(a.out, "home")
    shutil.copytree(a.home, home, symlinks=True, ignore=shutil.ignore_patterns(".env", ".audio-cache", "coaches"))
    requests, t0 = [], time.monotonic()

    def record(row: dict) -> None:
        requests.append({"n": len(requests) + 1, "t": round(time.monotonic() - t0, 2), "who": "research", **row})
    opts = argparse.Namespace(model=None, no_cache=True, cache=os.path.join(REPO, ".bench", "x"), fresh="", salt="")
    model, _ = room.openrouter(opts, record, claude_cli.flatten)
    today = datetime.date.today().isoformat()
    deps = agent.Deps(engine_root=REPO, home=home, keys=dict(run_one.VOICE), today=today,
                      now=datetime.date.today().strftime("%Y-%m-%d %A") + " 12:00", log=print, writers="three")
    written = asyncio.run(pantry.restock(deps, model, RunUsage(), a.count, [NativeTool(agent.SEARCH)]))
    stock = os.path.join(a.out, "stock")
    os.makedirs(stock, exist_ok=True)
    for name in written:
        shutil.copy(os.path.join(home, pantry.STOCK_DIR, name), stock)
    with open(os.path.join(a.out, "requests.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, default=str) + "\n" for r in requests)
    print(json.dumps({"out": a.out, "cards": len(written), "seconds": round(time.monotonic() - t0, 1)}))


if __name__ == "__main__":
    main()
