// The server's JSON API: the calls, and what a refusal is. The shapes it answers with are in apiTypes.ts (and come
// from here too), and following a job is useJob.ts.
import { SAID } from "./messages";
import type { RequestPicks } from "./request";
import type { SkyKind, AuthInfo, Books, Computer, Conversation, CostCheck, CostRow, CostWorkout, DeviceLink, Level, LevelState, Me, MinutesState, Rating, StartInfo, When, Workout } from "./apiTypes";

export type * from "./apiTypes";

/** The product's name, in one place on this side. */
export const APP_NAME = "HarmonicFitness";

export class NotSignedIn extends Error {}
/** What the page offers for a refusal or a failed job, named by the server beside its words (0.71.0): the page reads
 * the code, never the wording. Every refusal carries one since 0.111.0 (web/webapp/refusals.py); a status's own
 * code ("conflict", "too_many", ...) when the route names none. A code only grows. */
export type ErrorCode =
  | "no_minutes" | "queue_full" | "daily_turns" | "daily_chars" | "still_working" | "nothing_waiting"
  | "already_scheduled" | "time_passed" | "being_written" | "files_changed" | "too_many_computers"
  | "signin_unavailable" | "checkout_unavailable" | "engine_failed"
  | "invalid" | "not_signed_in" | "forbidden" | "not_found" | "not_allowed" | "conflict" | "gone" | "too_large"
  | "unsupported_type" | "bad_range" | "too_many" | "internal" | "upstream" | "unavailable" | "error";
/** A refusal, in the server's words; `field` names the form's box it's about, and `code` what the page can offer for
 * it, when the server says. */
export class ApiError extends Error {
  /** `written`: the route wrote `message` for the listener (a string detail), not a schema's list of problems. */
  constructor(public status: number, message: string, public field?: string, public code?: ErrorCode,
    public written = false) {
    super(message);
  }
}

export const workoutRef = (w: Workout) => w.build_id ?? String(w.n);

/** What the page does when the server says no one is signed in: set once by the app (back to the sign-in page),
 * so no screen has to. Every call still throws NotSignedIn, which screens just let go. */
let authLost: () => void = () => {};
export function setAuthLost(fn: () => void): () => void {
  authLost = fn;
  return () => { if (authLost === fn) authLost = () => {}; };
}

/** A 401 tells the app; any other refusal is an ApiError with the server's own words, where it sent some. */
async function checked(r: Response): Promise<Response> {
  if (r.status === 401) {
    authLost();
    throw new NotSignedIn("not signed in");
  }
  if (!r.ok) {
    let detail = r.statusText;
    let field: string | undefined;
    let code: ErrorCode | undefined;
    let written = false;
    try {
      const j = await r.json();
      if (typeof j?.detail === "string") { detail = j.detail; written = true; }
      if (typeof j?.field === "string") field = j.field;
      if (typeof j?.code === "string") code = j.code as ErrorCode;
    } catch {
      /* no JSON body */
    }
    throw new ApiError(r.status, detail, field, code, written);
  }
  return r;
}

/** A call to the server. An empty answer (a 201 from register, a 204) is no body, whatever its status. */
export async function call<T>(method: "GET" | "POST" | "PUT" | "DELETE", url: string, body?: unknown): Promise<T> {
  const r = await checked(await fetch(url, {
    method,
    credentials: "same-origin",
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  }));
  const text = await r.text();
  return (text.trim() === "" ? undefined : JSON.parse(text)) as T;
}

export type JobState = "queued" | "running" | "done" | "failed";

const jobResult = (id: number) =>
  call<{ id: number; state: JobState; error: string | null; code?: ErrorCode | null; result: unknown }>("GET", `/api/jobs/${id}`);

