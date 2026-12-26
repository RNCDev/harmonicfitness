// The first screen's request as words: the blanks' choices, how each reads in the sentence, and the sentence as
// it's sent. Pure: Starter.tsx shows it, BodyChart.tsx fills its second line, Demos.tsx reads the demos with it.
import type { StartInfo, StartKit } from "./api";
import { ahead } from "./when";
import { article, listAnd as list } from "./format";

/** The areas a listener can name, head to feet: the body chart's rows. */
export const ROWS = ["neck", "shoulder", "elbow", "wrist", "rib", "low back", "hip", "groin", "hamstring", "knee", "calf",
  "ankle", "foot"];
/** Where a new group starts: the trunk, then the legs. */
export const GROUP_START = new Set(["rib", "hamstring"]);
/** The areas with a left and a right. */
export const SIDED = new Set(["foot", "ankle", "calf", "knee", "hamstring", "hip", "groin", "rib", "shoulder", "elbow", "wrist"]);
export const MINUTES = [10, 15, 20, 25, 30, 40, 45, 60];
/** What to do, as it reads after "a 25-minute": the session goals in plain words, and the usual targets. */
export const TYPES = ["full-body workout", "strength workout", "cardio workout", "mobility session", "leg workout",
  "upper-body workout", "core workout"];
const GOAL_WORDS: Record<string, string> = { strength: "strength workout", general: "full-body workout",
  conditioning: "cardio workout", mobility: "mobility session" };
const TARGET_WORDS: Record<string, string> = { legs: "leg workout", "upper body": "upper-body workout", core: "core workout" };
const PRESET_WORDS: Record<string, string> = { "hotel-room": "in a hotel room", "hotel-gym": "in a hotel gym",
  "full-gym": "at the gym", bodyweight: "with no equipment" };

/** How much care a body part takes today: go easy, or keep off. */
export type Level = "easy" | "off";

/** The words for a kit after "a 25-minute workout": "at home", "in a hotel room", "with my travel kit". */
export function kitWords(k: StartKit): string {
  if (k.preset) return PRESET_WORDS[k.id] ?? `with ${k.label}`;
  return k.id.toLowerCase() === "home" ? "at home" : `with my ${k.label} kit`;
}

/** "left knee", "low back": a limit's area as the request says it, and as the body chart keys it (one on both sides has
 * no side). */
export const areaName = (area: string, side: string | null) =>
  `${side && side !== "both" ? side + " " : ""}${area.replace(/-/g, " ")}`;

/** The last workout's type, when it's one we offer: what the request opens on. */
export function lastType(info: StartInfo | null): string | null {
  const s = info?.last;
  if (!s) return null;
  return (s.target && TARGET_WORDS[s.target]) || GOAL_WORDS[s.goal] || null;
}

/** What the body line says, as shown and as sent. */
export function bodyWords(body: Record<string, Level>): { easy: string[]; off: string[] } {
  return { easy: Object.keys(body).filter((a) => body[a] === "easy"), off: Object.keys(body).filter((a) => body[a] === "off") };
}

/** When, as it reads after the place: ", right now" or ", at 7:00 AM", ", tomorrow at 6:30 AM". */
export function whenWords(at: Date | null, now: Date = new Date()): string {
  if (!at) return "right now";
  const said = ahead(at, now);
  return said.startsWith("tomorrow") || /^[A-Z][a-z]+day /.test(said) ? said : `at ${said}`;
}

/** Which blank a part of the request is: each opens its own list (or, for the body, the chart). */
export type SlotKey = "coach" | "minutes" | "place" | "type" | "body" | "when";

/** One piece of the request: words that stay, then (maybe) a blank the listener can change, with its name for a
 * screen reader and its tone ("off": keep off, the brick underline; "calm": no limitations). */
export type Part = { fixed: string; blank?: string; key?: SlotKey; label?: string; tone?: "off" | "calm" };

export type RequestValues = { coach: string; minutes: number; place: string; type: string; body: Record<string, Level>;
  when?: string };

/** The request's two lines, as parts: the one source of its words, for the first screen, the sign-in page's demos
 * and the sentence that's sent. */
export function requestParts(v: RequestValues): [Part[], Part[]] {
  const { easy, off } = bodyWords(v.body);
  const one: Part[] = [
    { fixed: "Hey, coach ", blank: v.coach, key: "coach", label: "Coach" },
    { fixed: `, I'd like ${article(v.minutes)} `, blank: `${v.minutes}-minute`, key: "minutes", label: "Length" },
    { fixed: " ", blank: v.type, key: "type", label: "Workout" },
    { fixed: " ", blank: v.place, key: "place", label: "Where" },
    { fixed: ", ", blank: v.when ?? "right now", key: "when", label: "When" },
    { fixed: "." },
  ];
  const two: Part[] = [];
  if (!easy.length && !off.length) {
    two.push({ fixed: "", blank: "No physical limitations", key: "body", label: "Anything bothering you", tone: "calm" });
  }
  if (easy.length) two.push({ fixed: "Go easy on my ", blank: list(easy), key: "body", label: "Go easy on" });
  if (off.length) {
    two.push({ fixed: easy.length ? ", and keep off my " : "Keep off my ", blank: list(off), key: "body", label: "Keep off",
      tone: "off" });
  }
  two.push({ fixed: " at the moment." });   // not "today": the workout may be for later
  return [one, two];
}

/** A line of parts as it reads. */
export const lineText = (line: Part[]) => line.map((p) => p.fixed + (p.blank ?? "")).join("");

/** The request as it's sent: its two lines, as they read. */
export function sentence(v: RequestValues): string {
  return requestParts(v).map(lineText).join(" ");
}

/** What the request's blanks hold, as data: sent beside the sentence for a workout at a picked time, so the server can
 * plan it at once when there's nothing to ask (server: webapp/frompage.py). Undefined while the page can't say one. */
export type RequestPicks = { coach: string; minutes: number; type: string; kit: string; preset: boolean;
  body: Record<string, Level> };
export function requestPicks(v: RequestValues, info: StartInfo | null): RequestPicks | undefined {
  const coach = info?.coaches.find((c) => c.ready && c.first === v.coach);
  const kit = info?.kits.find((k) => kitWords(k) === v.place);
  if (!coach || !kit) return undefined;
  return { coach: coach.slug, minutes: v.minutes, type: v.type, kit: kit.id, preset: kit.preset, body: v.body };
}

/** A new listener's answers to the setup's first questions, from the first screen: what to call them, their level as
 * they'd say it, and what they have at home ("" for nothing). */
export type About = { name: string; said: string; home: string };

/** The answers as they're sent, after the request: one line the agent takes in place of asking. */
export function aboutMe(a: About): string {
  const name = a.name.trim().replace(/\s+/g, " ").slice(0, 40);
  const home = a.home.trim().replace(/\s+/g, " ").replace(/[.]+$/, "").slice(0, 200);
  return `About me: ${name ? `call me ${name}` : "no name, please"}. ${a.said} `
    + `At home I have ${home ? home : "no equipment: bodyweight only"}.`;
}
