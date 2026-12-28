// A few choices side by side, one of them chosen and kept: a level, a number of sets, a background. They are radio
// buttons to a screen reader, so the group is one Tab stop and the arrow keys move along it. Unlike a browser's own
// radios, moving doesn't choose: each choice is saved on the server, so Space or Enter (a button's own keys) does.
import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { Button } from "./Button";

export type Choice<T> = { value: T; content: ReactNode; title?: string };

export function ChoiceCards<T extends string | number>({ choices, value, onChoose, labelledBy, look = "card", className = "level-opts", itemClass }: {
  choices: Choice<T>[];
  /** The one chosen; null for none yet. */
  value: T | null;
  onChoose: (value: T) => void;
  /** The id of the question or heading that names the group. */
  labelledBy: string;
  look?: "card" | "tile"; className?: string; itemClass?: string;
}) {
  const cards = useRef<(HTMLButtonElement | null)[]>([]);
  const home = Math.max(0, choices.findIndex((c) => c.value === value));
  function keys(e: KeyboardEvent, i: number) {
    const n = choices.length;
    const to = e.key === "ArrowRight" || e.key === "ArrowDown" ? (i + 1) % n
      : e.key === "ArrowLeft" || e.key === "ArrowUp" ? (i - 1 + n) % n
        : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (to < 0) return;
    e.preventDefault();
    cards.current[to]?.focus();
  }
  return (
    <div className={className} role="radiogroup" aria-labelledby={labelledBy}>
      {choices.map((c, i) => (
        <Button key={c.value} ref={(el) => { cards.current[i] = el; }} variant={look} className={itemClass} role="radio"
          aria-checked={c.value === value} tabIndex={i === home ? 0 : -1} title={c.title}
          onKeyDown={(e) => keys(e, i)} onClick={() => onChoose(c.value)}>{c.content}</Button>
      ))}
    </div>
  );
}

/** A card's words: a short name over the sentence that says who it's for. */
export function CardWords({ name, said }: { name: string; said: string }) {
  return <><span className="level-name">{name}</span><span className="level-said">{said}</span></>;
}
