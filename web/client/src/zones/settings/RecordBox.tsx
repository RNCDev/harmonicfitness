// Recording, in Settings: whether a checked script records at once, with no Record button and no minutes shown.
import { Notice } from "../../ui/Notice";
import { Section } from "../../ui/Section";
import { Note } from "../../ui/Note";

export function RecordBox({ on, onChange, error }: { on: boolean; onChange: (on: boolean) => void; error?: string | null }) {
  return (
    <Section id="cx-rec" title="Recording">
      <label className="switch">
        <input type="checkbox" role="switch" checked={on} onChange={(e) => onChange(e.target.checked)} />
        <span className="switch-name">Record without asking</span>
      </label>
      <Note className="switch-note">
        {on ? "A checked script records without showing you its minutes first."
          : "Shows you how many minutes it takes first, and waits for you to press Record."}
      </Note>
      <Notice tone="error">{error}</Notice>
    </Section>
  );
}
