// A workout's recording on the Logs page: what's on now, the workout's shape to scrub along (a swell for each set, a
// ripple for each rest), and its exercises under it, by part. Picking one plays from there. Without a recording
// (the site keeps the newest five) the exercises alone.
import { useId, useMemo, useRef, useState, type PointerEvent } from "react";
import type { Audio, Timeline } from "../../lib/api";
import { mss } from "../../lib/format";
import { onAt, program, wave, WAVE, type Exercise, type Program as Plan } from "../../lib/program";
import { AudioPlayer, PlayButton, type AudioHandle, type PlayerState } from "../../ui/Player";
import { Button } from "../../ui/Button";
import { cx } from "../../lib/cx";
import { Note } from "../../ui/Note";

/** The exercises by part, each with a mark a set: lit once it's been played. */
function Exercises({ plan, at = 0, now, onPick }: { plan: Plan; at?: number; now?: string; onPick?: (t: number) => void }) {
  const row = (e: Exercise) => <>
    <span className="prog-name">{e.name}</span>
    <span className="prog-sets" aria-hidden="true">{e.sets.map((s) =>
      <i key={s.at} style={{ ["--done" as string]: `${Math.min(Math.max((at - s.at) / (s.end - s.at), 0), 1) * 100}%` }} />)}</span>
    {onPick && <span className="prog-at">{mss(e.sets[0].at)}</span>}
  </>;
  return (
    <div className="prog-parts">
      {plan.parts.map((p) => (
        <section key={p.name} className="prog-part" aria-label={p.name}>
          <h3 className="label">{p.name}</h3>
          <ul>
            {p.exercises.map((e) => {
              const on = now !== undefined && e.name === now && e.sets.some((s) => s.at <= at && at < s.end);
              const sets = e.sets.length > 1 ? `, ${e.sets.length} sets` : "";
              return <li key={e.name}>{onPick
                ? <Button variant="bare" className={cx("prog-move", on && "on")} aria-current={on || undefined}
                    aria-label={`${e.name}${sets}, play from ${mss(e.sets[0].at)}`} onClick={() => onPick(e.sets[0].at)}>{row(e)}</Button>
                : <span className="prog-move">{row(e)}<span className="sr">{sets}</span></span>}</li>;
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}

/** The shape with the played part in blue, the current exercise's sets brighter, and a slider over it. */
function Track({ plan, p, total, label }: { plan: Plan; p: PlayerState; total: number; label: string }) {
  const id = useId();
  const shape = useMemo(() => wave(plan), [plan]);
  const [peek, setPeek] = useState<number | null>(null);
  const x = (t: number) => (t / total) * WAVE.width;
  const now = onAt(plan, p.at);
  const same = now.step.kind === "movement" ? plan.steps.filter((s) => s.what === now.step.what) : [];
  const over = (e: PointerEvent<HTMLDivElement>) => {
    if (e.pointerType !== "mouse") return;
    const box = e.currentTarget.getBoundingClientRect();
    setPeek(Math.min(Math.max((e.clientX - box.left) / box.width, 0), 1) * total);
  };
  const where = (t: number) => ({ left: `${(t / total) * 100}%` });
  return (
    <div className="prog-track" onPointerMove={over} onPointerLeave={() => setPeek(null)}>
      <svg viewBox={`0 0 ${WAVE.width} ${WAVE.height}`} preserveAspectRatio="none" aria-hidden="true">
        <clipPath id={id}><path d={shape} /></clipPath>
        <g clipPath={`url(#${id})`}>
          <rect className="prog-ahead" width={WAVE.width} height={WAVE.height} />
          {same.map((s) => <rect key={s.at} className="prog-same" x={x(s.at)} width={x(s.end) - x(s.at)} height={WAVE.height} />)}
          <rect className="prog-played" width={x(p.at)} height={WAVE.height} />
        </g>
      </svg>
      <span className="prog-head" style={where(p.at)} />
      {peek !== null && <span className={cx("prog-peek", peek > total * 0.8 && "end")} style={where(peek)} aria-hidden="true">
        <span>{onAt(plan, peek).name} <b>{mss(peek)}</b></span></span>}
      <input type="range" min={0} max={Math.floor(total)} step={1} value={Math.floor(p.at)} aria-label={`${label}, position`}
        aria-valuetext={`${mss(p.at)} of ${mss(total)}, ${now.name}`} onChange={(e) => p.seek(Number(e.target.value))} />
    </div>
  );
}

export function Program({ timeline, audio }: { timeline: Timeline; audio?: Audio }) {
  const player = useRef<AudioHandle>(null);
  const plan = useMemo(() => program(timeline), [timeline]);
  if (!audio) return <Exercises plan={plan} />;
  return (
    <AudioPlayer ref={player} className="prog" src={`/api/media/${encodeURIComponent(audio.id)}`} label={audio.name} preload="none">
      {(p) => {
        const total = p.length || plan.seconds;
        const now = onAt(plan, p.at);
        return <>
          <div className="prog-top">
            <PlayButton playing={p.playing} onClick={p.toggle} label={audio.name} large />
            <div className="prog-now">
              <p className="head">{now.name}</p>
              <Note tone="muted">{now.note}</Note>
            </div>
            <p className="prog-time"><b>{mss(p.at)}</b> / {mss(total)}</p>
          </div>
          <Track plan={plan} p={p} total={total} label={audio.name} />
          <Exercises plan={plan} at={p.at} now={now.step.what} onPick={(t) => player.current?.play(t)} />
        </>;
      }}
    </AudioPlayer>
  );
}
