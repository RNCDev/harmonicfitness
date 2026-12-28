"""What a workout cost, from the first message to the MP3, and whether the books hold all of it (0.105.0,
docs/cost-design.md). Reads the database only; never writes.

  python -m webapp.costaudit workout <conversation id | build id> [--json]
  python -m webapp.costaudit recent [--days N] [--limit N] [--json]
  python -m webapp.costaudit check [--days N] [--json]

On the site, from the web folder: `fly ssh console -a harmonicfitness -C "sh -c 'cd /app/web && python -m
webapp.costaudit recent'"`. Anywhere else, from web/ with DATABASE_URL pointing at the database. The admin routes (routes/admin.py) give the same reports as JSON.

`workout` lists the workout's requests by who asked and in which phase, its renders, and the totals: what OpenRouter
said it charged, what's estimated (the voice), and what isn't counted at all. `recent` is a line per workout that
made an MP3. `check` holds the invariants: each job's items add up to its books rows, and every reply that used
tokens said what it cost; it lists the requests that raised, and each day's OpenRouter spend no job claimed. It exits
1 when an invariant fails. Ids and numbers only: no listener's name or words."""
import argparse
import datetime
import json
import os
import sys
from decimal import Decimal

from . import books, db, enginelib

# Seconds the voice service's machine stays up, billed, after its last request before Fly stops it, with the model
# load a cold start or `coaches warm` takes (about 6.5 minutes idle and 38 s loading, measured on Fly 2026-11-29,
# house default): no render's busy seconds hold it, so a workout's report shows it apart, as an upper bound.
VOICE_IDLE_S = 390 + 38
DAYS = 30
LIMIT = 50
EPSILON = Decimal("0.000001")
NOT_TRACKED = (
    "the site's own web and worker machines (the books estimate them by the month)",
    "Stripe's fee (in the books, at its standard rate)",
)


def _voices():
    root = os.environ.get("HARMONICFITNESS_ENGINE_ROOT", "").strip() or os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return enginelib.modules(root, "voices")[0]


def _f(x, places: int = 6) -> float:
    return round(float(x or 0), places)


def _since(days: int) -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)


def find(conn, ref: str) -> tuple[int | None, list[str]]:
    """(the conversation, its builds) for a conversation id or a build id; LookupError when nothing was itemized."""
    ref = ref.strip()
    if ref.isdigit():
        cid = int(ref)
        builds = [r[0] for r in conn.execute(
            "select build_id from cost_items where conversation_id = %s and build_id is not null "
            "group by build_id order by min(at)", (cid,))]
        if builds or conn.execute("select 1 from cost_items where conversation_id = %s limit 1", (cid,)).fetchone():
            return cid, builds
        raise LookupError(f"no itemized costs for conversation {cid}")
    row = conn.execute("select conversation_id from cost_items where build_id = %s and conversation_id is not null "
                       "order by at limit 1", (ref,)).fetchone()
    if row:
        return find(conn, str(row[0]))
    if conn.execute("select 1 from cost_items where build_id = %s limit 1", (ref,)).fetchone():
        return None, [ref]
    raise LookupError("no itemized costs for that build")


GROUP_SQL = """
    select kind, who, phase, count(*), sum(tokens_in), sum(tokens_cached), sum(tokens_out), sum(tokens_thinking),
           sum(searches), sum(seconds), sum(usd),
           count(*) filter (where kind = 'write' and error is null and not reported
                                  and tokens_in + tokens_out > 0),
           count(*) filter (where error is not null), min(at), max(at), array_agg(distinct job_id)
    from cost_items where {where} group by kind, who, phase order by kind = 'voice', min(at)"""


