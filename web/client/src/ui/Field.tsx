// A labelled input with its hint and its error beside it, tied to it for a screen reader. The error is the box's
// description, not an alert: a form that's tried moves focus to the first box that's wrong (lib/useChecked.ts), and
// the reason is read there, so a rule that flips as they type never interrupts them.
import { cloneElement, type ReactElement } from "react";
import { cx } from "../lib/cx";
import { Note } from "./Note";

export function Field({ id, label, hint, error, hideLabel = false, className, children }: {
  id: string; label: string; hint?: string | null; error?: string | null; hideLabel?: boolean; className?: string;
  children: ReactElement;
}) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errId = error ? `${id}-err` : undefined;
  const described = [hintId, errId].filter(Boolean).join(" ") || undefined;
  return (
    <div className={cx("field", className)}>
      <label htmlFor={id} className={hideLabel ? "sr" : "label"}>{label}</label>
      {cloneElement(children, { id, "aria-invalid": error ? true : undefined, "aria-describedby": described })}
      {hint && <Note id={hintId} tone="muted">{hint}</Note>}
      {error && <p id={errId} className="notice err">{error}</p>}
    </div>
  );
}
