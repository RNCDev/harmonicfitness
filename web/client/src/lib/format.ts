// How the app writes numbers, lists, prices, dates and times: one copy of each, shared by every page. Nothing
// outside this file calls toLocale…() (layers.test.ts).

/** Seconds as "m:ss" ("0:00" for anything not a finite number). */
export function mss(s: number): string {
  return Number.isFinite(s) ? `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}` : "0:00";
}

/** "m:ss" as seconds. */
export function seconds(at: string): number {
  const [m, s] = at.split(":").map(Number);
  return m * 60 + s;
}

/** "a", "a and b", "a, b and c". */
export function listAnd(xs: string[]): string {
  return xs.length < 3 ? xs.join(" and ") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
}

/** "a" or "an" before a number of minutes: an 8-minute, an 11-minute, an 18-minute. */
export function article(minutes: number): string {
  const s = String(minutes);
  return s.startsWith("8") || s === "11" || s === "18" ? "an" : "a";
}

/** A set price, from its cents: "$5", or "$4.50" when it isn't whole dollars. */
export function price(cents: number): string {
  return cents % 100 === 0 ? `$${cents / 100}` : `$${(cents / 100).toFixed(2)}`;
}

/** A count, in the browser's way of grouping digits: "12,400". */
export const count = (n: number) => n.toLocaleString();

const valid = (iso: string | null | undefined): Date | null => {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
};

/** "Fri 7:00 PM": until when a recording is kept. Empty when the time can't be read. */
export function keptUntil(iso: string): string {
  const d = valid(iso);
  return d ? d.toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" }) : "";
}

/** Whether the site still keeps a recording: not marked gone, and not past its time (none for a workout's). */
export const stillKept = (a: { gone?: boolean; expires_at: string | null }) =>
  !a.gone && !(a.expires_at !== null && new Date(a.expires_at).getTime() <= Date.now());

/** "7:00 AM" in the browser's own way of writing a time. */
export function timeOfDay(d: Date): string {
  return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

/** "today at 7:00 PM", or "Mon 30 Nov" for another day: when something last happened. Empty when it can't be read. */
export function lastAt(iso: string | null | undefined): string {
  const d = valid(iso);
  if (!d) return "";
  return d.toDateString() === new Date().toDateString() ? `today at ${timeOfDay(d)}`
    : d.toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
}

/** "7:00 PM" from a time the server sent. Empty when it can't be read. */
export function clockAt(iso: string | null | undefined): string {
  const d = valid(iso);
  return d ? timeOfDay(d) : "";
}

/** "Fri 30 Oct 2026" from "2026-10-30", read as the listener's own date. */
export function longDate(day: string): string {
  const [y, m, d] = day.split("-").map(Number);
  if (!y || !m || !d) return day;
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short",
    year: "numeric" });
}

/** "Sun, Nov 8" from "2026-11-08", with the year only when it isn't this one: a line in a list (Logs). */
export function rowDate(day: string, today: Date = new Date()): string {
  const [y, m, d] = day.split("-").map(Number);
  if (!y || !m || !d) return day;
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short",
    ...(y === today.getFullYear() ? {} : { year: "numeric" }) });
}

/** "Thursday night": the day and its part, for the line above the request. In English on purpose: the words
 * around it ("night", the request itself) are English, so the weekday is too. */
export function dayPart(d: Date): string {
  const h = d.getHours();
  const part = h < 5 ? "night" : h < 12 ? "morning" : h < 17 ? "afternoon" : h < 21 ? "evening" : "night";
  return `${d.toLocaleDateString("en-US", { weekday: "long" })} ${part}`;
}

/** "Nov 7": the day a thing happened (an ISO time, or a Date). Empty when it can't be read. */
export function shortDay(when: string | Date | null | undefined): string {
  const d = when instanceof Date ? (Number.isNaN(when.getTime()) ? null : when) : valid(when);
  return d ? d.toLocaleDateString([], { month: "short", day: "numeric" }) : "";
}

/** The Admin page's money: dollars to the cent with thousands ("$1,234.56", "-$3.20"); `fine` gives an amount under
 * a dollar a tenth of a cent ("$0.083"); "Not tracked" where a cost isn't known. */
export function usd(n: number | null | undefined, fine = false): string {
  if (n === null || n === undefined) return "Not tracked";
  const a = Math.abs(n);
  const digits = fine && a > 0 && a < 1 ? 3 : 2;
  return `${n < 0 ? "-" : ""}$${a.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

/** A share as a percent to a tenth ("12.5%"), or a dash where there's none. */
export const pct = (n: number | null | undefined) => (n === null || n === undefined ? "\u2014" : `${Math.round(n * 1000) / 10}%`);

/** Dollars under one as cents, to a tenth ("14.3¢"); a dollar or more as dollars (the Admin page's books). */
export const cents = (v: number) => (Math.abs(v) < 1 ? `${(v * 100).toFixed(1)}¢` : usd(v));

/** A UTC time to the minute: "2026-12-17 14:02". */
export const utcMinute = (iso: string) => new Date(iso).toISOString().slice(0, 16).replace("T", " ");
