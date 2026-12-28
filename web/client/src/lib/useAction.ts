// A button's call to the server: busy while it runs, its error in words, and nothing to do for a lost session
// (api.ts sends the page to sign-in itself).
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, NotSignedIn, plainError } from "./api";
import { SAID } from "./messages";

/** Thrown by an action's work to end it without an error: the caller already said what happened. */
export class Quiet extends Error {}

/** `run` calls `work`, resolving true when it went through. While one is on its way another press does nothing
 * (false): some of these calls spend money. `hold` keeps the button busy after success, for an
 * action whose screen goes away on its own (a recording starting, a checkout page opening); a page the browser
 * brings back from its memory with Back (the back-forward cache, `pageshow` with `persisted`) gets the button back,
 * since what it was waiting on never comes. `field` is the form box a refusal is about,
 * when the server named one: the form says the error under that box instead of above the button. */
export function useAction<A extends unknown[]>(work: (...a: A) => Promise<unknown>,
  { fallback = SAID.unreachable, hold = false }: { fallback?: string; hold?: boolean } = {}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [field, setField] = useState<string | null>(null);
  const latest = useRef(work);
  latest.current = work;
  const going = useRef(false);
  const free = useCallback(() => { going.current = false; setBusy(false); }, []);
  useEffect(() => {
    if (!hold) return;
    const back = (e: PageTransitionEvent) => { if (e.persisted) free(); };
    window.addEventListener("pageshow", back);
    return () => window.removeEventListener("pageshow", back);
  }, [hold, free]);
  const run = useCallback(async (...a: A): Promise<boolean> => {
    if (going.current) return false;
    going.current = true;
    setBusy(true);
    setError(null);
    setField(null);
    try {
      await latest.current(...a);
      if (!hold) free();
      return true;
    } catch (e) {
      free();
      if (!(e instanceof NotSignedIn) && !(e instanceof Quiet)) {
        setError(plainError(e, fallback));
        setField(e instanceof ApiError ? e.field ?? null : null);
      }
      return false;
    }
  }, [fallback, hold, free]);
  const clear = useCallback(() => { setError(null); setField(null); }, []);
  /** The error for one box (`name`), or, with no name, the error no box claims. */
  const errorFor = (name?: string) => (name ? (field === name ? error : null) : field ? null : error);
  return { run, busy, error, field, errorFor, clear };
}

/** Change a value at once, save it, and put it back if the server refuses: the error, or null once saved. */
export async function optimistic<T>(before: T, next: T, show: (v: T) => void, save: () => Promise<unknown>,
  failed = SAID.notSaved): Promise<string | null> {
  show(next);
  try {
    await save();
    return null;
  } catch (e) {
    show(before);
    return e instanceof NotSignedIn ? null : plainError(e, failed);
  }
}

/** A change shown at once and saved behind, for a value its caller keeps: `apply` shows `next`, saves, and puts
 * `before` back if the server refuses; `error` is why the last change didn't hold, said under the control it changed. */
export function useOptimistic<T>(failed?: string) {
  const [error, setError] = useState<string | null>(null);
  const apply = useCallback(async (before: T, next: T, show: (v: T) => void, save: () => Promise<unknown>) => {
    setError(null);
    setError(await optimistic(before, next, show, save, failed));
  }, [failed]);
  return [apply, error] as const;
}

/** A setting that switches at once and saves behind: its value, the setter, and why the last change didn't hold. */
export function useSaved<T>(initial: T, save: (v: T) => Promise<unknown>, failed?: string) {
  const [value, setValue] = useState(initial);
  const [apply, error] = useOptimistic<T>(failed);
  const now = useRef(value);
  now.current = value;
  const set = useCallback((next: T) => apply(now.current, next, setValue, () => save(next)), [apply, save]);
  return [value, set, error] as const;
}
