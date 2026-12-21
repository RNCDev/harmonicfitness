// A form's rules, checked once the listener has tried to send it: nothing is said while they first type, then each
// rule's message sits under its box and updates as they type. Sending stops at a broken rule, so the server never
// hears a form the page already knows is wrong. Every form checks this way: its submit button is never switched off
// because a box is empty or wrong (only while it's busy, or when the action can't run just now); pressing it says
// what's missing, in words.
// Each try, and each refusal the form is given (`refused`, the action's error), moves focus to the first box that's
// wrong, where a screen reader reads the reason from the box's description (ui/Field.tsx): so a box's message is never
// an alert that would interrupt each keystroke.
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

export function useChecked(refused?: string | null) {
  const [tries, setTries] = useState(0);
  const form = useRef<HTMLFormElement | null>(null);
  /** The rule's message for `value`, once they've tried; null before, and while it holds. */
  const check = useCallback(<V,>(rule: (v: V) => string | null, value: V) => (tries > 0 ? rule(value) : null), [tries]);
  /** The form's submit: marks it tried, then runs `send` (which re-checks the rules itself and stops quietly). */
  const submit = useCallback((e: FormEvent<HTMLFormElement>, send: () => void) => {
    e.preventDefault();
    form.current = e.currentTarget;
    setTries((n) => n + 1);
    send();
  }, []);
  /** Back to untried: a form that went through, or switched what it's for. */
  const reset = useCallback(() => setTries(0), []);
  // after a try or a refusal, the first box that's wrong takes focus
  useEffect(() => {
    if (tries === 0 && !refused) return;
    form.current?.querySelector<HTMLElement>("[aria-invalid='true']")?.focus();
  }, [tries, refused]);
  return { tried: tries > 0, check, submit, reset };
}
