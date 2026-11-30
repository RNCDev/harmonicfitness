// What the first screen's request is filled in with, and the coach chosen there: the signed-in page loads it
// (useStartInfo) and provides it once; the request (zones/Starter.tsx) and the chat around it read it here instead of
// passing each part down through the chat.
import { createContext, useContext } from "react";
import type { StartInfo } from "./api";

export type Start = {
  /** The request's coaches, kits and defaults, null until they arrive. */
  info: StartInfo | null;
  /** Show the request anyway while it loads, its blanks rolling in. */
  starting: boolean;
  /** The coach the listener picked: made the current coach (and saved) by the page, which updates `info`.
   * Without it, the pick stays in the sentence alone. */
  onCoach?: (slug: string) => void;
  /** Why the last coach picked didn't hold (the server refused it). */
  coachError: string | null;
  /** Why the coaches couldn't be loaded (`info` then holds plain defaults), and asking again. */
  loadError: string | null;
  onRetry?: () => void;
};

export const NO_START: Start = { info: null, starting: false, coachError: null, loadError: null };

export const StartContext = createContext<Start>(NO_START);

export const useStart = () => useContext(StartContext);
