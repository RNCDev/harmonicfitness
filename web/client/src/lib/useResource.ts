// What a screen loads from the server: asked once on mounting (and again when `deps` change or `reload` is
// called), the answer or the reason it failed, and nothing set once the screen has gone. A lost session says
// nothing here: api.ts has already sent the page to sign-in. Every screen that loads data uses this, with
// ui/Notice.tsx's Loadable to show it (layers.test.ts keeps the "still mounted?" flag in lib/).
import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { NotSignedIn, plainError } from "./api";

export type Resource<T> = {
  /** The answer, null until it's in. */
  data: T | null;
  /** Why the last ask failed, in words for a person; null while it's fine. */
  error: string | null;
  /** Asking again (a change in `deps`, or `reload`) while the last answer is still shown: Loadable marks it as on its
   * way out, so an old range's figures never pass for the new one's. */
  pending: boolean;
  /** Ask again (a Try again button). */
  reload: () => void;
  /** Change the answer here, as a save changes it on the server. */
  set: (update: (data: T | null) => T | null) => void;
  /** Ask again after a change, keeping the answer shown until the new one is in; a failure is said in `error`
   * (Loadable shows it above the answer it keeps). */
  refresh: () => Promise<void>;
};

export function useResource<T>(load: () => Promise<T>, fallback: string, deps: unknown[] = []): Resource<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(true);
  const [n, reload] = useReducer((x: number) => x + 1, 0);
  const latest = useRef(load);
  latest.current = load;

  useEffect(() => {
    let live = true;
    setError(null);
    setPending(true);
    latest.current().then((d) => { if (live) { setData(d); setPending(false); } }, (e) => {
      if (!live) return;
      setPending(false);
      if (!(e instanceof NotSignedIn)) setError(plainError(e, fallback));
    });
    return () => { live = false; };
  }, [n, fallback, ...deps]); // eslint-disable-line react-hooks/exhaustive-deps -- the caller's deps say when to ask again; `load` is read through a ref

  const set = useCallback((update: (data: T | null) => T | null) => setData(update), []);
  const mounted = useRef(true);
  useEffect(() => () => { mounted.current = false; }, []);
  const said = useRef(fallback);
  said.current = fallback;
  const refresh = useCallback(async () => {
    try {
      const d = await latest.current();
      if (mounted.current) { setData(d); setError(null); }
    } catch (e) {
      if (mounted.current && !(e instanceof NotSignedIn)) setError(plainError(e, said.current));
    }
  }, []);
  return { data, error, pending, reload, set, refresh };
}
