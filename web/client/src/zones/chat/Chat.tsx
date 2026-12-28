// The chat: the lines so far (the coach's as Markdown), what the coach is doing while a turn runs,
// and the box to write in (on the first screen it sits under the request and its button, in Starter).
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatLine, Later, Offer, Plan } from "../../lib/api";
import { clockAt } from "../../lib/format";
import type { RequestPicks } from "../../lib/request";
import { MOST_PHOTOS, shrink } from "../../lib/photos";
import { readDraft, keepDraft } from "../../lib/draft";
import { useStart } from "../../lib/start";
import { keepLineBreaks } from "../../lib/lines";
import type { Step } from "../../lib/steps";
import { AudioFile } from "../../ui/AudioFile";
import { Button } from "../../ui/Button";
import { ConfirmInline } from "../../ui/ConfirmInline";
import { Icon } from "../../ui/icons";
import { Notice } from "../../ui/Notice";
import { Starter } from "../Starter";
import { LaterOffer, RecordOffer, Scheduled } from "./Offers";
import { Working } from "./Working";

/** What the first screen shows before any line: the conversation waiting from earlier today, and the request. */
type FirstScreen = {
  /** Today's conversation waiting on the listener, and opening it. */
  waiting?: { offer: boolean; later?: boolean; at: string | null } | null;
  onResume?: () => void;
};

/** What waits on the listener's approval: a priced recording, or a workout for later and its schedule. */
export type Offers = {
  offer?: Offer | null;
  onRecord?: () => Promise<boolean> | void;
  later?: Later | null;
  scheduled?: boolean;
  onSchedule?: () => Promise<boolean> | void;
  onCancel?: () => Promise<boolean> | void;
};

type Props = {
  lines: ChatLine[];
  working: boolean;
  /** An approval is on its way (Record it, Schedule it, Cancel): nothing can be written, and its card stays. */
  approving?: boolean;
  /** What the coach has done so far this turn, oldest first. */
  steps?: Step[];
  /** The workout's plan, once its timing is settled: shown while its words are written. */
  plan?: Plan | null;
  error: string | null;
  /** The last refusal was for want of minutes, and where to get more. */
  noMinutes?: boolean;
  onGetMinutes?: () => void;
  /** Resolves false when the line was refused, so the box gets its text back. `startAt`: the starter's picked time;
   * `photos`: the kit photos the line carries, each a shrunk JPEG in base64. */
  onSend: (line: string, startAt?: string, photos?: string[], picks?: RequestPicks) => Promise<boolean> | void;
  /** Stops the running turn. */
  onStop?: () => void;
  /** The coach shown above the conversation. */
  coachBar?: { name: string; service: string } | null;
  first?: FirstScreen;
  offers?: Offers;
};

