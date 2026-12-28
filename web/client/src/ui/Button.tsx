// A button that may wait on the server: while `busy` it takes no press, says so to a screen reader, and shows
// `busyLabel` in place of its words (without one, the button keeps its words and shows it's working). It's never
// `disabled` for being busy: a browser drops the focus from a control that's switched off, and a keyboard would lose
// its place. `disabled` is for what can't be done just now. `pressed`
// marks a toggle that's on (aria-pressed), which every outlined look shows the same way (primitives.css: on); a
// setting chosen and kept is a radio instead (role="radio", aria-checked: chosen). The look is the variant's
// (styles/primitives.css): cream for the one action on a screen, an outline for the rest, underlined words for a quiet
// one, a brick outline to stop what's running, the header's buttons, a picture (a tile) or
// a card to choose, the way out of a page, and brick for anything that deletes; `bare` leaves the look to the
// className, for the one-of-a-kind widgets layers.test.ts names. Every button outside
// ui/ is this component, but for the few custom widgets layers.test.ts names.
import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cx } from "../lib/cx";

const LOOK = {
  primary: "go",          // the screen's one action
  secondary: "act outlined", // an outlined action
  outline: "go alt outlined", // an outlined action at the cream button's size
  text: "quiet",          // underlined words
  stop: "go stop",        // stops what's running
  header: "top-btn outlined", // the header's buttons, over the sky
  tile: "tile outlined",  // a picture to pick: ringed when chosen
  card: "level-card",     // a card to choose (ui/ChoiceCards.tsx)
  close: "close-btn",     // the way out of a page or a panel
  bare: "",               // the className says how it looks
} as const;

/** The cream button's sizes: `lg` for the first screen's one action, `sm` to close a panel. */
const SIZE = { md: "", lg: "start", sm: "done" } as const;

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof LOOK; size?: keyof typeof SIZE; danger?: boolean; busy?: boolean; busyLabel?: string;
  /** A toggle: on or off (aria-pressed). Leave it out for a plain button. */
  pressed?: boolean;
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button({ variant = "secondary", size = "md",
  danger = false, busy = false, busyLabel, pressed, className, disabled, children, type = "button",
  onClick, ...rest }, ref) {
  const cls = cx(LOOK[variant], SIZE[size], danger && "danger", className);
  return (
    <button ref={ref} type={type} className={cls} disabled={disabled} aria-pressed={pressed} {...rest}
      aria-busy={busy || undefined} aria-disabled={busy || undefined}
      onClick={(e) => {
        if (busy) { e.preventDefault(); e.stopPropagation(); return; }   // a submit too: Enter in its form presses it
        onClick?.(e);
      }}>
      {busy && busyLabel ? busyLabel : children}
      {busy && !busyLabel && <span className="busy-dots" aria-hidden="true">…</span>}
    </button>
  );
});
