// The app: the sign-in page, or once signed in the sky, the chat, and the Settings drawer. The server says whether
// sign-in goes through Clerk (GET /api/me); the pages read that from lib/site.ts.
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AccountContext, type AccountSettings } from "./lib/account";
import { StartContext, type Start } from "./lib/start";
import { api, APP_NAME, NotSignedIn, setAuthLost, type Me, type SkyKind } from "./lib/api";
import { ChoosePassword, SignIn } from "./zones/SignIn";
import { Mark } from "./ui/Mark";
import { Sky } from "./ui/Sky";
import { toSchedule, useConversation } from "./lib/conversation";
import { SiteContext } from "./lib/site";
import { planOf, stepsOf } from "./lib/steps";
import { useSaved } from "./lib/useAction";
import { checkoutReturn, useMinutes } from "./lib/useMinutes";
import { usePage, type Page } from "./lib/usePage";
import { useStartInfo } from "./lib/useStartInfo";
import { SAID } from "./lib/messages";
import { leave } from "./lib/visits";
import { Boundary } from "./ui/Boundary";
import { Button } from "./ui/Button";
import { Icon } from "./ui/icons";
import { Notice } from "./ui/Notice";
import { Solo } from "./ui/Solo";
import { Chat } from "./zones/chat/Chat";
import { Settings } from "./zones/settings/Settings";

// the pages beside the chat are fetched when they're first opened, so the first visit waits for none of them. One that
// can't be fetched (the site was updated under an open page) is its Boundary's: it offers a reload
const Logs = lazy(() => import("./zones/logs/Logs").then((m) => ({ default: m.Logs })));
const AdminPage = lazy(() => import("./zones/admin/Admin").then((m) => ({ default: m.AdminPage })));
const CoachesPage = lazy(() => import("./zones/Coaches").then((m) => ({ default: m.CoachesPage })));

type Auth = "loading" | "in" | "out" | "error";

/** One page beside the chat: a break in it leaves the chat up, and a line says it's on its way. */
function Beside({ what, children }: { what: string; children: ReactNode }) {
  return (
    <Boundary what={`The ${what} page`}>
      <Suspense fallback={<section className="page"><Notice tone="busy">{`Opening ${what}…`}</Notice></section>}>{children}</Suspense>
    </Boundary>
  );
}

function Unreachable({ onRetry }: { onRetry: () => void }) {
  return (
    <Solo>
      <h1>Can't reach HarmonicFitness</h1>
      <p>Check your connection, then try again.</p>
      <Button variant="primary" onClick={onRetry}>Try again</Button>
    </Solo>
  );
}

/** The pages the header opens, in its order: each toggles between itself and the chat. */
const PAGES: { id: Exclude<Page, "chat">; label: string; icon: "coaches" | "logs" | "chart"; title: string; admin?: boolean }[] = [
  { id: "coaches", label: "Coaches", icon: "coaches", title: "Hear and choose your coach" },
  { id: "logs", label: "Logs", icon: "logs", title: "Your past workouts" },
  { id: "admin", label: "Admin", icon: "chart", title: "Usage and profit", admin: true },
];

/** How long the first screen is the sky alone, so a quick answer doesn't flash words. */
const LOADING_SHOWN_AFTER = 600;

/** While the page asks who is signed in: nothing else asks the server until it knows. The sky at first; past a
 * moment, the mark and the words, so a slow connection never shows a page with nothing on it. */
function Loading() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), LOADING_SHOWN_AFTER);
    return () => clearTimeout(t);
  }, []);
  if (slow) return <Solo><Notice tone="busy">Loading HarmonicFitness…</Notice></Solo>;
  return (
    <div className="app" aria-busy="true">
      <Sky />
      <div className="work"><p className="sr" role="status">Loading HarmonicFitness…</p></div>
    </div>
  );
}