export function Chat({ lines, working, approving = false, steps = [], plan = null, error, noMinutes = false, onGetMinutes, onSend,
  onStop, coachBar = null, first = {}, offers = {} }: Props) {
  const { waiting = null, onResume } = first;
  // the request on the first screen, and whether it's on its way (lib/start.ts)
  const { info: start, starting } = useStart();
  const { offer = null, onRecord, later = null, scheduled = false, onSchedule, onCancel } = offers;
  const [text, setText] = useState(readDraft);
  /** Kit photos waiting to go with the next line: each one's preview (this tab only) and what's sent. */
  const [photos, setPhotos] = useState<{ preview: string; data: string }[]>([]);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const [stopping, setStopping] = useState(false);
  /** Stop was pressed once: it asks before the plan so far is thrown away. */
  const [askStop, setAskStop] = useState(false);
  useEffect(() => { if (!working) { setStopping(false); setAskStop(false); } }, [working]);
  const log = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  /** Nothing can be written just now. The box is read-only, never switched off, so it keeps its focus. */
  const locked = working || approving || scheduled;
  /** The listener sent something from the keyboard: if the control they used goes, focus goes to the box. */
  const follow = useRef(false);

  useEffect(() => keepDraft(text), [text]);
  /** The coach bar's showing moves the list, so it follows its newest line again. */
  const barShown = !!coachBar;

  useEffect(() => {
    // scroll the list only: scrollIntoView would also scroll the sheet around it, hiding the coach bar
    // the first screen starts at its top; a conversation follows its newest line
    const el = log.current;
    if (el && (lines.length > 0 || working)) el.scrollTop = el.scrollHeight;
  }, [lines.length, working, steps.length, barShown]);

  // Sending rebuilds the screen (the first screen gives way to the conversation, a card closes), and with it goes the
  // control that had the focus: put it on the box, so a keyboard keeps its place. Not on a touch screen, where it
  // would raise the keyboard over the coach's progress.
  useEffect(() => {
    if (follow.current && document.activeElement === document.body) box.current?.focus({ preventScroll: true });
    if (!working) follow.current = false;   // settled: from here on the focus is theirs
  }, [lines.length, working, scheduled]);
  const following = () => { follow.current = !window.matchMedia?.("(pointer: coarse)").matches; };

  async function addPhotos(files: FileList | null) {
    setPhotoError(null);
    const room = MOST_PHOTOS - photos.length;
    const picked = Array.from(files ?? []).filter((f) => f.type.startsWith("image/"));
    if (picked.length > room) setPhotoError(`Up to ${MOST_PHOTOS} photos in one message.`);
    const added: { preview: string; data: string }[] = [];
    for (const file of picked.slice(0, Math.max(room, 0))) {
      try {
        added.push({ preview: URL.createObjectURL(file), data: await shrink(file) });
      } catch {
        setPhotoError("That photo couldn't be read. Try another.");
      }
    }
    setPhotos((p) => [...p, ...added].slice(0, MOST_PHOTOS));
  }

  function dropPhoto(i: number) {
    setPhotos((p) => {
      URL.revokeObjectURL(p[i].preview);
      return p.filter((_, j) => j !== i);
    });
  }

  async function send() {
    const sent = photos;
    const line = text.trim() || (sent.length ? "Here are photos of my kit." : "");
    if (!line || locked) return;
    following();
    if (!follow.current) box.current?.blur();   // a phone's keyboard goes away
    setText("");
    setPhotos([]);
    setPhotoError(null);
    const ok = sent.length ? await onSend(line, undefined, sent.map((p) => p.data)) : await onSend(line);
    if (ok === false) {
      setText((t) => t || text.trim());
      setPhotos(sent);
    } else {
      sent.forEach((p) => URL.revokeObjectURL(p.preview));
    }
  }

  // the first screen shows the box under the request and its button (Starter): the other way to ask
  const onFirst = lines.length === 0 && !working && !!(start || starting);
  // the photos waiting to go sit in the box, a row above the words they go with; the note on where they go is a line under it
  const photoStrip = photos.length > 0 && (
    <ul className="chat-photos" aria-label="Photos to send">
      {photos.map((p, i) => (
        <li key={p.preview}>
          <img src={p.preview} alt={`Photo ${i + 1}`} />
          <Button variant="bare" className="photo-drop" aria-label={`Remove photo ${i + 1}`} onClick={() => dropPhoto(i)}>
            <Icon name="close" size="sm" />
          </Button>
        </li>
      ))}
    </ul>
  );
  const waitingPhotos = (photos.length > 0 || photoError) && (
    <div className="photo-note">
      {photoError ? <Notice tone="error">{photoError}</Notice>
        : <small>Read by the AI that writes your workouts, then deleted.</small>}
    </div>
  );
  const form = (
    <form className="chat-form" onSubmit={(e) => { e.preventDefault(); send(); }}>
      {photoStrip}
      <input ref={picker} type="file" accept="image/*" multiple hidden aria-hidden="true" tabIndex={-1}
        onChange={(e) => { addPhotos(e.target.files); e.target.value = ""; }} />
      <Button variant="bare" className="photo-add" aria-label="Add photos of your kit"
        disabled={locked || photos.length >= MOST_PHOTOS}
        onClick={() => picker.current?.click()}>
        <Icon name="camera" size="xl" />
      </Button>
      <label className="sr" htmlFor="chat-box">Message</label>
      <textarea id="chat-box" ref={box} rows={1} value={text}
        placeholder={scheduled ? "Scheduled: cancel it to change anything"
          : lines.length === 0 ? "Or describe the workout you want in your own words" : "Reply to your coach"}
        readOnly={locked}
        onChange={(e) => setText(e.target.value)}
        onPaste={(e) => {
          // a photo pasted in goes with the message as if picked with the camera button; pasted text stays text
          const files = e.clipboardData.files;
          if (!Array.from(files).some((f) => f.type.startsWith("image/"))) return;
          e.preventDefault();
          if (!locked) addPhotos(files);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }} />
      {working && onStop && !stopping && !askStop && (
        <Button variant="stop" onClick={() => setAskStop(true)}>Stop</Button>
      )}
      {working && onStop && !stopping && askStop && (
        <ConfirmInline className="chat-stop" question="Stop, and lose this workout's plan?" confirm="Stop it"
          keep="Keep going" onConfirm={() => { following(); setAskStop(false); setStopping(true); onStop(); }}
          onKeep={() => { setAskStop(false); box.current?.focus(); }} />
      )}
      <Button type="submit" variant="primary"
        disabled={locked || (!text.trim() && photos.length === 0)}>Send</Button>
    </form>
  );
  const at = clockAt(waiting?.at);
  const talk = lines.length > 0 || working;
  return (
    <main className={talk ? "chat talk" : "chat"} aria-label="Chat">
      {coachBar && lines.length > 0 && (
        <div className="coachbar"><b>{coachBar.name}</b><small>{coachBar.service}</small></div>
      )}
      <div className="chat-log" ref={log} role={talk ? "log" : undefined} aria-live={talk ? "polite" : undefined}>
        {/* only a conversation is read out as it grows, never the first screen's form */}
        {lines.length === 0 && !working && waiting && onResume && (
          <Button variant="bare" className="resume" onClick={onResume}>
            <span className="resume-h">Pick up where you left off</span>
            <span className="resume-s">{waiting.offer ? "Your workout is ready to record" : waiting.later ? "Your workout is ready to schedule"
              : "Your coach asked you something"}{at && ` at ${at}`}.</span>
            <span className="resume-go" aria-hidden="true">→</span>
          </Button>
        )}
        {lines.length === 0 && !working && (start || starting) && (
          <Starter onStart={(line, startAt, picks) => { following(); return onSend(line, startAt, undefined, picks); }} ask={<>{form}{waitingPhotos}</>} />
        )}
        {lines.map((l, i) => l.audio ? <div key={i} className="m a audio"><AudioFile audio={l.audio} titled /></div>
          : l.role === "user" ? (
            <p key={i} className="m u">
              {l.photos ? <span className="m-photos"><Icon name="camera" size="md" />
                {l.photos === 1 ? "1 photo" : `${l.photos} photos`}</span> : null}
              {l.text}
            </p>
          ) : (
            <div key={i} className="m a md">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{keepLineBreaks(l.text)}</ReactMarkdown>
            </div>
          ))}
        {offer && !working && <RecordOffer offer={offer} onRecord={() => { following(); return onRecord?.(); }} />}
        {later && !later.done && !later.due && new Date(later.at).getTime() > Date.now() && !offer
          && !working && !scheduled && <LaterOffer later={later} onSchedule={() => { following(); return onSchedule?.(); }} />}
        {later && scheduled && <Scheduled later={later} onCancel={() => { following(); return onCancel?.(); }} />}
        {working && <Working steps={steps} plan={plan} stopping={stopping} />}
      </div>
      {error && (
        <div className="chat-error">
          <Notice tone="error">{error}</Notice>
          {noMinutes && onGetMinutes && <Button variant="outline" onClick={onGetMinutes}>Get minutes</Button>}
        </div>
      )}
      {!onFirst && waitingPhotos}
      {!onFirst && form}
    </main>
  );
}
