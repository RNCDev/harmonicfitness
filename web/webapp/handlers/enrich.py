"""The enrich job: what a listener's feedback on a workout says they like, read by a model and kept in
research/interests.jsonl."""
import datetime
import json
import os
import re
import shutil

from .. import engine, folder, hosted, log, store
from ..jobctx import Ctx, JobFailed, NEVER_WRITE_BACK, _Stop, _model, _record_costs


ENRICH_TIMEOUT = 120   # seconds for one enrichment's engine command or model call
ENRICH_REF = re.compile(r"[A-Za-z0-9-]{1,40}")
INTERESTS_FILE = "workouts/research/interests.jsonl"


def enrich(ctx: Ctx) -> dict:
    """What a listener's feedback on one workout teaches (agent.enrich), recorded through `interests add` and
    saved at once, in enrichment's own lane. A write that conflicts with a turn saving the same moment is
    applied again on the files as they now stand (the same signals, no second model call), so no evidence is
    lost. {"summary": what was noted, "signals": how many}."""
    from .. import agent
    from ..agent import enrich as enricher
    args = ctx.args if isinstance(ctx.args, dict) else {}
    ref, text, today = args.get("ref"), args.get("text"), args.get("today")
    if not (isinstance(ref, str) and ENRICH_REF.fullmatch(ref) and isinstance(text, str) and text.strip()
            and isinstance(today, str) and _date_ok(today)):
        raise JobFailed("invalid request: needs ref, text and today")
    files, base, written = _materialize(ctx)
    r = engine.run(ctx.settings.engine_root, ctx.home, ["workouts", "context", ref], extra_env=ctx.keys,
                   timeout=ENRICH_TIMEOUT, cancel=ctx.cancel)
    if r.code != 0:
        raise JobFailed(f"the engine stopped (exit {r.code})")
    try:
        facts = json.loads(r.stdout)
    except ValueError:
        raise JobFailed("the engine's answer couldn't be read") from None
    ctx.build_id = (facts.get("workout") or {}).get("build_id") if isinstance(facts, dict) else None
    if not isinstance(ctx.build_id, str):
        ctx.build_id = None
    try:
        model = _model(ctx, who="enrich")
        found = enricher.enrich(model, facts, text.strip()[:1000], agent.native_tools(model))
    except _Stop as e:
        raise JobFailed(e.message) from None
    except Exception as e:  # noqa: BLE001 - the site's own account failed; the listener is told only that it's down
        log.failure(f"job {ctx.job_id} enrich stopped", e)
        raise JobFailed(hosted.DOWN) from None
    finally:
        _record_costs(ctx)
    argv = enricher.signal_args(found.signals)
    if not argv:
        return {"summary": found.summary if found.signals else "", "signals": 0}
    build = (facts.get("workout") or {}).get("build_id")
    add = ["interests", "add", "--source", "feedback", "--date", today, *(["--build", build] if build else []), *argv]
    for attempt in range(2):
        r = engine.run(ctx.settings.engine_root, ctx.home, add, extra_env=ctx.keys, timeout=ENRICH_TIMEOUT,
                       cancel=ctx.cancel)
        if r.code != 0:
            raise JobFailed(f"the engine stopped (exit {r.code})")
        changes = folder.harvest(ctx.home, written, never=NEVER_WRITE_BACK)
        try:
            conflicts = store.write_back(ctx.conn, ctx.uk, changes, base)
            ctx.conn.commit()
        except Exception:
            ctx.conn.rollback()
            raise
        if INTERESTS_FILE not in conflicts:
            break
        if attempt == 0:   # a turn saved the evidence at the same moment: again, on the files as they now stand
            shutil.rmtree(ctx.home, ignore_errors=True)
            os.makedirs(ctx.home, exist_ok=True)
            files, base, written = _materialize(ctx)
        else:
            raise JobFailed("your files were changing too fast; try the feedback again")
    return {"summary": found.summary, "signals": len(argv) // 2}


def _materialize(ctx: Ctx) -> tuple:
    """The user's files in ctx.home: (files, base versions, written digests)."""
    files = store.read_all(ctx.conn, ctx.uk)
    ctx.conn.commit()
    base = {path: version for path, (version, _) in files.items()}
    written = folder.materialize(hosted.engine_files({path: body for path, (_, body) in files.items()}), ctx.home)
    return files, base, written


def _date_ok(day: str) -> bool:
    try:
        datetime.date.fromisoformat(day)
        return True
    except ValueError:
        return False
