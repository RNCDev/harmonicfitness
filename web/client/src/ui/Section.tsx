// A section of the Settings drawer: its heading, labelling it, then what it holds. The drawer shows one at a time
// (lib/sections.ts): every other section is hidden.
import type { ReactNode } from "react";
import { useShownSection } from "../lib/sections";

export function Section({ id, title, children }: { id: string; title: string; children?: ReactNode }) {
  const shown = useShownSection();
  return (
    <section className="cx-box cx-sec" id={id} aria-labelledby={`${id}-h`} hidden={shown !== null && shown !== id}>
      <h3 className="head sr" id={`${id}-h`}>{title}</h3>
      {children}
    </section>
  );
}
