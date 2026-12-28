// The first screen: a request with blanks, filled in from what the app knows about the listener. Tap a blank for
// its choices (a list under it, ui/Popover.tsx); the new words roll in like a scoreboard (ui/Flap.tsx). The second
// line says what to go easy on, picked from the body chart (BodyChart.tsx). "Plan my workout" sends the request
// (lib/request.ts) as the first message; its answers stand in for the check-in. Under them, a section of its
// own, sits the chat's box to write in (`ask`), the other way to ask; then the other asks, a sentence or two, each a
// few words that send. A new listener (no level yet) also
// answers the setup's first questions here, in one go (AboutYou), so the chat asks none of them, and their first
// workout records as soon as it's written: the form says where the script goes and that its length is taken from
// their minutes.
import { Fragment, useReducer, useRef, useState, type ReactNode } from "react";
import type { Level as Experience } from "../lib/api";
import { dayPart } from "../lib/format";
import { LEVEL_SAID, LEVELS } from "../lib/levels";
import { aboutMe, areaName, kitWords, MINUTES, requestParts, requestPicks, sentence, lastType, TYPES, whenWords, type About,
  type Level, type RequestPicks, type SlotKey } from "../lib/request";
import { privacyNote } from "../lib/site";
import { useStart } from "../lib/start";
import { Quiet, useAction } from "../lib/useAction";
import { ahead, LATER_THAN_MS, slots, withOffset } from "../lib/when";
import { Button } from "../ui/Button";
import { Field } from "../ui/Field";
import { Flap } from "../ui/Flap";
import { Icon } from "../ui/icons";
import { LevelCards } from "../ui/LevelCards";
import { Failed, Notice } from "../ui/Notice";
import { Popover } from "../ui/Popover";
import { RequestLine } from "../ui/RequestLine";
import { BodyChart } from "./BodyChart";
import { ReadyWorkouts } from "./Ready";
import { Note } from "../ui/Note";

/** Each blank's list, as a screen reader names it. */
const LIST_NAMES: Record<SlotKey, string> = { coach: "Coach", minutes: "Length", place: "Where", type: "Workout", when: "When",
  body: "Anything bothering you at the moment?" };

function Slot({ k, label, text, open, onOpen, tone }: { k: SlotKey; label: string; text: string; open: boolean;
  onOpen: (k: SlotKey, el: HTMLButtonElement) => void; tone?: "off" | "calm" }) {
  return (
    <button type="button" className={`slot${tone ? " " + tone : ""}`} data-k={k} aria-haspopup={k === "body" ? "dialog" : "listbox"}
      aria-expanded={open} aria-label={`${label}: ${text}`} onClick={(e) => onOpen(k, e.currentTarget)}>
      <Flap text={text} />
      <Icon name="chevron-down" size="xs" className="car" />
    </button>
  );
}

/** What the listener picked in the request's blanks (a blank not touched is left out). */
type Picks = { coach: string; minutes: number; place: string; type: string; body: Record<string, Level>; when: Date | null };
type Pick = { [K in keyof Picks]: { key: K; value: Picks[K] } }[keyof Picks];

/** The other asks, as they read in "Something changed? Tell <coach> about ...": each sends its line at once. */
const OTHER: { label: string; line: string }[] = [
  { label: "an injury or pain", line: "I'd like to update an injury." },
  { label: "your equipment", line: "I'd like to change my equipment." },
  { label: "what you're into", line: "I'd like to update my interests." },
];
const FINISH = "Finish setting me up.";

/** A new listener's answers to the setup's first questions: what to call them, their level, what's at home. */
function AboutYou({ name, level, home, service, onName, onLevel, onHome }: {
  name: string; level: Experience; home: string; service?: string;
  onName: (v: string) => void; onLevel: (v: Experience) => void; onHome: (v: string) => void;
}) {
  return (
    <fieldset className="about">
      <legend className="label">First, about you</legend>
      <Field id="about-name" label="What should your coach call you?" hint="Leave it empty for no name.">
        <input className="input" type="text" autoComplete="given-name" maxLength={40} value={name}
          onChange={(e) => onName(e.target.value)} />
      </Field>
      <p className="label" id="about-level">Which sounds like you?</p>
      <LevelCards choices={LEVELS.map((l) => ({ level: l, said: LEVEL_SAID[l] }))} value={level} onChoose={onLevel}
        labelledBy="about-level" />
      <Field id="about-home" label="What do you have at home to train with?"
        hint="Dumbbells, bands, a bench… Leave it empty for none: your workouts use bodyweight until you say.">
        <input className="input" type="text" maxLength={200} value={home} onChange={(e) => onHome(e.target.value)} />
      </Field>
      <Note size="sm" tone="muted">
        Your first workout records as soon as it's written, and takes its length in minutes from your balance.
        {service ? " " + privacyNote(service) : ""}</Note>
    </fieldset>
  );
}

