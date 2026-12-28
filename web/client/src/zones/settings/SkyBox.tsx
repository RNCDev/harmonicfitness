// The background behind the page (the sky, in the code), in Settings: a tile for each, with its credit. One is
// chosen and kept, so they are radios (the chosen look, styles/primitives.css).
import type { SkyKind } from "../../lib/api";
import { SKIES, SkyPreview } from "../../ui/Sky";
import { ChoiceCards } from "../../ui/ChoiceCards";
import { Notice } from "../../ui/Notice";
import { Section } from "../../ui/Section";
import { Note } from "../../ui/Note";

export function SkyBox({ sky, onSky, error }: { sky: SkyKind; onSky: (sky: SkyKind) => void; error?: string | null }) {
  return (
    <Section id="cx-sky" title="Background">
      <Note className="sky-credit">
        Patterns after <a href="https://bookofshapes.com" target="_blank" rel="noopener noreferrer">Book of Shapes</a> by
        Nikolaj Sokolowski.
      </Note>
      <ChoiceCards value={sky} onChoose={onSky} labelledBy="cx-sky-h" look="tile" className="sky-opts" itemClass="sky-opt"
        choices={SKIES.map((s) => ({ value: s.kind, title: s.about, content: <>
          <SkyPreview kind={s.kind} />
          <span className="sky-opt-name">{s.name}</span>
        </> }))} />
      <Notice tone="error">{error}</Notice>
    </Section>
  );
}
