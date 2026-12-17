// The Admin page (0.87.0), for the accounts HARMONICFITNESS_ADMINS names: the site's books for a range of days.
// It leads with what one workout costs and what a minute earns, then each workout's cost from the cost audit
// (webapp/costaudit.py: itemized on a click, with its check that every cost adds up), then what it earned (minute
// packs through Stripe) against what it cost (OpenRouter for writing, the voice machine, Fly), a day-by-day chart,
// how the site is used, and each listener. A cost that isn't tracked says so and the profit is marked incomplete:
// never a silent $0.
import { useState } from "react";
import { api, type Books, type BooksDay, type CostCheck, type CostRow, type CostWorkout } from "../lib/api";
import { count, pct, usd } from "../lib/format";
import { SAID } from "../lib/messages";
import { useResource } from "../lib/useResource";
import { Button } from "../ui/Button";
import { Loadable } from "../ui/Notice";
import { PageHeader } from "../ui/PageHeader";

const RANGES: { days: number; label: string }[] = [
  { days: 7, label: "7 days" }, { days: 30, label: "30 days" }, { days: 90, label: "90 days" }, { days: 0, label: "All time" },
];

export function AdminPage({ onClose }: { onClose: () => void }) {
  const [days, setDays] = useState(30);
  const res = useResource(() => api.books(days), SAID.books, [days]);
  const audit = days || ALL_DAYS;   // the cost audit counts back from now; "All time" is as far as it reaches
  const rows = useResource(() => api.costsRecent(audit), SAID.costs, [audit]);
  const check = useResource(() => api.costsCheck(audit), SAID.costs, [audit]);
  return (
    <section className="page wide" aria-labelledby="admin-title">
      <PageHeader id="admin-title" title="Admin" onClose={onClose}>
        <p className="page-note">How HarmonicFitness is used, and what it earns and costs. Every day is a UTC day.</p>
      </PageHeader>
      <div className="bk-range" role="group" aria-label="Range">
        {RANGES.map((r) => (
          <Button key={r.days} variant="secondary" pressed={days === r.days} onClick={() => setDays(r.days)}>{r.label}</Button>
        ))}
      </div>
      <Loadable value={res.data} error={res.error} onRetry={res.reload} what="the books">
        {(b) => <BooksView b={b} rows={rows.data} rowsError={rows.error} check={check.data} />}
      </Loadable>
    </section>
  );
}

const ALL_DAYS = 3650;

