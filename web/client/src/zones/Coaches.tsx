// The Coaches page (beside Logs): an audition. Every coach that can speak is a name in the display face, as large as
// the page is wide: a line of names, then another (the listener's own first, then the women's voices, then the men's;
// no labels, the ear tells), each A to Z, hollow until it's heard. A tap plays that coach's sample (a ready-made
// coach's, or the one kept when a coach was made, one sample at a time, ui/Player.tsx) and the name's letters fill
// as high as the voice is loud, each a moment after the one before it, with a line under the name for how far along
// it is; the coach coaching you is the name filled in. Under the lines: who you're hearing and how they talk, their
// sample, and the button that makes them your coach; who makes the voices is a line at the foot. Nothing moves when
// a coach is heard or chosen. The page's one colour, a soft blue, marks what plays and who is coaching you.
import { useEffect, useLayoutEffect, useRef, useState, type Ref, type RefObject } from "react";
import type { StartCoach } from "../lib/api";
import { cx } from "../lib/cx";
import { prefersReducedMotion } from "../lib/motion";
import { useStart } from "../lib/start";
import { levelAt, sampleLevels, type Levels } from "../lib/voiceLevels";
import { Button } from "../ui/Button";
import { Empty, Loadable, Notice } from "../ui/Notice";
import { PageHeader } from "../ui/PageHeader";
import { AudioPlayer, type AudioHandle } from "../ui/Player";
import { Note } from "../ui/Note";

/** Each letter follows the voice this many seconds after the one before it, so a name ripples; and a letter of the
 * name that plays is never quite empty. */
const LAG = 0.06;
const FLOOR = 0.05;

/** One coach's name, a letter at a time (each fills on its own), with the line that shows how far their sample
 * is and a mark on the one coaching you (or one of your own). A tap plays their sample. */
function Name({ c, picked, onPick, at }: { c: StartCoach; picked: boolean; onPick: () => void; at?: Ref<HTMLButtonElement> }) {
  const active = c.current && c.ready;
  return (
    <li>
      <Button ref={at} variant="bare" className={cx("cg-nm", active && "cur")} pressed={picked}
        aria-label={`Hear Coach ${c.first}`} onClick={onPick}>
        <span className="cg-word" aria-hidden="true">
          {[...c.first].map((l, i) => <span key={i} className="cg-ch">{l === " " ? "\u00a0" : l}</span>)}
        </span>
        <span className="cg-bar" aria-hidden="true"><b /></span>
        {active ? <span className="cg-mark" title="Your coach">{"\u2713"} Your coach</span>
          : c.own && <span className="cg-mark">Yours</span>}
      </Button>
    </li>
  );
}

/** Under the lines: the coach you're hearing and how they talk, their sample, and the one thing to do next. */
function Stage({ c, player, onCoach, onPlaying }: { c: StartCoach; player: Ref<AudioHandle>;
  onCoach?: (slug: string) => void; onPlaying: (on: boolean) => void }) {
  const active = c.current && c.ready;
  const tone = c.tone || c.description;
  return (
    <section className="cg-stage" aria-label={`Coach ${c.first}, on stage`}>
      <p className="cg-about"><b>{c.first}.</b>{tone ? ` ${tone}` : ""}</p>
      <div className="cg-play">
        {c.sample
          ? <AudioPlayer ref={player} large src={`/api/coaches/${encodeURIComponent(c.slug)}/sample.mp3`}
              label={`Coach ${c.first}'s sample`} onPlaying={onPlaying} />
          : <Note size="sm" tone="muted">No sample yet</Note>}
      </div>
      <div className="cg-act">
        {active ? <p className="cg-now">{"\u2713"} Coaching you now</p>
          : c.ready && onCoach && <Button variant="primary" onClick={() => onCoach(c.slug)}>{`Make ${c.first} my coach`}</Button>}
      </div>
    </section>
  );
}

/** Who makes the voices, for the page's foot: "Voices by Qwen-Audio 3.1 TTS Flash" for the site's coaches, or
 *  "Voices by X, through Y" when a service names who powers it. */
function credit(list: StartCoach[]): string | null {
  const c = list[0];
  if (!c || list.some((x) => x.service !== c.service || x.powered_by !== c.powered_by)) return null;
  return c.powered_by ? `Voices by ${c.powered_by}, through ${c.service_name}` : `Voices by ${c.service_name}`;
}

/** The lines of names: the listener's own, the women's voices, the men's, then any whose voice isn't known as
 * either; each A to Z, so a name never moves. */
function inLines(listed: StartCoach[]): StartCoach[][] {
  const stock = listed.filter((c) => !c.own);
  return [listed.filter((c) => c.own), stock.filter((c) => c.gender === "f"), stock.filter((c) => c.gender === "m"),
    stock.filter((c) => !c.gender)]
    .filter((line) => line.length).map((line) => line.sort((a, b) => a.first.localeCompare(b.first)));
}

/** One size for every name, set so the longest line spans the page: that line's width in ems goes to the
 * stylesheet as --k (coaches.css divides the page's width by it), measured again once the display face has loaded.
 * A width in ems holds at any size, so a window resized needs no new measure. */