def workout(conn, ref: str) -> dict:
    """Everything spent on one workout, itemized."""
    cid, builds = find(conn, ref)
    if cid is not None:   # the conversation's jobs, and the feedback on its builds (an enrich job has no conversation)
        where = "(conversation_id = %s or (conversation_id is null and build_id = any(%s::text[])))"
        args = (cid, builds)
    else:
        where, args = "build_id = any(%s::text[])", (builds,)
    groups, jobs, first, last = [], set(), None, None
    for (kind, who, phase, n, t_in, t_cached, t_out, t_think, srch, secs, usd, unrep, errs, a, b,
         job_ids) in conn.execute(GROUP_SQL.format(where=where), args):
        groups.append({"kind": kind, "who": who, "phase": phase, "requests": int(n), "tokens_in": int(t_in or 0),
                       "tokens_cached": int(t_cached or 0), "tokens_out": int(t_out or 0),
                       "tokens_thinking": int(t_think or 0), "searches": int(srch or 0), "seconds": _f(secs, 1),
                       "usd": _f(usd), "unreported": int(unrep), "errors": int(errs)})
        jobs.update(j for j in job_ids or () if j is not None)
        first = a if first is None or a < first else first
        last = b if last is None or b > last else last
    renders = [{"build_id": bid, "who": who, "busy_s": _f(busy, 1), "usd": _f(usd)}
               for bid, who, busy, usd in conn.execute(
                   f"select build_id, who, busy_s, usd from cost_items where kind = 'voice' and {where} order by at",
                   args)]
    write = sum(g["usd"] for g in groups if g["kind"] == "write")
    voice = sum(g["usd"] for g in groups if g["kind"] == "voice")
    voices = _voices()
    # only the voice service's machine idles; a render with no machine seconds was spoken through OpenRouter
    idle = round(VOICE_IDLE_S * voices.VOICE_USD_PER_SECOND, 6) if any(r["busy_s"] for r in renders) else None
    return {
        "conversation_id": cid, "builds": builds, "jobs": sorted(jobs),
        "from": first.isoformat() if first else None, "to": last.isoformat() if last else None,
        "groups": groups, "renders": renders,
        "write": _f(write), "voice": _f(voice), "total": _f(write + voice),
        "reported": _f(write), "estimated": _f(voice),
        "requests": sum(g["requests"] for g in groups if g["kind"] == "write"),
        "unreported": sum(g["unreported"] for g in groups), "errors": sum(g["errors"] for g in groups),
        "voice_idle_upper": idle,
        "not_tracked": ([f"the voice machine's idle minutes before it stops, and its model load: up to "
                         f"${idle:.4f} for this workout, less when another recording shared the machine"]
                        if idle is not None else []) + list(NOT_TRACKED),
    }


def recent(conn, days: int = DAYS, limit: int = LIMIT) -> list[dict]:
    """A line per workout (a conversation that made an MP3) in the last `days` days, the newest first."""
    rows = conn.execute("""
        with made as (select conversation_id, max(at) as at from cost_items
                      where kind = 'voice' and who = 'render' and conversation_id is not null and at >= %s
                      group by conversation_id order by max(at) desc limit %s)
        select i.conversation_id, m.at, min(i.at),
               count(distinct i.build_id) filter (where i.kind = 'voice' and i.who = 'render'),
               coalesce(sum(i.usd) filter (where i.kind = 'write'), 0),
               coalesce(sum(i.usd) filter (where i.kind = 'voice'), 0),
               count(*) filter (where i.kind = 'write'),
               count(*) filter (where i.kind = 'write' and i.error is null and not i.reported
                                      and i.tokens_in + i.tokens_out > 0),
               count(*) filter (where i.error is not null),
               coalesce(sum(i.tokens_in) filter (where i.kind = 'write'), 0),
               coalesce(sum(i.tokens_out) filter (where i.kind = 'write'), 0),
               coalesce(sum(i.searches) filter (where i.kind = 'write'), 0),
               (select coalesce(-sum(l.minutes), 0) from minute_ledger l where l.kind = 'record' and l.kept
                and l.ref in (select j.job_id::text from cost_items j
                              where j.conversation_id = i.conversation_id and j.job_id is not null))
        from made m join cost_items i on i.conversation_id = m.conversation_id
        group by i.conversation_id, m.at order by m.at desc""", (_since(days), limit)).fetchall()
    return [{"conversation_id": cid, "recorded": at.isoformat(), "began": began.isoformat(), "mp3s": int(mp3s),
             "write": _f(w), "voice": _f(v), "total": _f(w + v), "requests": int(n), "unreported": int(unrep),
             "errors": int(errs), "tokens_in": int(t_in), "tokens_out": int(t_out), "searches": int(srch),
             "minutes": int(mins)}
            for cid, at, began, mp3s, w, v, n, unrep, errs, t_in, t_out, srch, mins in rows]


