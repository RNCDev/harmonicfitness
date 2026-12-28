// The account, Settings' Account tab: who is signed in, the computers linked to it (ComputersBox), signing in another
// device, then one row of worded actions (the password, signing out, deleting it; what one opens comes below the row). Where sign-in goes through Clerk there is no password here: none to change, and deleting
// the account is proved with Clerk's own session instead (a fresh token, lib/useClerkSession.ts).
import { useEffect, useRef, useState } from "react";
import { api, type DeviceLink } from "../../lib/api";
import { clockAt } from "../../lib/format";
import { SAID } from "../../lib/messages";
import { useSite } from "../../lib/site";
import { Quiet, useAction } from "../../lib/useAction";
import { useChecked } from "../../lib/useChecked";
import { useFreshToken } from "../../lib/useClerkSession";
import { useResource } from "../../lib/useResource";
import { Button } from "../../ui/Button";
import { ClerkGate } from "../../ui/ClerkGate";
import { ConfirmInline } from "../../ui/ConfirmInline";
import { Section } from "../../ui/Section";
import { ComputersBox } from "./ComputersBox";
import { Field } from "../../ui/Field";
import { Loadable, Notice } from "../../ui/Notice";
import { PasswordForm } from "../../ui/PasswordForm";
import { Note } from "../../ui/Note";

/** A QR code must be black on white for a phone's camera, whatever the page's colours. */
const QR_COLOURS = { dark: "#000000", light: "#ffffff" };

function DeviceLinkBox() {
  const [link, setLink] = useState<DeviceLink | null>(null);
  const [drawError, setDrawError] = useState<string | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const make = useAction(async () => { setDrawError(null); setLink(await api.deviceLink()); }, { fallback: SAID.link });

  useEffect(() => {
    if (link && canvas.current) {
      const at = canvas.current;
      // the code maker is fetched only now: few ever ask for one
      import("qrcode").then((qr) => qr.toCanvas(at, link.url, { width: 200, margin: 2, color: QR_COLOURS }))
        .catch(() => setDrawError(SAID.qr));
    }
  }, [link]);

  const until = link ? clockAt(link.expires_at) : "";
  return (
    <div className="cx-box">
      <Button variant="text" busy={make.busy} busyLabel="Making a link…" onClick={() => void make.run()}>
        {link ? "Make a new link" : "Sign in another device"}
      </Button>
      <Notice tone="error">{make.error ?? drawError}</Notice>
      {link && (
        <div className="device">
          <Note>Scan this code with your phone, or open the link on the other device. It works once, for 10 minutes{until && ` (until ${until})`}.</Note>
          <canvas ref={canvas} className="qr" aria-label="QR code of the sign-in link" role="img" />
          <p className="link"><code>{link.url}</code></p>
        </div>
      )}
    </div>
  );
}

const noPassword = (v: string) => (v ? null : "Type your password to delete the account.");

function DeleteBox({ onDeleted }: { onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const remove = useAction(async () => {
    await api.deleteAccount(password);
    onDeleted();
  }, { fallback: SAID.deleteAccount, hold: true });
  const form = useChecked(remove.error);

  return (
    <div className="cx-box">
      {!open ? (
        <Button variant="text" danger onClick={() => setOpen(true)}>Delete my account</Button>
      ) : (
        <ConfirmInline question="Delete your account and everything in it?"
          detail="Your files, chats and audio. It can't be undone." confirm="Delete everything" keep="Keep my account"
          busy={remove.busy} onConfirm={(e) => { if (e) form.submit(e, () => { if (!noPassword(password)) void remove.run(); }); }}
          onKeep={() => { setOpen(false); setPassword(""); remove.clear(); form.reset(); }}
          field={<Field id="delete-password" label="Your password" error={form.check(noPassword, password) ?? remove.error}>
            <input className="input" type="password" autoComplete="current-password" value={password}
              onChange={(e) => setPassword(e.target.value)} />
          </Field>} />
      )}
    </div>
  );
}

/** Deleting an account that signs in through Clerk: Clerk says who is asking. Its provider is loaded only once
 * the question is open, since nothing else on the signed-in page needs it. */
function ClerkDeleteBox({ onDeleted }: { onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="cx-box">
      {!open ? <Button variant="text" danger onClick={() => setOpen(true)}>Delete my account</Button>
        : <ProvedByClerk onDeleted={onDeleted} onKeep={() => setOpen(false)} />}
    </div>
  );
}

function ProvedByClerk({ onDeleted, onKeep }: { onDeleted: () => void; onKeep: () => void }) {
  const info = useResource(api.authInfo, SAID.unreachable);
  return (
    <Loadable value={info.data} error={info.error} onRetry={info.reload} what="the question">
      {(i) => i.clerk
        ? <ClerkGate publishableKey={i.clerk}><ClerkDelete onDeleted={onDeleted} onKeep={onKeep} /></ClerkGate>
        : <Notice tone="error">{SAID.deleteAccount}</Notice>}
    </Loadable>
  );
}

function ClerkDelete({ onDeleted, onKeep }: { onDeleted: () => void; onKeep: () => void }) {
  const fresh = useFreshToken();
  /** Clerk's session on this browser has ended, though this site's hasn't: signing in again brings it back. */
  const [stale, setStale] = useState(false);
  const remove = useAction(async () => {
    const token = await fresh.get();
    if (!token) { setStale(true); throw new Quiet(); }
    await api.deleteAccountAs(token);
    onDeleted();
  }, { fallback: SAID.deleteAccount, hold: true });
  return (
    <>
      <ConfirmInline question="Delete your account and everything in it?"
        detail="Your files, chats and audio. It can't be undone."
        confirm="Delete everything" keep="Keep my account" canConfirm={fresh.ready && !stale} busy={remove.busy}
        onConfirm={() => void remove.run()} onKeep={onKeep} />
      <Notice tone="error">{stale ? "To delete your account, sign out and sign in again first, then come back here."
        : remove.error}</Notice>
    </>
  );
}

function PasswordBox({ username }: { username: string }) {
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState(false);
  return (
    <div className="cx-box">
      {open ? (
        <PasswordForm username={username} needsCurrent onDone={() => { setOpen(false); setDone(true); }} />
      ) : (
        <Button variant="text" onClick={() => { setOpen(true); setDone(false); }}>Change password</Button>
      )}
      <Notice tone="done">{done && "Password changed."}</Notice>
    </div>
  );
}

/** Mounted by Settings the first time its tab shows (lib/sections.ts), so the linked computers load only then. */
export function Account({ username, onSignOut, onDeleted, clerkLinked = false }: {
  username: string; onSignOut: () => void; onDeleted: () => void;
  /** This account signs in through Clerk. */
  clerkLinked?: boolean;
}) {
  const { clerk } = useSite();
  return (
    <Section id="cx-account" title="Account">
      <Note>Signed in as <strong>{username}</strong>{clerk && clerkLinked ? ", through your sign-in provider" : ""}</Note>
      <ComputersBox />
      <div className="cx-box">
        <h4 className="cx-sub">Another device</h4>
        <Note>Shows a code to scan with your phone: it signs you in there,
          {clerk ? " with nothing to type" : " no password needed"}.</Note>
        <DeviceLinkBox />
      </div>
      <div className="act-row cx-acts">
        {!clerk && <PasswordBox username={username} />}
        <Button variant="text" onClick={onSignOut}>Sign out</Button>
        {clerkLinked ? <ClerkDeleteBox onDeleted={onDeleted} /> : <DeleteBox onDeleted={onDeleted} />}
      </div>
    </Section>
  );
}