function useFit(box: RefObject<HTMLDivElement | null>, names: string) {
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    const fit = () => {
      let k = 0;
      for (const line of el.querySelectorAll<HTMLElement>(".cg-line")) {
        const style = getComputedStyle(line), em = parseFloat(style.fontSize), gap = parseFloat(style.columnGap) || 0;
        const items = [...line.children];
        const wide = items.reduce((w, li) => w + li.getBoundingClientRect().width, 0);
        if (em > 0 && wide > 0) k = Math.max(k, (wide + gap * (items.length - 1) + 2) / em);
      }
      if (k) el.style.setProperty("--k", k.toFixed(3));
    };
    fit();
    void (document as { fonts?: FontFaceSet }).fonts?.ready.then(fit);
  }, [box, names]);
}

function CoachGallery({ coaches, onCoach }: { coaches: StartCoach[]; onCoach?: (slug: string) => void }) {
  const listed = coaches.filter((c) => c.ready);
  const lines = inLines(listed);

  const [picked, setPicked] = useState<string | null>(null);
  const [heard, setPlaying] = useState(false);
  const current = listed.find((c) => c.current);
  const onStage = listed.find((c) => c.slug === picked) ?? current ?? lines[0]?.[0];
  const playing = heard && !!onStage?.sample;   // a coach with no sample has no player to say it stopped
  const slug = onStage?.slug;
  const player = useRef<AudioHandle>(null);
  const playNext = useRef(false);
  // a tap plays the coach it put on the stage, once the stage's player holds their sample
  useEffect(() => {
    if (!playNext.current) return;
    playNext.current = false;
    player.current?.play();
  }, [picked]);
  const pick = (to: string) => {
    if (to === slug) {   // the name that's on: its sample pauses, or carries on
      if (playing) player.current?.pause(); else player.current?.play();
      return;
    }
    playNext.current = true;
    setPicked(to);
  };

  const box = useRef<HTMLDivElement>(null);
  useFit(box, lines.map((line) => line.map((c) => c.first).join(" ")).join("/"));

  // the name on stage moves with its sample: every frame while it plays, each letter fills to the voice's level and
  // the line under the name grows; paused, the letters stand full. Drawn straight onto the letters, never through
  // React's state. With less motion asked for, or no levels for this sample, the letters stay full and only the
  // line moves.
  const name = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const el = name.current;
    if (!el || !slug) return;
    const letters = [...el.querySelectorAll<HTMLElement>(".cg-ch")];
    const bar = el.querySelector<HTMLElement>(".cg-bar");
    // the name that was on stage before keeps no line
    for (const other of box.current?.querySelectorAll<HTMLElement>(".cg-bar") ?? []) if (other !== bar) other.style.removeProperty("--done");
    const still = prefersReducedMotion();
    let levels: Levels | null = null;
    let frame = 0;
    void sampleLevels(slug).then((l) => { levels = l; });
    const draw = () => {
      const t = player.current?.at() ?? 0;
      const length = player.current?.length() || (levels ? levels.at.length / levels.rate : 0);
      const done = length && (playing || t < length - 0.05) ? Math.min(1, t / length) : 0;   // heard to its end: back at the start
      bar?.style.setProperty("--done", `${(done * 100).toFixed(2)}%`);
      for (const [i, letter] of letters.entries()) {
        if (playing && levels && !still) letter.style.setProperty("--lv", (FLOOR + (1 - FLOOR) * levelAt(levels, t - i * LAG)).toFixed(3));
        else letter.style.removeProperty("--lv");
      }
      if (playing) frame = requestAnimationFrame(draw);
    };
    draw();
    return () => {
      cancelAnimationFrame(frame);
      for (const letter of letters) letter.style.removeProperty("--lv");
    };
  }, [slug, playing]);

  if (!onStage) return <Empty>No coach can speak here just now. Try again in a little while.</Empty>;
  const foot = credit(listed);
  return (
    <div className="cg">
      <div ref={box} className={cx("cg-lines", playing && "playing")}>
        {lines.map((line) => (
          <ul key={line[0].slug} className="cg-line">
            {line.map((c) => <Name key={c.slug} c={c} picked={c.slug === slug} at={c.slug === slug ? name : undefined}
              onPick={() => pick(c.slug)} />)}
          </ul>
        ))}
      </div>
      <Stage c={onStage} player={player} onCoach={onCoach} onPlaying={setPlaying} />
      {foot && <Note size="sm" tone="muted">{foot}</Note>}
    </div>
  );
}

/** The page itself: a heading, a line on what to do, and the audition. The coaches, choosing one and why that didn't
 * hold come from the signed-in page (lib/start.ts), as the first screen's request reads them. */
export function CoachesPage({ onClose }: { onClose: () => void }) {
  const { info, onCoach, coachError: error, loadError, onRetry } = useStart();
  // a list only once it came without an error, so a failed load is never shown as "no coaches"
  const coaches = info && !loadError ? info.coaches : null;
  return (
    <section className="page wide" aria-labelledby="coaches-title">
      <PageHeader id="coaches-title" title="Coaches" onClose={onClose}>
        <Note tone="muted">Tap a name to hear that coach, then make the one you like your coach.</Note>
      </PageHeader>
      <Notice tone="error">{error}</Notice>
      <Loadable value={coaches} error={loadError} onRetry={onRetry} what="the coaches">
        {(list) => <CoachGallery coaches={list} onCoach={onCoach} />}
      </Loadable>
    </section>
  );
}