export function App() {
  const [auth, setAuth] = useState<Auth>("loading");
  const [me, setMe] = useState<Me | null>(null);

  const signedOut = useCallback(() => setAuth("out"), []);
  // a call anywhere that finds no one signed in brings the page back here
  useEffect(() => setAuthLost(signedOut), [signedOut]);

  const load = useCallback(async () => {
    setAuth("loading");
    try {
      setMe(await api.me());
      setAuth("in");
    } catch (e) {
      setAuth(e instanceof NotSignedIn ? "out" : "error");
    }
  }, []);

  useEffect(() => {
    document.title = APP_NAME;
    void load();
  }, [load]);

  if (auth === "loading") return <Loading />;
  if (auth === "out") return <SignIn onSignedIn={load} />;
  if (auth === "error" || !me) return <Unreachable onRetry={load} />;
  // an account with no password chooses one, except where Clerk signs people in: there is none to choose
  if (!me.has_password && !me.clerk) {
    return <ChoosePassword username={me.username} onDone={() => setMe({ ...me, has_password: true })} />;
  }
  return <Site me={me}><SignedIn me={me} onSignedOut={signedOut} /></Site>;
}

function Site({ me, children }: { me: Me; children: ReactNode }) {
  const site = useMemo(() => ({ clerk: !!me.clerk }), [me.clerk]);
  return <SiteContext.Provider value={site}>{children}</SiteContext.Provider>;
}

