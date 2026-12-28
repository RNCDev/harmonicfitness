// Whether every workout's costs add up, from the cost audit's check: said in a line, the problems listed. A check
// that couldn't be read says so, with Try again: on the panel that proves the books, silence would read as "fine".
import type { CostCheck } from "../../lib/api";
import { usd } from "../../lib/format";
import { Loadable } from "../../ui/Notice";
import { Note } from "../../ui/Note";

export function Health({ check, error, pending, onRetry }: { check: CostCheck | null; error: string | null; pending: boolean;
  onRetry: () => void }) {
  return (
    <Loadable value={check} error={error} pending={pending} onRetry={onRetry} what="the cost check">
      {(c) => {
        const unclaimed = c.unclaimed ?? 0;
        if (c.problems.length === 0) {
          return <Note tone="muted">Every workout's costs add up: each request said what it cost, and each job's
            items match its books.{unclaimed > 0.005 ? ` OpenRouter counted ${usd(unclaimed)} that no workout claimed.` : ""}</Note>;
        }
        return (
          <div className="bk-warn" role="status">
            <p>{c.problems.length} {c.problems.length === 1 ? "cost doesn't" : "costs don't"} add up:</p>
            <ul>{c.problems.slice(0, 5).map((p) => <li key={p}>{p}</li>)}</ul>
          </div>
        );
      }}
    </Loadable>
  );
}
