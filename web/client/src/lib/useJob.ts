// Following a background job: its event stream as it runs (a coach's turn), or reading it now and then until it ends.
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, NotSignedIn, plainError, type ErrorCode, type JobState, type Stage } from "./api";

type JobView = {
  id: number;
  state: JobState;
  error: string | null;
  /** What the page can offer for the error (Get minutes), when there is something. */
  code?: ErrorCode | null;
  stages: Stage[];
};

function jobError(e: unknown): string {
  if (e instanceof ApiError && e.status === 429) return "You already have jobs waiting. Give them a minute.";
  return plainError(e);
}

/** One job at a time: follow its events, then read how it ended. */
export function useJob() {
  const [job, setJob] = useState<JobView | null>(null);
  const source = useRef<EventSource | null>(null);

  const stop = useCallback(() => {
    source.current?.close();
    source.current = null;
  }, []);
  useEffect(() => stop, [stop]);

  const finish = useCallback(async (id: number) => {
    try {
      const j = await api.job(id);
      setJob((v) => (v && v.id === id ? { ...v, state: j.state, error: j.error, code: j.code ?? null } : v));
    } catch (e) {
      if (e instanceof NotSignedIn) return;   // the app is already on its way to the sign-in page
      setJob((v) => (v && v.id === id ? { ...v, state: "failed", error: jobError(e) } : v));
    }
  }, []);

  const follow = useCallback((id: number) => {
    stop();
    const es = new EventSource(`/api/jobs/${id}/events`);
    source.current = es;
    const seen = new Set<string>();
    es.onmessage = (e) => {
      if (e.lastEventId && seen.has(e.lastEventId)) return;
      seen.add(e.lastEventId);
      let body: Stage;
      try {
        body = JSON.parse(e.data);
      } catch {
        return;
      }
      setJob((v) => (v && v.id === id ? { ...v, state: "running", stages: [...v.stages, body] } : v));
    };
    es.addEventListener("state", (e) => {
      es.close();
      if (source.current === es) source.current = null;
      let end: { state?: JobState; error?: string | null; code?: ErrorCode | null } = {};
      try {
        end = JSON.parse((e as MessageEvent).data);
      } catch {
        /* read it from the job instead */
      }
      if (end.state === "failed") {
        setJob((v) => (v && v.id === id ? { ...v, state: "failed", error: end.error ?? null, code: end.code ?? null } : v));
      } else {
        void finish(id);
      }
    });
    es.onerror = () => {
      // The browser reconnects on its own; a refused stream (signed out, gone) is closed: read the job.
      if (es.readyState === EventSource.CLOSED) {
        if (source.current === es) source.current = null;
        void finish(id);
      }
    };
  }, [finish, stop]);

  /** Follow a job another call started (a conversation's turn). */
  const watch = useCallback((id: number) => {
    setJob({ id, state: "queued", error: null, stages: [] });
    follow(id);
  }, [follow]);

  return { job, watch, stop };
}

/** How waiting on a background job ended: its result once done, else why there is none. "gone": the screen that
 * asked closed first. */
type JobEnd = { state: "done"; result: unknown } | { state: "failed" | "timeout" | "gone" };

/** Wait for a worker job, reading it every `every` ms for at most `within` ms, while `live()` holds. The one
 * polling loop on this side: the feedback's summary uses it. A failed read ends it as
 * failed. */
export async function waitForJob(id: number, opts: { every?: number; within?: number; live?: () => boolean } = {})
  : Promise<JobEnd> {
  const { every = 1500, within = 90_000, live = () => true } = opts;
  const until = Date.now() + within;
  while (live()) {
    const j = await api.jobResult(id);
    if (j.state === "done") return { state: "done", result: j.result };
    if (j.state === "failed") return { state: "failed" };
    if (Date.now() >= until) return { state: "timeout" };
    await new Promise((r) => setTimeout(r, every));
  }
  return { state: "gone" };
}