def check(conn, days: int = DAYS) -> dict:
    """The invariants, over the last `days` days: `problems` is empty when they hold."""
    since = _since(days)
    began = conn.execute("select min(at) from cost_items").fetchone()[0]
    counted_from = max(since, began) if began else None
    mismatched = []
    if counted_from is not None:   # the books' rows from before items began have none to add up
        # each row is stored rounded to a millionth: the two sides may differ by half of one for every row summed
        for job, kind, booked, items in conn.execute("""
                with b as (select job_id, kind, sum(usd) as usd, count(*) as n from costs where at >= %(s)s
                           and job_id is not null group by job_id, kind),
                     i as (select job_id, kind, sum(usd) as usd, count(*) as n from cost_items where at >= %(s)s
                           and job_id is not null group by job_id, kind)
                select coalesce(b.job_id, i.job_id), coalesce(b.kind, i.kind), coalesce(b.usd, 0), coalesce(i.usd, 0)
                from b full join i on b.job_id = i.job_id and b.kind = i.kind
                where abs(coalesce(b.usd, 0) - coalesce(i.usd, 0)) > %(e)s / 2 * (coalesce(b.n, 0) + coalesce(i.n, 0))
                order by 1""", {"s": counted_from, "e": EPSILON}):
            mismatched.append({"job_id": job, "kind": kind, "books": _f(booked), "items": _f(items)})
    unreported = [{"job_id": j, "who": w, "model": m, "tokens_in": int(ti), "tokens_out": int(to),
                   "at": a.isoformat()}
                  for j, w, m, ti, to, a in conn.execute(
                      "select job_id, who, model, tokens_in, tokens_out, at from cost_items where kind = 'write' "
                      "and at >= %s and error is null and not reported and tokens_in + tokens_out > 0 order by at",
                      (since,))]
    raised = [{"job_id": j, "who": w, "model": m, "error": e, "seconds": _f(s, 1), "at": a.isoformat()}
              for j, w, m, e, s, a in conn.execute(
                  "select job_id, who, model, error, seconds, at from cost_items where error is not null "
                  "and at >= %s order by at", (since,))]
    daily = []
    for day, counted, claimed in conn.execute("""
            select p.day, p.usd, coalesce((select sum(usd) from costs c where (c.kind = 'write'
                                           or (c.kind = 'voice' and p.day < %s))
                                           and (c.at at time zone 'utc')::date = p.day), 0)
                   + case when p.day < %s then 0 else coalesce((select sum(usd) from cost_items i
                                           where i.kind = 'voice' and i.busy_s is null
                                           and (i.at at time zone 'utc')::date = p.day), 0) end
            from provider_spend p where p.day >= %s order by p.day""", (books.VOICE_ON_FLY, books.VOICE_ON_FLY, since.date())):
        daily.append({"day": day.isoformat(), "openrouter": _f(counted), "claimed": _f(claimed),
                      "unclaimed": _f(max(Decimal(0), Decimal(counted) - Decimal(claimed)))})
    problems = [f"job {m['job_id']}: its {m['kind']} items add up to ${m['items']:.6f}, its books row to "
                f"${m['books']:.6f}" for m in mismatched]
    problems += [f"job {u['job_id']}: a {u['who']} reply ({u['model']}) used tokens but OpenRouter said no charge"
                 for u in unreported]
    return {"days": days, "items_since": began.date().isoformat() if began else None, "problems": problems,
            "mismatched": mismatched, "unreported": unreported, "raised": raised, "daily": daily,
            "unclaimed": _f(sum(d["unclaimed"] for d in daily)) if daily else None}


# text forms

def _usd(x) -> str:
    return f"${x:.4f}"


def show_workout(w: dict) -> str:
    head = f"{'':34}{'req':>4}{'in':>10}{'cached':>9}{'out':>8}{'think':>8}{'srch':>5}{'s':>7}{'$':>9}"
    lines = [f"Workout: conversation {w['conversation_id'] if w['conversation_id'] is not None else '(none)'}, "
             f"{len(w['builds'])} build(s), jobs {', '.join(map(str, w['jobs'])) or '(none)'}",
             f"From {w['from']} to {w['to']}", "", head]
    for g in w["groups"]:
        label = f"{g['kind']}: {g['who']}" + (f" ({g['phase']})" if g["phase"] else "")
        flags = (f"  {g['unreported']} unpriced" if g["unreported"] else "") + \
                (f"  {g['errors']} raised" if g["errors"] else "")
        lines.append(f"{label[:33]:34}{g['requests']:>4}{g['tokens_in']:>10,}{g['tokens_cached']:>9,}"
                     f"{g['tokens_out']:>8,}{g['tokens_thinking']:>8,}{g['searches']:>5}{g['seconds']:>7.0f}"
                     f"{g['usd']:>9.4f}{flags}")
    if w["renders"]:
        lines += ["", "Renders:"] + [f"  {r['build_id'] or '(no build id)'}  {r['who']}, "
                                     + (f"{r['busy_s']:.0f} s on the voice machine" if r["busy_s"] else
                                        "through OpenRouter") + f", {_usd(r['usd'])} (estimated)" for r in w["renders"]]
    lines += ["", f"Writing {_usd(w['write'])} (OpenRouter's own figures), voice {_usd(w['voice'])} (estimated): "
                  f"{_usd(w['total'])} in all, {w['requests']} requests."]
    if w["unreported"] or w["errors"]:
        lines.append(f"Missing from the total: {w['unreported']} replies with no charge said, {w['errors']} requests "
                     "that raised (either may have been billed).")
    lines += ["Not counted:"] + [f"  {n}" for n in w["not_tracked"]]
    return "\n".join(lines)


