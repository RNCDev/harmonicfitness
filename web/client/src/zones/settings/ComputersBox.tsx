// The computers linked to the account, in Settings > Account: each one's name, when it last synced and Revoke, then
// Link a computer, which shows its key once. `./harmonicfitness sync` signs in with that key, which only syncs
// (docs/sync-design.md).
import { useRef, useState } from "react";
import { api, type Computer } from "../../lib/api";
import { lastAt } from "../../lib/format";
import { SAID } from "../../lib/messages";
import { useAction } from "../../lib/useAction";
import { useChecked } from "../../lib/useChecked";
import { useResource } from "../../lib/useResource";
import { Button } from "../../ui/Button";
import { ConfirmInline } from "../../ui/ConfirmInline";
import { Field } from "../../ui/Field";
import { Loadable, Notice } from "../../ui/Notice";

function Row({ c, onRevoked }: { c: Computer; onRevoked: () => void }) {
  const [asking, setAsking] = useState(false);
  const revoke = useAction(async () => { await api.revokeComputer(c.id); onRevoked(); }, { fallback: SAID.revoke });
  const when = c.last_seen_at ? `last synced ${lastAt(c.last_seen_at)}` : "hasn't synced yet";
  return (
    <li className="computer">
      <p className="cx-s"><strong>{c.name}</strong> · {when}{c.version && ` · version ${c.version}`}</p>
      {!asking ? (
        <Button variant="text" danger onClick={() => setAsking(true)}>Revoke</Button>
      ) : (
        <ConfirmInline question={`Revoke ${c.name}?`} detail="Its key stops working at once. Link it again to sync from it."
          confirm="Revoke" keep="Keep it" busy={revoke.busy} onConfirm={() => void revoke.run()}
          onKeep={() => { setAsking(false); revoke.clear(); }} />
      )}
      <Notice tone="error">{revoke.error}</Notice>
    </li>
  );
}

const unnamed = (v: string) => (v.trim() ? null : "Name the computer, so you know which key is which.");

function LinkOne({ onLinked }: { onLinked: () => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [made, setMade] = useState<{ name: string; key: string } | null>(null);
  /** null until Copy is pressed; then whether the clipboard took it. */
  const [copied, setCopied] = useState<boolean | null>(null);
  const shown = useRef<HTMLElement>(null);
  const link = useAction(async () => {
    const r = await api.linkComputer(name.trim());
    setMade({ name: r.name, key: r.key });
    onLinked();
  }, { fallback: SAID.linkComputer });
  const form = useChecked(link.error);

  async function copy(key: string) {
    try {
      await navigator.clipboard.writeText(key);
      setCopied(true);
    } catch {
      // no clipboard here: the key is selected, to copy by hand
      setCopied(false);
      const el = shown.current;
      const sel = window.getSelection?.();
      if (el && sel) { const r = document.createRange(); r.selectNodeContents(el); sel.removeAllRanges(); sel.addRange(r); }
    }
  }

  function done() {
    setOpen(false); setMade(null); setName(""); setCopied(null); link.clear(); form.reset();
  }

  if (made) {
    return (
      <div className="cx-box computer-key">
        <p className="cx-s"><strong>{made.name}</strong>'s key. Copy it now: it's shown only this once.</p>
        <p className="link"><code ref={shown}>{made.key}</code></p>
        <div className="act-row">
          <Button variant="secondary" onClick={() => void copy(made.key)}>{copied ? "Copied" : "Copy the key"}</Button>
          <Button variant="text" onClick={done}>Done</Button>
        </div>
        <p className="cx-s">Then on that computer, with the key copied, ask your assistant to <em>link this computer
          to HarmonicFitness</em>, or run <code>./harmonicfitness keys paste computer</code>. Never paste the key into
          a chat.</p>
      </div>
    );
  }
  if (!open) {
    return <div className="cx-box"><Button variant="text" onClick={() => setOpen(true)}>Link a computer</Button></div>;
  }
  return (
    <form className="cx-box computer-form" onSubmit={(e) => form.submit(e, () => { if (!unnamed(name)) void link.run(); })} noValidate>
      <Field id="computer-name" label="The computer's name" error={form.check(unnamed, name) ?? link.error}>
        <input className="input" value={name} maxLength={60} placeholder="Kitchen Mac" autoFocus
          onChange={(e) => setName(e.target.value)} />
      </Field>
      <div className="act-row">
        <Button type="submit" variant="secondary" busy={link.busy} busyLabel="Making its key…">
          Make its key</Button>
        <Button variant="text" onClick={done}>Cancel</Button>
      </div>
    </form>
  );
}

export function ComputersBox() {
  const res = useResource(api.computers, SAID.computers);
  return (
    <div className="cx-box computers">
      <h4 className="cx-sub">Computers</h4>
      <p className="cx-s">A computer that runs HarmonicFitness in Claude Code, Codex or Antigravity can keep your files and
        newest recordings in step with this account, each time you work out there. Link it once; its key only syncs,
        and can't spend minutes or change your account.</p>
      <Loadable value={res.data} error={res.error} onRetry={res.reload} what="your computers">
        {(list) => list.length > 0 && (
          <ul className="computer-list">
            {list.map((c) => <Row key={c.id} c={c} onRevoked={res.reload} />)}
          </ul>
        )}
      </Loadable>
      <LinkOne onLinked={res.reload} />
    </div>
  );
}
