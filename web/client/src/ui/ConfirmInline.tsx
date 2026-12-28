// Asking before something is deleted, in place: the question, the brick button that does it, and the way back.
// Focus goes to the way back, so Enter never deletes by accident; when deleting needs something typed first (the
// account's password, `field`), focus goes there, and Enter in it confirms: `onConfirm` gets the form's submit, so the
// caller checks what's typed as every form does (lib/useChecked.ts). `canConfirm` is for an action that can't run just
// now (a session still loading), never for a box left empty.
import { useEffect, useId, useRef, type FormEvent, type ReactNode } from "react";
import { Button } from "./Button";
import { cx } from "../lib/cx";

export function ConfirmInline({ question, detail, field, canConfirm = true, confirm, keep = "Keep it", busy = false,
  onConfirm, onKeep, className }: {
  question: string;
  /** What goes, or what it means: said under the question, and read with it. */
  detail?: string;
  /** What must be typed first (a Field), inside a form so Enter confirms. */
  field?: ReactNode;
  canConfirm?: boolean;
  confirm: string; keep?: string; busy?: boolean; onConfirm: (e?: FormEvent<HTMLFormElement>) => void; onKeep: () => void;
  className?: string;
}) {
  const root = useRef<HTMLFormElement & HTMLSpanElement>(null);
  const detailId = useId();
  const described = detail ? detailId : undefined;
  const back = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (field) root.current?.querySelector<HTMLElement>("input, textarea, select")?.focus();
    else back.current?.focus();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps -- focus once, as the question opens
  const buttons = (
    <>
      <Button type={field ? "submit" : "button"} danger busy={busy} disabled={!canConfirm}
        onClick={field ? undefined : () => onConfirm()}>{confirm}</Button>
      <Button ref={back} disabled={busy} onClick={onKeep}>{keep}</Button>
    </>
  );
  if (!field) {
    return (
      <span ref={root} className={cx("confirm", className)} role="group" aria-label={question}
        aria-describedby={described}>
        <span className="confirm-q">{question}</span>
        {detail && <span className="confirm-detail" id={detailId}>{detail}</span>}
        {buttons}
      </span>
    );
  }
  return (
    <form ref={root} className={cx("confirm confirm-form", className)} aria-label={question} aria-describedby={described}
      onSubmit={(e) => { e.preventDefault(); if (canConfirm && !busy) onConfirm(e); }} noValidate>
      <p className="confirm-q">{question}</p>
      {detail && <p className="confirm-detail" id={detailId}>{detail}</p>}
      {field}
      <span className="confirm">{buttons}</span>
    </form>
  );
}