function BooksView({ b, rows, rowsError, check }: { b: Books; rows: CostRow[] | null; rowsError: string | null;
  check: CostCheck | null }) {
  const m = b.money;
  const made = rows ?? [];
  const n = made.length;
  const spent = made.reduce((s, r) => s + r.total, 0);
  const minutes = made.reduce((s, r) => s + r.minutes, 0);
  // what a minute brings in after Stripe: from what was sold in the range, else at the biggest pack's price
  const biggest = b.units.packs.reduce<Books["units"]["packs"][number] | null>((x, p) => (!x || p.minutes > x.minutes ? p : x), null);
  const sold = b.units.minutes_sold > 0;
  const sells = sold ? (m.net - m.fees) / b.units.minutes_sold : biggest?.after_fee ?? null;
  const perMinute = minutes > 0 ? spent / minutes : null;
  return (
    <div className="bk">
      <p className="bk-span">{b.from === b.to ? b.from : `${b.from} to ${b.to}`}</p>

      <section className="bk-heads" aria-label="At a glance">
        <Head label="A workout costs" value={rows === null ? "…" : n ? cents(spent / n) : "—"}
          note={rows === null ? "" : n ? `average of ${count(n)} · ${cents(made.reduce((s, r) => s + r.write, 0) / n)} writing, ${cents(made.reduce((s, r) => s + r.voice, 0) / n)} voice` : "no workouts recorded in this range"} />
        <Head label="A minute costs" value={perMinute === null ? "—" : cents(perMinute)}
          note={perMinute === null ? "no minutes recorded in this range" : `to make: ${count(minutes)} minutes recorded`} />
        <Head label="Margin a minute" value={sells === null || perMinute === null ? "—" : pct((sells - perMinute) / sells)}
          note={sells === null ? "nothing sold" : `sells for ${cents(sells)} after Stripe${sold ? "" : ` (the ${biggest?.minutes}-minute pack)`}`} />
        <Head label={m.missing.length ? "Profit so far" : "Profit"} value={usd(m.profit)}
          note={m.missing.length ? `Leaves out ${m.missing.join(", ")}` : `${usd(m.net)} in, less Stripe, workouts and Fly`} warn={m.missing.length > 0} />
      </section>

      <section className="bk-block" aria-labelledby="bk-workouts">
        <h2 className="bk-h" id="bk-workouts">Workouts</h2>
        <Health check={check} />
        {rowsError ? <p className="bk-none">{rowsError}</p> : rows === null ? <p className="bk-none">Loading…</p>
          : n === 0 ? <p className="bk-none">No workouts were recorded in this range.</p> : <Workouts rows={made} />}
      </section>

      <section className="bk-block" aria-labelledby="bk-pl">
        <h2 className="bk-h" id="bk-pl">Profit and loss</h2>
        <table className="bk-table bk-pl">
          <tbody>
            <Row k="Packs sold" v={usd(m.sales)} />
            <Row k="Refunds" v={usd(-m.refunds)} />
            <Row k="Net revenue" v={usd(m.net)} strong />
            <Row k="Stripe fees" v={usd(-m.fees)} note="estimated at 2.9% + 30¢ a payment" />
            <Row k="Writing" v={cost(m.write)} note={m.write === null ? tracking(m) : "what OpenRouter charged"} />
            <Row k="Voice" v={cost(m.voice)} note={m.voice === null ? tracking(m) : "the voice machine's busy time, estimated"} />
            <Row k="OpenRouter, not claimed by a workout" v={cost(m.unattributed)}
              note={m.unattributed === null ? "not read yet: OpenRouter's own daily count" : "OpenRouter's own count, less what workouts reported"} />
            <Row k="Fly machines" v={cost(m.fly)} note={m.fly === null ? b.fly.why ?? undefined : "estimated from what runs"} />
            <Row k={m.missing.length ? "Profit so far" : "Gross profit"} v={usd(m.profit)} strong />
            <Row k="Margin" v={pct(m.margin)} />
          </tbody>
        </table>
      </section>

      <section className="bk-block" aria-labelledby="bk-days">
        <h2 className="bk-h" id="bk-days">Day by day</h2>
        <DayChart days={b.daily} />
      </section>

      <section className="bk-block" aria-labelledby="bk-units">
        <h2 className="bk-h" id="bk-units">A minute, sold and made</h2>
        <div className="bk-scroll">
          <table className="bk-table">
            <thead><tr><th>Pack</th><th>Price</th><th>A minute</th><th>After Stripe</th><th>Cost to make</th><th>Margin a minute</th></tr></thead>
            <tbody>
              {b.units.packs.map((p) => {
                const c = b.units.cost_per_minute;
                return (
                  <tr key={p.id}>
                    <th scope="row">{p.minutes} minutes</th><td>{usd(p.price)}</td><td>{usd(p.per_minute, true)}</td>
                    <td>{usd(p.after_fee, true)}</td><td>{c === null ? "Not tracked" : usd(c, true)}</td>
                    <td>{c === null ? "—" : pct((p.after_fee - c) / p.after_fee)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <dl className="bk-facts">
          <Fact k="Minutes sold" v={count(b.units.minutes_sold)} note={b.units.per_minute_sold === null ? undefined : `${usd(b.units.per_minute_sold, true)} a minute on average`} />
          <Fact k="Minutes recorded" v={count(b.units.minutes_recorded)} note={`${count(b.units.recordings)} ${b.units.recordings === 1 ? "recording" : "recordings"}`} />
          <Fact k="Minutes given away" v={count(b.units.minutes_given)} note="to start with, and by hand" />
          <Fact k="Writing a workout" v={b.units.write_per_recording === null ? "Not tracked" : cents(b.units.write_per_recording)} note="OpenRouter, per recording" />
          <Fact k="Voicing a minute" v={b.units.voice_per_minute === null ? "Not tracked" : cents(b.units.voice_per_minute)} note="the voice machine, estimated" />
        </dl>
      </section>

      <section className="bk-block" aria-labelledby="bk-usage">
        <h2 className="bk-h" id="bk-usage">Who's using it</h2>
        <dl className="bk-facts">
          <Fact k="Accounts" v={count(b.usage.accounts)} note={`${count(b.usage.new_accounts)} new in this range`} />
          <Fact k="Active" v={count(b.usage.active)} note="talked to a coach or recorded" />
          <Fact k="Conversations" v={count(b.usage.turns)} note={`${count(b.usage.talking)} ${b.usage.talking === 1 ? "person" : "people"}, last ${b.usage.turn_days} days (kept no longer)`} />
          <Fact k="Paying" v={count(b.usage.payers)} note={`${count(b.usage.payers_ever)} ever, ${count(b.usage.repeat_payers)} more than once`} />
          <Fact k="Ever paid" v={pct(b.usage.paid_share)} note="of all accounts" />
          <Fact k="Ever recorded" v={pct(b.usage.recorded_share)} note="of all accounts" />
        </dl>
      </section>

      <section className="bk-block" aria-labelledby="bk-people">
        <h2 className="bk-h" id="bk-people">Listeners</h2>
        {m.costs_since && <p className="bk-none">Cost is their workouts' writing and voice, counted since
          {" "}{m.costs_since}; profit is what they paid, less Stripe's fee and that cost.</p>}
        {b.listeners.length === 0 ? <p className="bk-none">No one did anything in this range.</p> : (
          <div className="bk-scroll">
            <table className="bk-table bk-people">
              <thead><tr><th>Listener</th><th>Joined</th><th>Paid</th><th>Bought</th><th>Recorded</th><th>Left</th><th>Cost</th><th>Profit</th></tr></thead>
              <tbody>
                {b.listeners.map((p) => (
                  <tr key={p.username}>
                    <th scope="row">{p.username}</th><td>{p.joined}</td><td>{usd(p.paid)}</td>
                    <td>{p.bought ? `${count(p.bought)} min` : "—"}</td>
                    <td>{p.recorded ? `${count(p.recorded)} min (${p.recordings})` : "—"}</td>
                    <td>{count(p.balance)} min</td><td>{p.cost === null ? "Not tracked" : usd(p.cost)}</td>
                    <td className={p.profit < 0 ? "bk-neg" : undefined}>{usd(p.profit)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {b.fly.monthly !== null && (
        <section className="bk-block" aria-labelledby="bk-fly">
          <h2 className="bk-h" id="bk-fly">Fly, a month</h2>
          <table className="bk-table bk-pl">
            <tbody>
              {b.fly.lines.map((l, i) => <Row key={i} k={l.what} v={usd(l.monthly)} />)}
              <Row k="Estimated" v={usd(b.fly.monthly)} strong />
            </tbody>
          </table>
          <p className="bk-none">Leaves out {b.fly.left_out.join(", ")}.</p>
        </section>
      )}
    </div>
  );
}

const cost = (v: number | null) => (v === null ? "Not tracked" : usd(-v));
const tracking = (m: Books["money"]) => (m.costs_since ? `not counted before ${m.costs_since}` : "not counted yet");
/** Dollars under one as cents, to a tenth ("14.3¢"); a dollar or more as dollars. */
const cents = (v: number) => (Math.abs(v) < 1 ? `${(v * 100).toFixed(1)}¢` : usd(v));
/** A UTC time to the minute: "2026-12-17 14:02". */
const when = (iso: string) => new Date(iso).toISOString().slice(0, 16).replace("T", " ");

/** Whether every workout's costs add up, from the cost audit's check: said in a line, the problems listed. */
function Health({ check }: { check: CostCheck | null }) {
  if (check === null) return null;
  const unclaimed = check.unclaimed ?? 0;
  if (check.problems.length === 0) {
    return <p className="bk-none">Every workout's costs add up: each request said what it cost, and each job's
      items match its books.{unclaimed > 0.005 ? ` OpenRouter counted ${usd(unclaimed)} that no workout claimed.` : ""}</p>;
  }
  return (
    <div className="bk-warn" role="status">
      <p>{check.problems.length} {check.problems.length === 1 ? "cost doesn't" : "costs don't"} add up:</p>
      <ul>{check.problems.slice(0, 5).map((p) => <li key={p}>{p}</li>)}</ul>
    </div>
  );
}

/** A line per workout that made an MP3, newest first; a click itemizes one. */
function Workouts({ rows }: { rows: CostRow[] }) {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="bk-scroll">
      <table className="bk-table bk-work">
        <thead><tr><th>Recorded (UTC)</th><th>Minutes</th><th>Writing</th><th>Voice</th><th>Total</th><th>A minute</th><th>Requests</th></tr></thead>
        <tbody>
          {rows.map((r) => {
            const shown = open === r.conversation_id;
            return [
              <tr key={r.conversation_id}>
                <th scope="row">
                  <Button variant="text" aria-expanded={shown} onClick={() => setOpen(shown ? null : r.conversation_id)}>
                    {shown ? "▾" : "▸"} {when(r.recorded)}
                  </Button>
                </th>
                <td>{r.minutes || "—"}</td><td>{cents(r.write)}</td><td>{cents(r.voice)}</td>
                <td className="bk-strong">{cents(r.total)}</td><td>{r.minutes ? cents(r.total / r.minutes) : "—"}</td>
                <td>{r.requests}{r.searches ? ` · ${r.searches} ${r.searches === 1 ? "search" : "searches"}` : ""}
                  {r.errors ? <span className="bk-neg"> · {r.errors} failed</span> : null}</td>
              </tr>,
              shown && <tr key={`${r.conversation_id}-items`} className="bk-items"><td colSpan={7}><Itemized id={r.conversation_id} /></td></tr>,
            ];
          })}
        </tbody>
      </table>
    </div>
  );
}

/** One workout, itemized: who asked in which phase, their tokens and cost, and each render. */
function Itemized({ id }: { id: number }) {
  const res = useResource(() => api.costWorkout(id), SAID.costs, [id]);
  return (
    <Loadable value={res.data} error={res.error} onRetry={res.reload} what="this workout's costs">
      {(w: CostWorkout) => (
        <div className="bk-itemized">
          <table className="bk-table">
            <thead><tr><th>Step</th><th>Requests</th><th>Tokens in</th><th>Read from cache</th><th>Out</th><th>Searches</th><th>Seconds</th><th>Cost</th></tr></thead>
            <tbody>
              {w.groups.filter((g) => g.kind === "write").map((g) => (
                <tr key={`${g.who}-${g.phase}`}>
                  <th scope="row">{g.who}{g.phase ? `, ${g.phase}` : ""}{g.errors ? <span className="bk-neg"> ({g.errors} failed)</span> : null}</th>
                  <td>{g.requests}</td><td>{count(g.tokens_in)}</td>
                  <td>{g.tokens_in ? pct(g.tokens_cached / g.tokens_in) : "—"}</td><td>{count(g.tokens_out)}</td>
                  <td>{g.searches || "—"}</td><td>{Math.round(g.seconds)}</td><td>{cents(g.usd)}</td>
                </tr>
              ))}
              {w.renders.map((r) => (
                <tr key={r.build_id + r.who}>
                  <th scope="row">voice, {r.who}</th><td colSpan={5} /><td>{Math.round(r.busy_s)}</td><td>{cents(r.usd)}</td>
                </tr>
              ))}
              <tr className="strong"><th scope="row">Total</th><td colSpan={6} /><td>{cents(w.total)}</td></tr>
            </tbody>
          </table>
          {w.not_tracked.length > 0 && <p className="bk-note">Not counted here: {w.not_tracked.join("; ")}.</p>}
        </div>
      )}
    </Loadable>
  );
}

function Head({ label, value, note, warn = false }: { label: string; value: string; note: string; warn?: boolean }) {
  return (
    <div className="bk-head">
      <p className="bk-head-k">{label}</p>
      <p className="bk-head-v">{value}</p>
      <p className={`bk-head-n${warn ? " warn" : ""}`}>{note}</p>
    </div>
  );
}

function Row({ k, v, note, strong = false }: { k: string; v: string; note?: string; strong?: boolean }) {
  return (
    <tr className={strong ? "strong" : undefined}>
      <th scope="row">{k}{note && <span className="bk-note">{note}</span>}</th>
      <td>{v}</td>
    </tr>
  );
}

function Fact({ k, v, note }: { k: string; v: string; note?: string }) {
  return (
    <div className="bk-fact">
      <dt>{k}</dt>
      <dd><span className="bk-fact-v">{v}</span>{note && <span className="bk-note">{note}</span>}</dd>
    </div>
  );
}

/** Money in against money out, a pair of bars a day (a week a pair past 45 days), with each bar's numbers on hover
 * and the same numbers in a table under it. */
function DayChart({ days }: { days: BooksDay[] }) {
  const weekly = days.length > 45;
  const groups: { label: string; inn: number; out: number; known: boolean }[] = [];
  days.forEach((d, i) => {
    const out = (d.write ?? 0) + (d.voice ?? 0) + (d.unattributed ?? 0) + (d.fly ?? 0) + d.fees;
    const known = d.write !== null && d.voice !== null && d.fly !== null;
    if (!weekly || i % 7 === 0) groups.push({ label: weekly ? `Week of ${d.day}` : d.day, inn: 0, out: 0, known: true });
    const g = groups[groups.length - 1];
    g.inn += d.sales - d.refunds;
    g.out += out;
    g.known = g.known && known;
  });
  const top = Math.max(1, ...groups.map((g) => Math.max(g.inn, g.out)));
  const W = 720, H = 200, pad = 28, gw = (W - pad) / groups.length, bw = Math.max(2, Math.min(14, gw / 2 - 2));
  const y = (v: number) => H - 20 - (Math.max(0, v) / top) * (H - 36);
  const [show, setShow] = useState(false);
  return (
    <div className="bk-chart">
      <div className="bk-legend" aria-hidden="true">
        <span><i className="bk-key in" />Money in (net)</span>
        <span><i className="bk-key out" />Money out{groups.some((g) => !g.known) ? " (what's tracked)" : ""}</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Money in and money out, ${weekly ? "week" : "day"} by ${weekly ? "week" : "day"}`}>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line className="bk-grid" x1={pad} x2={W} y1={y(top * f)} y2={y(top * f)} />
            <text className="bk-axis" x={pad - 4} y={y(top * f) + 4} textAnchor="end">{top * f >= 10 ? `$${Math.round(top * f)}` : `$${(top * f).toFixed(1)}`}</text>
          </g>
        ))}
        {groups.map((g, i) => {
          const x = pad + i * gw + gw / 2;
          return (
            <g key={g.label} className="bk-bar">
              <title>{`${g.label}: in ${usd(g.inn)}, out ${usd(g.out)}${g.known ? "" : " (some costs not tracked)"}`}</title>
              <rect className="bk-hit" x={pad + i * gw} y={0} width={gw} height={H - 20} />
              <rect className="in" x={x - bw - 1} y={y(g.inn)} width={bw} height={Math.max(0, H - 20 - y(g.inn))} rx={2} />
              <rect className="out" x={x + 1} y={y(g.out)} width={bw} height={Math.max(0, H - 20 - y(g.out))} rx={2} />
            </g>
          );
        })}
        <line className="bk-base" x1={pad} x2={W} y1={H - 20} y2={H - 20} />
        <text className="bk-axis" x={pad} y={H - 4}>{groups[0]?.label.replace("Week of ", "")}</text>
        <text className="bk-axis" x={W} y={H - 4} textAnchor="end">{groups[groups.length - 1]?.label.replace("Week of ", "")}</text>
      </svg>
      <Button variant="text" onClick={() => setShow((s) => !s)} aria-expanded={show}>{show ? "Hide the table" : "Show as a table"}</Button>
      {show && (
        <div className="bk-scroll">
          <table className="bk-table">
            <thead><tr><th>{weekly ? "Week of" : "Day"}</th><th>Money in</th><th>Money out</th><th>Difference</th></tr></thead>
            <tbody>{groups.map((g) => (
              <tr key={g.label}><th scope="row">{g.label.replace("Week of ", "")}</th><td>{usd(g.inn)}</td>
                <td>{usd(g.out)}{g.known ? "" : " *"}</td><td>{usd(g.inn - g.out)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