def show_recent(rows: list[dict]) -> str:
    if not rows:
        return "No itemized workouts in that range."
    lines = [f"{'conversation':>12}  {'recorded':16}{'mp3':>4}{'req':>5}{'writing':>10}{'voice':>9}{'total':>9}  gaps"]
    for r in rows:
        gaps = ", ".join(x for x in ((f"{r['unreported']} unpriced" if r["unreported"] else ""),
                                     (f"{r['errors']} raised" if r["errors"] else "")) if x)
        lines.append(f"{r['conversation_id']:>12}  {r['recorded'][:16]:16}{r['mp3s']:>4}{r['requests']:>5}"
                     f"{r['write']:>10.4f}{r['voice']:>9.4f}{r['total']:>9.4f}  {gaps}")
    n = len(rows)
    lines.append(f"Mean of {n}: writing {_usd(sum(r['write'] for r in rows) / n)}, voice "
                 f"{_usd(sum(r['voice'] for r in rows) / n)}, total {_usd(sum(r['total'] for r in rows) / n)}")
    return "\n".join(lines)


def show_check(c: dict) -> str:
    lines = [f"Costs itemized since {c['items_since'] or '(never: nothing itemized yet)'}; the last {c['days']} days."]
    lines += ["Invariants hold." if not c["problems"] else f"{len(c['problems'])} problem(s):"]
    lines += [f"  {p}" for p in c["problems"]]
    if c["raised"]:
        lines.append(f"{len(c['raised'])} request(s) raised (sent, maybe billed, no charge known):")
        lines += [f"  job {r['job_id']} {r['who']} ({r['model']}): {r['error']}" for r in c["raised"]]
    if c["daily"]:
        lines.append("OpenRouter's own daily count against the writing the jobs claimed:")
        lines += [f"  {d['day']}  {d['openrouter']:>9.4f}  claimed {d['claimed']:>9.4f}  "
                  f"unclaimed {d['unclaimed']:>8.4f}" for d in c["daily"]]
    return "\n".join(lines)


def main(argv=None, env=None) -> int:
    p = argparse.ArgumentParser(prog="python -m webapp.costaudit", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("workout", help="one workout, itemized")
    w.add_argument("ref", help="a conversation id or a build id")
    r = sub.add_parser("recent", help="a line per workout that made an MP3")
    r.add_argument("--days", type=int, default=DAYS)
    r.add_argument("--limit", type=int, default=LIMIT)
    c = sub.add_parser("check", help="the invariants, and what OpenRouter charged that no job claimed")
    c.add_argument("--days", type=int, default=DAYS)
    for s in (w, r, c):
        s.add_argument("--json", action="store_true")
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return 64 if e.code else 0
    if getattr(a, "days", 1) < 1 or getattr(a, "limit", 1) < 1:
        print("--days and --limit are whole numbers from 1", file=sys.stderr)
        return 64
    url = (os.environ if env is None else env).get("DATABASE_URL", "").strip()
    if not url:
        print("DATABASE_URL isn't set", file=sys.stderr)
        return 64
    conn = db.connect(url)
    try:
        if db.missing(conn):
            print("the database needs migrations the web service applies at start; deploy first", file=sys.stderr)
            return 1
        try:
            if a.cmd == "workout":
                out, text, code = workout(conn, a.ref), show_workout, 0
            elif a.cmd == "recent":
                out, text, code = recent(conn, a.days, a.limit), show_recent, 0
            else:
                out, text = check(conn, a.days), show_check
                code = 1 if out["problems"] else 0
        except LookupError as e:
            print(str(e), file=sys.stderr)
            return 1
        finally:
            conn.rollback()
        print(json.dumps(out, indent=1) if a.json else text(out))
        return code
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
