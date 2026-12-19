// The listener's program: their level, picked by the sentence that fits them, as three cards side by side (it sets
// the movements, the doses and how much the coach explains; novice until one is chosen, as the planning assumes);
// and the most sets of any one movement, as three more cards (fewer sets, more movements). Each chosen at once, then
// saved; put back if refused.
import { useId } from "react";
import { api, ApiError, NotSignedIn, type Level, type LevelState } from "../../lib/api";
import { SETS_SAID } from "../../lib/levels";
import { SAID } from "../../lib/messages";
import { useOptimistic } from "../../lib/useAction";
import { useResource } from "../../lib/useResource";
import { Button } from "../../ui/Button";
import { LevelCards } from "../../ui/LevelCards";
import { Loadable, Notice } from "../../ui/Notice";
import { Section } from "../../ui/Section";

/** A clash says what happened in the server's words; anything else in ours. */
function saving(e: unknown): unknown {
  return e instanceof NotSignedIn || (e instanceof ApiError && e.status === 409) ? e : new Error("not saved");
}

export function LevelBox() {
  const res = useResource(api.level, SAID.level);
  const state = res.data;
  const setState = (s: LevelState | null) => res.set(() => s);
  const [apply, error] = useOptimistic<LevelState>(SAID.levelNotSaved);
  const [applySets, setsError] = useOptimistic<LevelState>(SAID.setsNotSaved);
  const levelHead = useId();
  const setsHead = useId();

  async function choose(level: Level) {
    if (!state || level === state.level) return;
    await apply(state, { ...state, level, set: true }, setState, async () => {
      try {
        await api.setLevel(level);
      } catch (e) {
        throw saving(e);
      }
    });
  }

  async function chooseSets(n: number) {
    if (!state || n === state.max_sets) return;
    await applySets(state, { ...state, max_sets: n }, setState, async () => {
      try {
        await api.setMaxSets(n);
      } catch (e) {
        throw saving(e);
      }
    });
  }

  return (
    <Section id="cx-level" title="Your program">
      <Loadable value={state} error={res.error} onRetry={res.reload} what="your program" room={300}>
        {(s) => (
          <>
            <h4 className="cx-sub" id={levelHead}>Your level</h4>
            <LevelCards choices={s.choices} value={s.level} onChoose={(l) => void choose(l)} labelledBy={levelHead} />
            <Notice tone="error">{error}</Notice>
            <p className="cx-s">
              {!s.set
                ? "Not chosen yet, so workouts are planned for someone new. Pick the one that fits."
                : "Setting your level adjusts your trainer's guidance."}
            </p>
            <h4 className="cx-sub" id={setsHead}>Sets of each movement</h4>
            <div className="level-opts" role="radiogroup" aria-labelledby={setsHead}>
              {Array.from({ length: s.most_sets }, (_, i) => i + 1).map((n) => (
                <Button key={n} variant="bare" className="level-card" role="radio" aria-checked={s.max_sets === n}
                  onClick={() => void chooseSets(n)}>
                  <span className="level-name">{SETS_SAID[n]?.name ?? String(n)}</span>
                  <span className="level-said">{SETS_SAID[n]?.said ?? ""}</span>
                </Button>
              ))}
            </div>
            <Notice tone="error">{setsError}</Notice>
            <p className="cx-s">The most times one movement comes back in a session. Fewer means more different movements.</p>
          </>
        )}
      </Loadable>
    </Section>
  );
}
