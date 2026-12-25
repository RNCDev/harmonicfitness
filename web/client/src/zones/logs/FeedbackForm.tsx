// A note on one workout, always open in its Logs row: typed, saved, and sent to the coach to learn from. A refusal is
// said under the box it's about.
import { useState } from "react";
import { api } from "../../lib/api";
import { useAction } from "../../lib/useAction";
import { useChecked } from "../../lib/useChecked";
import { Button } from "../../ui/Button";
import { Field } from "../../ui/Field";

const empty = (v: string) => (v.trim() ? null : "Write a few words first.");

export function FeedbackForm({ workout, onSaved }: {
  /** The workout's reference (lib/api.ts's workoutRef). */
  workout: string;
  /** Saved: the job that reads it, if one was started. */
  onSaved: (jobId: number | null) => void | Promise<void>;
}) {
  const [note, setNote] = useState("");
  const save = useAction(async (text: string) => {
    const r = await api.workoutFeedback(workout, text);
    setNote("");
    form.reset();
    await onSaved(r?.job_id ?? null);
  });
  const form = useChecked(save.error);
  return (
    <form className={`logs-note-form${note.trim() ? " ready" : ""}`} noValidate
      onSubmit={(e) => form.submit(e, () => { if (!empty(note)) void save.run(note.trim()); })}>
      <Field id={`feedback-${workout}`} label="Feedback on this workout" hideLabel error={form.check(empty, note) ?? save.error}>
        <input className="input" type="text" maxLength={1000} placeholder="Too long, loved the quiz…" value={note}
          onChange={(e) => setNote(e.target.value)} disabled={save.busy} />
      </Field>
      <Button type="submit" variant="primary" busy={save.busy} busyLabel="Saving…">Save</Button>
    </form>
  );
}