/** The signed-in page. Mounted only once the server says who is signed in; unmounting it closes the job's stream. */
function SignedIn({ me, onSignedOut }: { me: Me; onSignedOut: () => void }) {
  const [drawer, setDrawer] = useState(false);
  const gear = useRef<HTMLButtonElement>(null);
  const [page, go] = usePage();
  const toggle = (p: Exclude<Page, "chat">) => go(page === p ? "chat" : p);
  // a page that closes gives focus back to the header button that opened it
  const pageButtons = useRef(new Map<Page, HTMLButtonElement | null>());
  const lastPage = useRef(page);
  useEffect(() => {
    const was = lastPage.current;
    lastPage.current = page;
    if (page === "chat" && was !== "chat") pageButtons.current.get(was)?.focus();
  }, [page]);
  const { conv, working, approving, error, noMinutes, send, record, schedule, cancel, halt, reset, job, waiting, resume } = useConversation();
  const steps = stepsOf(job?.stages ?? []);
  const plan = planOf(job?.stages ?? []);
  const { start, error: startError, reload: reloadStart, coachBar, chooseCoach, coachError } = useStartInfo();

  // the settings that switch at once and save behind, put back with the reason if the server refuses
  const [sky, chooseSky, skyError] = useSaved<SkyKind>(me.sky ?? "flow", api.setSky,
    SAID.sky);
  const [autoRecord, chooseAutoRecord, autoRecordError] = useSaved(me.auto_record ?? false, api.setAutoRecord,
    SAID.notSaved);

  // the minutes: what's left sits in the header and opens their section of Settings, as
  // "Get minutes" does, and as coming back from the checkout page does (with how it went, said once)
  const minutes = useMinutes(working);
  const left = minutes.state?.minutes ?? me.minutes ?? null;
  const [goTo, setGoTo] = useState<{ section: string; n: number } | null>(null);
  const openMinutes = useCallback(() => {
    setGoTo((g) => ({ section: "cx-minutes", n: (g?.n ?? 0) + 1 }));
    setDrawer(true);
  }, []);
  const [back, setBack] = useState(checkoutReturn);
  const { settle } = minutes;
  useEffect(() => {
    if (!back) return;
    openMinutes();
    if (back === "bought") settle();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps -- once, on coming back from the checkout page

  const closeDrawer = useCallback(() => { setDrawer(false); setBack(null); }, []);

  // where Clerk signs people in, the sign-in page ends Clerk's session too (lib/visits.ts): signed out is signed out
  const clerk = !!me.clerk;
  const gone = useCallback(() => {
    if (clerk) leave();
    onSignedOut();
  }, [clerk, onSignedOut]);
  const signOut = useCallback(async () => {
    if (clerk) leave();
    try {
      await api.signOut();
    } catch {
      /* signed out either way, as far as this page goes */
    }
    onSignedOut();
  }, [clerk, onSignedOut]);

  // what Settings and its sections read (lib/account.ts), provided once here
  const account = useMemo<AccountSettings>(() => ({
    minutes, back,
    sky: { value: sky, choose: (s) => void chooseSky(s), error: skyError },
    autoRecord: { value: autoRecord, choose: (on) => void chooseAutoRecord(on), error: autoRecordError },
  }), [minutes, back, sky, chooseSky, skyError, autoRecord, chooseAutoRecord, autoRecordError]);

  // what the first screen's request reads (lib/start.ts)
  const startValue = useMemo<Start>(() => ({
    info: start, starting: start === null, onCoach: (slug) => void chooseCoach(slug), coachError,
    loadError: startError, onRetry: reloadStart,
  }), [start, chooseCoach, coachError, startError, reloadStart]);

  return (
    <AccountContext.Provider value={account}>
      <StartContext.Provider value={startValue}>
        <div className="app">
          <Sky kind={sky} busy={working} />
          <div className="work" data-page={page}>
            <header className="work-top">
              <Mark />
              <span className="top-gap" />
              {conv && page === "chat" && <Button variant="header" className="new fresh" aria-label="New workout" title="New workout" onClick={reset} disabled={working || approving}>
                <Icon name="plus" size="md" heavy />
                <span className="top-label">New workout</span>
              </Button>}
              {PAGES.filter((p) => !p.admin || me.admin).map((p) => (
                <Button key={p.id} ref={(el) => { pageButtons.current.set(p.id, el); }} variant="header" className="new page-toggle"
                  pressed={page === p.id} title={p.title} aria-label={p.label} onClick={() => toggle(p.id)}>
                  <Icon name={p.icon} size="base" />
                  <span className="top-label">{p.label}</span>
                </Button>
              ))}
              {left !== null && (
                <Button variant="header" className="minutes-chip" title="Your minutes: add more, and see what was used"
                  aria-label={`${left} ${left === 1 ? "minute" : "minutes"} left`} onClick={openMinutes}>
                  {left} min
                </Button>
              )}
              <Button ref={gear} variant="header" className="icon" aria-label="Settings" title="Settings"
                aria-expanded={drawer} aria-controls="ctx" onClick={() => setDrawer((d) => !d)}>
                <Icon name="gear" size="lg" />
              </Button>
            </header>
            {page === "logs" && <Beside key="logs" what="Logs"><Logs onClose={() => go("chat")} /></Beside>}
            {page === "admin" && me.admin && <Beside key="admin" what="Admin"><AdminPage onClose={() => go("chat")} /></Beside>}
            {page === "coaches" && <Beside key="coaches" what="Coaches"><CoachesPage onClose={() => go("chat")} /></Beside>}
            {/* an earlier day's conversation shows as history; the next message starts a new one */}
            <Boundary what="The chat"><Chat lines={conv?.lines ?? []} working={working} approving={approving} steps={steps} plan={plan} error={error}
              noMinutes={noMinutes} onGetMinutes={openMinutes}
              onSend={send} onStop={halt} coachBar={coachBar}
              first={{
                waiting: waiting && !conv ? { offer: !!waiting.offer, later: toSchedule(waiting), at: waiting.updated_at } : null, onResume: resume,
              }}
              offers={{
                offer: !working ? conv?.offer ?? null : null, onRecord: record,
                later: conv && conv.state !== "failed" ? conv.later ?? null : null, scheduled: conv?.state === "scheduled",
                onSchedule: schedule, onCancel: cancel,
              }} /></Boundary>
          </div>
          <Settings username={me.username} version={me.version} open={drawer} onClose={closeDrawer}
            onSignOut={signOut} onDeleted={gone} returnFocus={gear} goTo={goTo} clerkLinked={!!me.clerk_linked} />
        </div>
      </StartContext.Provider>
    </AccountContext.Provider>
  );
}