export const api = {
  me: () => call<Me>("GET", "/api/me"),
  authInfo: () => call<AuthInfo>("GET", "/api/auth"),
  signIn: (username: string, password: string) =>
    call<void>("POST", "/api/sign-in", { username, password }),
  register: (username: string, password: string) =>
    call<void>("POST", "/api/register", { username, password }),
  setPassword: (current: string | null, next: string) =>
    call<void>("POST", "/api/password", current === null ? { new: next } : { current, new: next }),
  /** Trade a Clerk session token for this site's session (where sign-in goes through Clerk). */
  session: (token: string) => call<void>("POST", "/api/session", { token }),
  /** The balance of minutes, the packs for sale and what happened lately. */
  minutes: () => call<MinutesState>("GET", "/api/minutes"),
  books: (days: number) => call<Books>("GET", `/api/admin/books?days=${days}`),
  costsRecent: (days: number) => call<CostRow[]>("GET", `/api/admin/costs/recent?days=${days}&limit=200`),
  costsCheck: (days: number) => call<CostCheck>("GET", `/api/admin/costs/check?days=${days}`),
  costWorkout: (id: number) => call<CostWorkout>("GET", `/api/admin/costs/workout/${id}`),
  /** Where to pay for a pack: its checkout page's address. Nothing is credited until the payment is. */
  checkout: (pack: string) => call<{ url: string }>("POST", "/api/minutes/checkout", { pack }),
  deviceLink: () => call<DeviceLink>("POST", "/api/device-link"),
  /** The private podcast feed's link (null while it's off); making one replaces the old link. */
  feed: () => call<{ url: string | null }>("GET", "/api/feed"),
  makeFeed: () => call<{ url: string }>("POST", "/api/feed"),
  stopFeed: () => call<void>("DELETE", "/api/feed"),
  setSky: (sky: SkyKind) => call<void>("PUT", "/api/sky", { sky }),
  setAutoRecord: (on: boolean) => call<void>("PUT", "/api/auto-record", { on }),
  computers: () => call<{ computers: Computer[] }>("GET", "/api/computers").then((r) => r.computers),
  /** Link a computer: its key, shown this once. */
  linkComputer: (name: string) => call<{ id: string; name: string; key: string }>("POST", "/api/computers", { name }),
  revokeComputer: (id: string) => call<void>("DELETE", `/api/computers/${encodeURIComponent(id)}`),
  level: () => call<LevelState>("GET", "/api/level"),
  setLevel: (level: Level) => call<void>("PUT", "/api/level", { level }),
  setMaxSets: (max_sets: number) => call<void>("PUT", "/api/level", { max_sets }),
  /** `day` is the listener's own date (YYYY-MM-DD), as the log's are. */
  setCoach: (slug: string, day: string) => call<void>("PUT", "/api/coach", { slug, day }),
  /** How loud a stock coach's sample is, `rate` times a second, a base-36 digit each; a 404 where the site has none. */
  coachLevels: (slug: string) => call<{ rate: number; levels: string }>("GET", `/api/coaches/${encodeURIComponent(slug)}/sample.levels`),
  /** `startAt` (from `withOffset`) asks for the workout at that time: the check-in now, the writing before it. */
  /** With `picks`, a workout for later that leaves nothing to ask comes back planned (`conversation`), with no job. */
  startConversation: (line: string, w: When, startAt?: string, photos?: string[], picks?: RequestPicks) =>
    call<{ id: number; job_id: number; conversation?: undefined } | { id: number; job_id: null; conversation: Conversation }>(
      "POST", "/api/conversations", { line, ...w, ...(startAt ? { start_at: startAt } : {}),
        ...(photos?.length ? { photos } : {}), ...(startAt && picks ? { picks } : {}) }),
  latestConversation: () => call<Conversation | undefined>("GET", "/api/conversations/latest"),
  conversation: (id: number) => call<Conversation>("GET", `/api/conversations/${id}`),
  /** `photos`: the kit photos the line carries, each a shrunk JPEG in base64 (lib/photos.ts). */
  sendMessage: (id: number, line: string, w: When, photos?: string[]) =>
    call<{ job_id: number }>("POST", `/api/conversations/${id}/messages`, { line, ...w, ...(photos?.length ? { photos } : {}) }),
  record: (id: number, w: When) => call<{ job_id: number }>("POST", `/api/conversations/${id}/record`, w),
  stop: (id: number) => call<{ stopping: boolean }>("POST", `/api/conversations/${id}/stop`),
  /** Schedule it: the one approval for a workout for later, up to its ceiling. */
  schedule: (id: number, w: When) => call<{ job_id: number; due: string }>("POST", `/api/conversations/${id}/schedule`, w),
  cancel: (id: number) => call<Conversation>("POST", `/api/conversations/${id}/cancel`),
  start: () => call<StartInfo>("GET", "/api/start"),
  workouts: () => call<{ workouts: Workout[] }>("GET", "/api/workouts").then((r) => r.workouts),
  workoutScript: (ref: string) =>
    call<{ script: string }>("GET", `/api/workouts/${encodeURIComponent(ref)}/script`).then((r) => r.script),
  /** Saves the feedback; the server then works out what it teaches in the background (`job_id`, read with
   * `jobResult`: its result's `summary`). A server older than 0.49.0 answers with nothing. */
  workoutFeedback: (ref: string, text: string) =>
    call<{ job_id?: number } | undefined>("POST", `/api/workouts/${encodeURIComponent(ref)}/feedback`, { text }),
  rateWorkout: (ref: string, rating: Rating | "none") =>
    call<void>("PUT", `/api/workouts/${encodeURIComponent(ref)}/rating`, { rating }),
  deleteWorkout: (ref: string) => call<void>("DELETE", `/api/workouts/${encodeURIComponent(ref)}`),
  signOut: () => call<void>("POST", "/api/sign-out"),
  deleteAccount: (password: string) => call<void>("POST", "/api/account/delete", { password }),
  /** The same for an account that signs in through Clerk: a fresh Clerk session token proves it's them. */
  deleteAccountAs: (token: string) => call<void>("POST", "/api/account/delete", { token }),
  importFolder: async (zip: Blob): Promise<{ imported: number; left_out: number }> => {
    const r = await checked(await fetch("/api/import", {
      method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/zip" }, body: zip,
    }));
    return r.json();
  },
  jobResult,
  /** How a job ended (its result too, unread). */
  job: jobResult,
};

/** A message for a person, from a failed call: the server's words, or `fallback` when it never answered. */
export function plainError(e: unknown, fallback = SAID.unreachable): string {
  // a 422 a route wrote for the listener ("Pick a time in the next 24 hours.") is said; a schema's is not
  if (e instanceof ApiError && e.status === 422) return e.written && e.message ? e.message : "Check what you typed and try again.";
  if (e instanceof ApiError) return e.message || fallback;
  return fallback;
}
