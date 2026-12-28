// The Settings drawer, in three parts: tabs at the top, one per section (the minutes, what's used most; the
// listener's level; recording; the private podcast feed; the background behind the page, called the sky in the code,
// with its credit; their files; the account and its linked computers, Account.tsx); the chosen section alone; and the
// version at the foot. While it's open it
// holds the keyboard: Tab stays inside, Escape closes it, and the page behind can't be reached. Each section is a
// file of its own beside this one.
import { useEffect, useRef, useState, type RefObject } from "react";
import { useFocusTrap } from "../../lib/useFocusTrap";
import { useAccount } from "../../lib/account";
import { ShownSection, useSeen } from "../../lib/sections";
import { Button } from "../../ui/Button";
import { Account } from "./Account";
import { FeedBox } from "./FeedBox";
import { FilesBox } from "./FilesBox";
import { LevelBox } from "./LevelBox";
import { MinutesBox } from "./MinutesBox";
import { RecordBox } from "./RecordBox";
import { SkyBox } from "./SkyBox";

type Props = {
  username: string;
  /** The app's version (and build), shown at the foot of Settings. */
  version?: string;
  open: boolean;
  onClose: () => void;
  /** Sign out, at the listener's ask. */
  onSignOut: () => void;
  /** The account is gone: back to the sign-in page. */
  onDeleted?: () => void;
  /** Where focus goes when the drawer closes (the Settings button). */
  returnFocus?: RefObject<HTMLElement>;
  /** A section asked for from elsewhere (the header's minutes, "Get minutes"); `n` grows with each ask. */
  goTo?: { section: string; n: number } | null;
  /** The account signs in through Clerk: it proves who is asking with Clerk, not a password. */
  clerkLinked?: boolean;
};

export function Settings({ username, version, open, onClose, onSignOut, onDeleted = onSignOut, returnFocus, goTo = null,
  clerkLinked = false }: Props) {
  // the minutes, recording and the background, from the signed-in page (lib/account.ts): a part left out isn't shown
  const { minutes, back = null, sky, autoRecord } = useAccount();
  const drawer = useRef<HTMLElement>(null);
  useFocusTrap(drawer, open, { onEscape: onClose, returnFocus, inert: true });
  // the tabs: one per section, and only the chosen section shows (a button, not a link: the page's own address
  // already says which page is open)
  const sections = [
    ...(minutes ? [{ id: "cx-minutes", name: "Minutes" }] : []),
    { id: "cx-level", name: "Program" },
    ...(autoRecord ? [{ id: "cx-rec", name: "Recording" }] : []),
    { id: "cx-feed", name: "Podcast" },
    ...(sky ? [{ id: "cx-sky", name: "Background" }] : []),
    { id: "cx-files", name: "Files" },
    { id: "cx-account", name: "Account" },
  ];
  const [shown, setShown] = useState(sections[0].id);
  const has = (id: string) => sections.some((x) => x.id === id);
  useEffect(() => { if (goTo && has(goTo.section)) setShown(goTo.section); }, [goTo]); // eslint-disable-line react-hooks/exhaustive-deps -- each new ask (goTo.n) only, not each render's sections
  // on a phone the tabs are one row that slides: the chosen one is kept in view
  const tabs = useRef<HTMLElement>(null);
  useEffect(() => {
    if (open) tabs.current?.querySelector("[aria-current]")?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [open, shown]);
  // a section's box mounts (and loads) the first time the open drawer shows it, then stays
  const seen = useSeen(open ? shown : null);
  return (
    <>
      <div className={`ctx-scrim${open ? " show" : ""}`} onClick={onClose} aria-hidden="true" data-scrim="" />
      <aside ref={drawer} className={`ctx${open ? " open" : ""}`} id="ctx" aria-label="Settings" role="dialog"
        aria-modal={open || undefined}>
        <div className="ctx-top">
          <h2 className="head">Settings</h2>
          <Button variant="close" onClick={onClose}>Close</Button>
        </div>
        <nav ref={tabs} className="cx-tabs" aria-label="Settings sections">
          {sections.map((s) => (
            <Button key={s.id} variant="bare" className="set-tab" aria-current={shown === s.id || undefined} onClick={() => setShown(s.id)}>
              {s.name}
            </Button>
          ))}
        </nav>
        <ShownSection.Provider value={shown}>
          <div className="cx-main">
            {minutes && seen("cx-minutes") && <MinutesBox minutes={minutes} back={back} />}
            {seen("cx-level") && <LevelBox />}
            {autoRecord && seen("cx-rec") && <RecordBox on={autoRecord.value} onChange={autoRecord.choose} error={autoRecord.error} />}
            {seen("cx-feed") && <FeedBox />}
            {sky && seen("cx-sky") && <SkyBox sky={sky.value} onSky={sky.choose} error={sky.error} />}
            {seen("cx-files") && <FilesBox />}
            {seen("cx-account") && <Account username={username} onSignOut={onSignOut} onDeleted={onDeleted}
              clerkLinked={clerkLinked} />}
          </div>
        </ShownSection.Provider>
        {version && <footer className="cx-foot"><p className="cx-version">Version {version}</p></footer>}
      </aside>
    </>
  );
}
