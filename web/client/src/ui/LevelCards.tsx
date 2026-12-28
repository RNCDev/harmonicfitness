// The listener's level as three cards side by side, each the sentence that fits someone at it: Settings (Your
// level) and a new listener's first screen (About you) pick the same way.
import type { Level } from "../lib/api";
import { LEVEL_NAMES } from "../lib/levels";
import { CardWords, ChoiceCards } from "./ChoiceCards";

export function LevelCards({ choices, value, onChoose, labelledBy }: {
  /** Each level and the sentence said for it, in order. */
  choices: { level: Level; said: string }[];
  value: Level | null;
  onChoose: (level: Level) => void;
  /** The id of the question or heading that names the group. */
  labelledBy: string;
}) {
  return <ChoiceCards value={value} onChoose={onChoose} labelledBy={labelledBy}
    choices={choices.map((c) => ({ value: c.level, content: <CardWords name={LEVEL_NAMES[c.level]} said={c.said} /> }))} />;
}
