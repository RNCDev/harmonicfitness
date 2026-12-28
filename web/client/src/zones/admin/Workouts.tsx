// The Admin page's workouts: a line per workout that made an MP3, newest first, each itemized on a click from the cost
// audit (webapp/costaudit.py).
import { useState } from "react";
import { api, type CostRow, type CostWorkout } from "../../lib/api";
import { cents, count, pct, utcMinute } from "../../lib/format";
import { SAID } from "../../lib/messages";
import { useResource } from "../../lib/useResource";
import { Button } from "../../ui/Button";
import { Loadable } from "../../ui/Notice";
import { Note } from "../../ui/Note";

/** A line per workout that made an MP3, newest first; a click itemizes one. */
export function Workouts({ rows }: { rows: CostRow[] }) {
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
                    {shown ? "▾" : "▸"} {utcMinute(r.recorded)}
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
          {w.not_tracked.length > 0 && <Note size="sm" tone="muted">Not counted here: {w.not_tracked.join("; ")}.</Note>}
        </div>
      )}
    </Loadable>
  );
}
