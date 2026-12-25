// A workout as its recording runs: each exercise's sets on the clock, grouped by part, what's on at a moment, and the
// shape the Logs page draws it in. Read from the engine's timeline (tools/timeline.py).
import type { Timeline } from "./api";

type Step = Timeline["steps"][number] & { end: number };
export type Exercise = { name: string; sets: Step[] };
export type Part = { name: string; at: number; exercises: Exercise[] };
export type Program = { steps: Step[]; parts: Part[]; seconds: number };

const PART_NAMES = { "warm-up": "Warm-up", work: "Main work", "cool-down": "Cool-down" } as const;

export function program(t: Timeline): Program {
  const steps = t.steps.map((s, i) => ({ ...s, end: t.steps[i + 1]?.at ?? t.seconds }));
  const parts = (["warm-up", "work", "cool-down"] as const).flatMap((id) => {
    const own = steps.filter((s) => s.part === id && s.kind === "movement");
    if (!own.length) return [];
    const names = [...new Set(own.map((s) => s.what!))];
    return [{ name: PART_NAMES[id], at: own[0].at,
      exercises: names.map((name) => ({ name, sets: own.filter((s) => s.what === name) })) }];
  });
  return { steps, parts, seconds: t.seconds };
}

/** What's on at `t` seconds: its step, its words, and the line under them. */
export function onAt(p: Program, t: number): { step: Step; name: string; note: string } {
  const i = Math.max(p.steps.filter((s) => s.at <= t).length - 1, 0);
  const step = p.steps[i];
  if (step.kind === "movement") {
    const part = p.parts.find((x) => x.exercises.some((e) => e.sets.includes(step)))!;
    const sets = part.exercises.find((e) => e.sets.includes(step))!.sets;
    return { step, name: step.what!, note: sets.length > 1 ? `${part.name}, set ${sets.indexOf(step) + 1} of ${sets.length}` : part.name };
  }
  const next = p.steps.slice(i + 1).find((s) => s.kind === "movement");
  const name = step.kind === "rest" ? "Rest" : i === 0 ? "Welcome" : next ? "Getting set" : "Close";
  return { step, name, note: next ? `Next: ${next.what}` : "The last words" };
}

export const WAVE = { width: 1200, height: 100 };

/** The workout's shape as one closed path, WAVE in size: a tall swell for each set, lower in the warm-up and the
 * cool-down, and a ripple for the rests and the talk. It's drawn from the plan, not the sound. */
export function wave(p: Program): string {
  const top: string[] = [], bottom: string[] = [];
  const mid = WAVE.height / 2;
  let i = 0;
  for (let x = 0; x <= WAVE.width; x += 2) {
    const t = (x / WAVE.width) * p.seconds;
    while (i < p.steps.length - 1 && p.steps[i].end <= t) i++;
    const s = p.steps[i];
    const along = Math.min(Math.max((t - s.at) / Math.max(s.end - s.at, 1), 0), 1);
    const crest = s.kind !== "movement" ? 0.13 : s.part === "work" ? 1 : 0.62;
    const swell = s.kind === "movement" ? 0.2 + 0.8 * Math.sin(Math.PI * along) ** 0.55 : 1;
    const ripple = 0.8 + 0.13 * Math.sin(x * 0.37) + 0.07 * Math.sin(x * 0.91 + 1);
    const h = mid * crest * swell * ripple;
    top.push(`${x} ${(mid - h).toFixed(1)}`);
    bottom.push(`${x} ${(mid + h).toFixed(1)}`);
  }
  return `M${top.join("L")}L${bottom.reverse().join("L")}Z`;
}
