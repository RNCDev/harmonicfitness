// How loud a coach's sample is as it plays, for the Coaches page, where a name's letters rise with the voice. The
// page can't hear the sample itself (it plays from the media bucket, another origin), so the site sends what it
// measured ahead of time (GET /api/coaches/<slug>/sample.levels), asked for once per coach.
import { api } from "./api";

/** A level from 0 to 1, `rate` times a second. */
export type Levels = { rate: number; at: Float32Array };

const asked = new Map<string, Promise<Levels | null>>();

/** A coach's sample's levels; null where the site has none (a coach of the listener's own) or didn't answer, and
 * the page fills the letters plainly. */
export function sampleLevels(slug: string): Promise<Levels | null> {
  let p = asked.get(slug);
  if (!p) {
    p = api.coachLevels(slug).then(
      (r) => (r.rate > 0 ? { rate: r.rate, at: Float32Array.from([...r.levels], (d) => (parseInt(d, 36) || 0) / 35) } : null),
      () => null);
    asked.set(slug, p);
  }
  return p;
}

/** The level `t` seconds in, between its two nearest measures; 0 before the start and past the end. */
export function levelAt(l: Levels, t: number): number {
  const x = t * l.rate;
  if (x < 0) return 0;
  const i = Math.floor(x), a = l.at[i] ?? 0, b = l.at[i + 1] ?? a;
  return a + (b - a) * (x - i);
}
