// A workout's MP3, in the chat and on the Logs page: play it here, or download it, while the site keeps it (the
// five newest workouts'; any other MP3 a day).
// The meter moves while it plays.
import { useState } from "react";
import type { Audio } from "../lib/api";
import { keptUntil, stillKept } from "../lib/format";
import { Meter } from "./Mark";
import { AudioPlayer } from "./Player";
import { Note } from "./Note";

export function AudioFile({ audio, titled = false, preload = "metadata", download = true }: {
  audio: Audio;
  /** With its name above it, as the chat shows a new recording; without, beside a card that names it (Logs). */
  titled?: boolean;
  preload?: "metadata" | "none";
  /** Its download under it; off where the page has one of its own. */
  download?: boolean;
}) {
  const [playing, setPlaying] = useState(false);
  const src = `/api/media/${encodeURIComponent(audio.id)}`;
  const expired = !stillKept(audio);
  const until = audio.expires_at ? keptUntil(audio.expires_at) : "";
  const player = <AudioPlayer src={src} label={audio.name} preload={preload} large={titled} onPlaying={setPlaying} />;
  return (
    <div className={`audio-file${titled ? "" : " compact"}`}>
      {titled && (
        <p className="head audio-name">{!expired && <Meter className="audio-meter" height={22} live={playing} />}{audio.name}</p>
      )}
      {expired ? (
        <Note>This recording is no longer kept: the site keeps your five newest workouts. Ask for the
          workout again to record a new one.</Note>
      ) : (
        <>
          {titled ? player : <div className="audio-row"><Meter className="audio-meter" height={22} live={playing} />{player}</div>}
          {download && <Note>
            <a href={`${src}?download=1`} download={`${audio.name}.mp3`}>Download the MP3</a>
            {until && ` · kept until ${until}`}
          </Note>}
        </>
      )}
    </div>
  );
}
