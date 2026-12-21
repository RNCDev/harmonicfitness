import { useState } from "react";
import type { BooksDay } from "../../lib/api";
import { usd } from "../../lib/format";
import { Button } from "../../ui/Button";

/** Money in against money out, a pair of bars a day (a week a pair past 45 days), with each bar's numbers on hover
 * and the same numbers in a table under it. */
export function DayChart({ days }: { days: BooksDay[] }) {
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