/** What the request is filled in with comes from the signed-in page (lib/start.ts). */
type Props = {
  /** Sends a line as the first message, with the request's blanks as data when it's for a picked time; false when it was
   * refused. */
  onStart: (line: string, startAt?: string, picks?: RequestPicks) => Promise<boolean> | void;
  /** The box to write in (the chat's own), shown under the request and its button: the other way to ask. */
  ask?: ReactNode;
};

export function Starter({ onStart, ask: box }: Props) {
  const { info, onCoach, coachError, loadError, onRetry } = useStart();
  const ready = (info?.coaches ?? []).filter((c) => c.ready);
  const kits = info?.kits ?? [];
  const floor: Record<string, Level> = {};
  for (const l of info?.limits ?? []) floor[areaName(l.area, l.side)] = l.level === "off-limits" ? "off" : "easy";

  // what the listener picked in the blanks; a blank they haven't touched says what the app knows
  const [picks, pick] = useReducer((s: Partial<Picks>, a: Pick) => ({ ...s, [a.key]: a.value }), {});
  /** A time picked for the workout (null: right now). */
  const at = picks.when ?? null;
  // a new listener's answers to the setup's first questions (AboutYou)
  const [aboutName, setAboutName] = useState("");
  const [aboutLevel, setAboutLevel] = useState<Experience>("novice");
  const [aboutHome, setAboutHome] = useState("");
  const isNew = info?.new === true;
  const [open, setOpen] = useState<SlotKey | null>(null);
  const wrap = useRef<HTMLElement>(null);
  const anchor = useRef<HTMLButtonElement | null>(null);

  // What the app knows, until the listener changes it.
  const cur = info?.coaches.find((c) => c.current && c.ready) ?? ready[0];
  const v = {
    coach: picks.coach ?? cur?.first ?? (info ? "Coach" : "…"),
    minutes: picks.minutes ?? info?.minutes ?? 25,
    place: picks.place ?? (kits[0] ? kitWords(kits[0]) : "at home"),
    type: picks.type ?? lastType(info) ?? "full-body workout",
    body: picks.body ?? floor,
    when: whenWords(at),
  };

  const close = (refocus = true) => {
    setOpen(null);
    if (refocus) anchor.current?.focus();
  };

  function openSlot(k: SlotKey, el: HTMLButtonElement) {
    if (open === k) return close();
    anchor.current = el;
    setOpen(k);
  }

  // the open blank's list: each option's words, whether it's the one now, and choosing it
  let options: { label: string; on: boolean; choose: () => void }[] = [];
  if (open === "coach") options = ready.map((c) => ({ label: c.first, on: c.first === v.coach,
    choose: () => (onCoach ? onCoach(c.slug) : pick({ key: "coach", value: c.first })) }));
  if (open === "minutes") options = [...new Set([...MINUTES, v.minutes])].sort((a, b) => a - b)
    .map((m) => ({ label: `${m} minutes`, on: m === v.minutes, choose: () => pick({ key: "minutes", value: m }) }));
  if (open === "place") options = kits.map((k) => kitWords(k))
    .map((w) => ({ label: w, on: w === v.place, choose: () => pick({ key: "place", value: w }) }));
  if (open === "type") options = [...new Set([...TYPES, v.type])]
    .map((t) => ({ label: t, on: t === v.type, choose: () => pick({ key: "type", value: t }) }));
  if (open === "when") options = [{ label: "right now", on: !at, choose: () => pick({ key: "when", value: null }) },
    ...slots().map((d) => ({ label: ahead(d), on: !!at && at.getTime() === d.getTime(),
      choose: () => pick({ key: "when", value: d }) }))];


  // busy until the chat takes over; a refused start gives the button back
  const begin = useAction(async () => {
    // a time already passed while the page sat open is a workout now
    const later = at && at.getTime() > Date.now() + LATER_THAN_MS ? at : null;
    const about: About = { name: aboutName, said: LEVEL_SAID[aboutLevel], home: aboutHome };
    const line = sentence({ ...v, when: whenWords(later) }) + (isNew ? " " + aboutMe(about) : "");
    const sent = later ? onStart(line, withOffset(later), requestPicks(v, info)) : onStart(line, undefined);
    if ((await sent) === false) throw new Quiet();
  }, { hold: true });

  // the other asks: busy from the tap until the chat takes over; a refusal gives them back
  const [asked, setAsked] = useState<string | null>(null);
  const ask = useAction(async (line: string) => {
    if ((await onStart(line)) === false) throw new Quiet();
  }, { hold: true });

  /** One of the other asks: words in a sentence that send their line when pressed. */
  const other = (label: string, line: string, lead = false) => (
    <Button variant="bare" className={`else-a${lead ? " lead" : ""}`} busy={ask.busy && asked === line}
      disabled={ask.busy && asked !== line}
      onClick={() => { setAsked(line); void ask.run(line); }}>{label}</Button>
  );

  const shownCoach = ready.find((c) => c.first === v.coach);

  // no coach can speak: choose one, unless the answer never came, which says so with Try again instead
  if (ready.length === 0 && info && !loadError) {
    // nothing the listener can do about it: the site's coaches are away
    return (
      <section className="starter" aria-label="Plan a workout">
        <p className="label eyebrow">Not just now</p>
        <p className="mad">No coach can speak right now.</p>
        <Note tone="muted" className="step-note">That's on our side, and nothing of yours is lost. Try again in a little while.</Note>
        <div className="start-row">
          {onRetry && <Button variant="primary" size="lg" onClick={onRetry}>Try again</Button>}
        </div>
        {box && <div className="start-ask">{box}</div>}
      </section>
    );
  }
  return (
    <section className="starter" ref={wrap} aria-label="Plan a workout" aria-busy={!info}>
      {isNew && <AboutYou name={aboutName} level={aboutLevel} home={aboutHome} service={shownCoach?.service}
        onName={setAboutName} onLevel={setAboutLevel} onHome={setAboutHome} />}
      <p className="label eyebrow">{dayPart(new Date())}{shownCoach && <> · Coach {shownCoach.first}, <span className="eyebrow-by">voiced by {shownCoach.service_url
        ? <a className="eyebrow-a" href={shownCoach.service_url} target="_blank" rel="noopener noreferrer">{shownCoach.service_name}</a>
        : shownCoach.service_name}</span></>}</p>
      <RequestLine parts={requestParts(v)} className="mad" blank={(p) => (
        <Slot k={p.key!} label={p.label!} text={p.blank!} open={open === p.key} onOpen={openSlot} tone={p.tone} />
      )} />
      <div className="start-row">
        <Button variant="primary" size="lg" onClick={() => void begin.run()} busy={begin.busy} busyLabel="Planning…"
          disabled={ready.length === 0}>{at ? "Plan it for later" : "Plan my workout"}</Button>
      </div>
      {loadError && <Failed error={loadError} onRetry={onRetry} />}
      <Notice tone="error">{coachError}</Notice>
      {box && <div className="start-ask">{box}</div>}
      <nav className="else" aria-label="Other things you can do">
        {/* setup not finished: its line leads, a little brighter than the rest */}
        {info?.setup_quick && <p className="else-p lead">You've done the quick setup. {other("Finish setting me up", FINISH, true)} for
          workouts that fit you better.</p>}
        <p className="else-p">Something changed? Tell {shownCoach?.first ?? "your coach"} about {OTHER.map((o, i) => (
          <Fragment key={o.line}>{i === 0 ? "" : i === OTHER.length - 1 ? " or " : ", "}{other(o.label, o.line)}</Fragment>
        ))}.</p>
      </nav>
      {isNew && <ReadyWorkouts />}
      {open && open !== "body" && (
        <Popover kind="listbox" anchor={anchor.current} host={wrap} onClose={close} label={LIST_NAMES[open]}>
          {options.map((o) => (
            <button key={o.label} type="button" role="option" aria-selected={o.on} className={`opt${o.on ? " on" : ""}`}
              onClick={() => { o.choose(); close(); }}>{o.label}</button>
          ))}
        </Popover>
      )}
      {open === "body" && (
        <Popover kind="dialog" anchor={anchor.current} host={wrap} onClose={close} label={LIST_NAMES.body}>
          <BodyChart marks={v.body} floor={floor} onChange={(b) => pick({ key: "body", value: b })} onDone={() => close()} />
        </Popover>
      )}
    </section>
  );
}
