// The Admin page (0.87.0), for the accounts HARMONICFITNESS_ADMINS names: the site's books for a range of days.
// It leads with what one workout costs and what a minute earns, then each workout's cost from the cost audit
// (webapp/costaudit.py: itemized on a click, with its check that every cost adds up), then what it earned (minute
// packs through Stripe) against what it cost (OpenRouter for writing, the voice machine, Fly), a day-by-day chart,
// how the site is used, and each listener. A cost that isn't tracked says so and the profit is marked incomplete:
// never a silent $0. Each of its three reads goes through Loadable: loading, failed with Try again, and while a new
// range is on its way, the last one dimmed.
import { useState } from "react";
import { api, type Books, type CostCheck, type CostRow } from "../../lib/api";
import { cents, count, pct, usd } from "../../lib/format";
import { SAID } from "../../lib/messages";
import { useResource, type Resource } from "../../lib/useResource";
import { Button } from "../../ui/Button";
import { Loadable } from "../../ui/Notice";
import { PageHeader } from "../../ui/PageHeader";
import { DayChart } from "./DayChart";
import { Fact, Head, Row } from "./Figures";
import { Health } from "./Health";
import { Workouts } from "./Workouts";
import { Note } from "../../ui/Note";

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
        <Note tone="muted">How HarmonicFitness is used, and what it earns and costs. Every day is a UTC day.</Note>
      </PageHeader>
      <div className="bk-range" role="group" aria-label="Range">
        {RANGES.map((r) => (
          <Button key={r.days} variant="secondary" pressed={days === r.days} onClick={() => setDays(r.days)}>{r.label}</Button>
        ))}
      </div>
      <Loadable value={res.data} error={res.error} pending={res.pending} onRetry={res.reload} what="the books">
        {(b) => <BooksView b={b} rows={rows} check={check} />}
      </Loadable>
    </section>
  );
}

const ALL_DAYS = 3650;

function BooksView({ b, rows, check }: { b: Books; rows: Resource<CostRow[]>; check: Resource<CostCheck> }) {
  const m = b.money;
  // the figures that rest on the rows wait for this range's rows, never mixing the last range's with these books
  const settled = rows.data !== null && !rows.pending && !rows.error;
  const made = settled ? rows.data! : [];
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
        <Head label="A workout costs" value={!settled ? "…" : n ? cents(spent / n) : "—"}
          note={!settled ? "" : n ? `average of ${count(n)} · ${cents(made.reduce((s, r) => s + r.write, 0) / n)} writing, ${cents(made.reduce((s, r) => s + r.voice, 0) / n)} voice` : "no workouts recorded in this range"} />
        <Head label="A minute costs" value={!settled ? "…" : perMinute === null ? "—" : cents(perMinute)}
          note={!settled ? "" : perMinute === null ? "no minutes recorded in this range" : `to make: ${count(minutes)} minutes recorded`} />
        <Head label="Margin a minute" value={!settled ? "…" : sells === null || perMinute === null ? "—" : pct((sells - perMinute) / sells)}
          note={!settled ? "" : sells === null ? "nothing sold" : `sells for ${cents(sells)} after Stripe${sold ? "" : ` (the ${biggest?.minutes}-minute pack)`}`} />
        <Head label={m.missing.length ? "Profit so far" : "Profit"} value={usd(m.profit)}
          note={m.missing.length ? `Leaves out ${m.missing.join(", ")}` : `${usd(m.net)} in, less Stripe, workouts and Fly`} warn={m.missing.length > 0} />
      </section>

      <section className="bk-block" aria-labelledby="bk-workouts">
        <h2 className="bk-h" id="bk-workouts">Workouts</h2>
        <Health check={check.data} error={check.error} pending={check.pending} onRetry={check.reload} />
        <Loadable value={rows.data} error={rows.error} pending={rows.pending} onRetry={rows.reload} what="the workouts' costs"
          isEmpty={(r) => r.length === 0} empty={<Note tone="muted">No workouts were recorded in this range.</Note>}>
          {(r) => <Workouts rows={r} />}
        </Loadable>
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
            <Row k="Voice" v={cost(m.voice)} note={m.voice === null ? tracking(m) : "what speaking them cost, estimated"} />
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
          <Fact k="Voicing a minute" v={b.units.voice_per_minute === null ? "Not tracked" : cents(b.units.voice_per_minute)} note="estimated" />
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
        {m.costs_since && <Note tone="muted">Cost is their workouts' writing and voice, counted since
          {" "}{m.costs_since}; profit is what they paid, less Stripe's fee and that cost.</Note>}
        {b.listeners.length === 0 ? <Note tone="muted">No one did anything in this range.</Note> : (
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
          <Note tone="muted">Leaves out {b.fly.left_out.join(", ")}.</Note>
        </section>
      )}
    </div>
  );
}

const cost = (v: number | null) => (v === null ? "Not tracked" : usd(-v));
const tracking = (m: Books["money"]) => (m.costs_since ? `not counted before ${m.costs_since}` : "not counted yet");
