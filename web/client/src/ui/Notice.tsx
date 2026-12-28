// One look for what the page says back: an error (announced at once), a note (announced politely), something done
// ("Password changed.", one sentence, past tense) or something still on its way. Renders nothing without words. Loadable and Empty are the three states every list shares:
// loading, failed (with Try again), and empty (with the one thing to do next).
import type { ReactNode } from "react";
import { Button } from "./Button";
import { cx } from "../lib/cx";
import { Note } from "./Note";

export function Notice({ tone = "status", className, children }: {
  tone?: "error" | "status" | "done" | "busy";
  className?: string; children: ReactNode;
}) {
  if (children === null || children === undefined || children === false || children === "") return null;
  const cls = cx("notice", tone === "error" && "err", tone === "busy" && "busy", tone === "done" && "done", className);
  if (tone === "error") return <p className={cls} role="alert">{children}</p>;
  if (tone === "busy") return <p className={cls} role="status" aria-busy="true">{children}</p>;
  return <p className={cls} role="status">{children}</p>;
}

/** An empty list: a sentence on what will appear here, and the one action that gets there. */
export function Empty({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <Note tone="muted">{children}</Note>
      {action}
    </div>
  );
}

/** The reason something didn't load, and Try again (with `onRetry`). */
export function Failed({ error, onRetry, quiet = false }: { error: string; onRetry?: () => void; quiet?: boolean }) {
  return (
    <div className="failed">
      <Notice tone="error">{error}</Notice>
      {onRetry && <Button variant={quiet ? "text" : "secondary"} onClick={onRetry}>Try again</Button>}
    </div>
  );
}

/** A section's content once it's in: until then a line saying what's loading, in the room the content will take,
 * so nothing below it jumps; on failure, the error and Try again (with `onRetry`). A later read that fails keeps
 * the content and says so above it, so a list is never out of date without a word. `isEmpty` and `empty` show the
 * empty state in place of the content. While a new answer is `pending` (useResource's, after a change in what's
 * asked), the old one stays, dimmed and marked busy, so it never passes for the new one. */
export function Loadable<T>({ value, error, what, room = 0, onRetry, isEmpty, empty, pending = false, children }: {
  value: T | null | undefined; error?: string | null; what: string; room?: number; onRetry?: () => void;
  isEmpty?: (v: T) => boolean; empty?: ReactNode; pending?: boolean; children: (v: T) => ReactNode;
}) {
  if (value !== null && value !== undefined) {   // an empty answer is not an answer
    const shown = isEmpty?.(value) && empty !== undefined ? empty : children(value);
    return (
      <>
        {error && <Failed error={error} onRetry={onRetry} quiet />}
        {pending && !error ? <div className="stale" aria-busy="true">{shown}</div> : shown}
      </>
    );
  }
  if (error) return <Failed error={error} onRetry={onRetry} />;
  return (
    <span className="hold" style={{ ["--hold" as string]: `${room}px` }}>
      <Notice tone="busy">{`Loading ${what}…`}</Notice>
    </span>
  );
}
