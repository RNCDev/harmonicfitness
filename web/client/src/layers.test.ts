// How the client's folders may lean on each other: lib/ (logic) and ui/ (shared pieces) never reach into a page;
// a page (zones/) may show another page's component, but takes no helper from it; and the few things every page
// needs (reduced motion, sign-out) live in one place each.
import { describe, expect, it } from "vitest";

const SOURCES = import.meta.glob(["./**/*.{ts,tsx}", "!./**/*.test.{ts,tsx}"], { query: "?raw", import: "default", eager: true }) as Record<string, string>;

/** Each import's source path and the names it takes (types included, flagged). */
function imports(src: string): { from: string; names: { name: string; type: boolean }[] }[] {
  const out: { from: string; names: { name: string; type: boolean }[] }[] = [];
  for (const m of src.matchAll(/import\s+(type\s+)?\{([^}]*)\}\s+from\s+"([^"]+)"/g)) {
    const all = !!m[1];
    const names = m[2].split(",").map((n) => n.trim()).filter(Boolean).map((n) => {
      const type = all || n.startsWith("type ");
      return { name: n.replace(/^type\s+/, "").split(/\s+as\s+/)[0], type };
    });
    out.push({ from: m[3], names });
  }
  return out;
}

const isZone = (path: string) => path.startsWith("./zones/");
/** An import of a page: from a page, any sibling ("./Starter"); from anywhere else, a path through zones/. */
const takesFromAPage = (path: string, from: string) => (isZone(path) ? from.startsWith("./") : /(^|\/)zones\//.test(from));

describe("the client's layers", () => {
  it("lib/ and ui/ never import a page", () => {
    const bad = Object.entries(SOURCES).filter(([p]) => p.startsWith("./lib/") || p.startsWith("./ui/"))
      .flatMap(([p, src]) => imports(src).filter((i) => /zones\//.test(i.from)).map((i) => `${p} ← ${i.from}`));
    expect(bad).toEqual([]);
  });

  it("lib/ never imports ui/: a type both need lives in lib/", () => {
    const bad = Object.entries(SOURCES).filter(([p]) => p.startsWith("./lib/"))
      .flatMap(([p, src]) => imports(src).filter((i) => /(^|\/)ui\//.test(i.from)).map((i) => `${p} ← ${i.from}`));
    expect(bad).toEqual([]);
  });

  it("a page takes only components and types from another page", () => {
    const bad: string[] = [];
    for (const [p, src] of Object.entries(SOURCES)) {
      for (const i of imports(src).filter((i) => takesFromAPage(p, i.from))) {
        for (const n of i.names) if (!n.type && !/^[A-Z]/.test(n.name)) bad.push(`${p} ← ${n.name} from ${i.from}`);
      }
    }
    expect(bad).toEqual([]);
  });

  it("asks about reduced motion in one place", () => {
    const where = Object.entries(SOURCES).filter(([, src]) => src.includes("prefers-reduced-motion")).map(([p]) => p);
    expect(where).toEqual(["./lib/motion.ts"]);
  });

  it("keeps every file in its folder: pages in zones/, shared pieces in ui/, logic in lib/", () => {
    // brand.ts is the mark's shapes, written by assets/brand/make.py beside Mark.tsx, which draws them
    const bad = Object.keys(SOURCES).filter((p) => !["./main.tsx", "./App.tsx", "./test-setup.ts", "./ui/brand.ts"].includes(p)
      && !(p.endsWith(".tsx") ? /^\.\/(zones|ui)\//.test(p) : /^\.\/lib\//.test(p)));
    expect(bad).toEqual([]);
  });

  it("draws every button outside ui/ through Button, and keeps the shared looks (a button's, a shared piece's) in ui/", () => {
    // the custom widgets, each with a look of its own: a request's blank, a picker's option, the body chart's dots.
    // This list only shrinks.
    const CUSTOM = /^(slot|opt|bdot)$/;
    const bad = Object.entries(SOURCES).filter(([p]) => !p.startsWith("./ui/")).flatMap(([p, src]) =>
      [...src.matchAll(/<button\b[^>]*/g)].map((m) => m[0])
        .filter((tag) => !CUSTOM.test(tag.match(/className=(?:"|\{`)([\w-]+)/)?.[1] ?? ""))
        .map((tag) => `${p}: ${tag.slice(0, 60)}`));
    expect(bad).toEqual([]);

    // no element outside ui/ takes a button's look (Button's), or a shared piece's: a settings section, a page's
    // header, the level cards, a failed load, a quiet line (Note's, by its name or the ones it replaced). A link or a file picker drawn as a button is ui/ActionLink.tsx's.
    const LOOKS = /<(?!Button\b)\w+\b[^>]*className=(?:"|\{`)[^"`]*(?<![\w-])(go|quiet|act|top-btn|tile|close-btn|cx-sec|page-top|level-card|failed|note|cx-s|hint)(?![\w.-])/;
    expect(Object.entries(SOURCES).filter(([p, src]) => !p.startsWith("./ui/") && LOOKS.test(src)).map(([p]) => p)).toEqual([]);
  });

  it("uses a Button with no look of its own (bare) only for the one-of-a-kind widgets", () => {
    // This list only shrinks: a look used twice is a variant (ui/Button.tsx).
    const BARE = /^(else-a|cg-nm|photo-add|photo-drop|resume|logs-toggle|rate-btn|prog-move|set-tab)$/;
    const bad = Object.entries(SOURCES).filter(([p]) => p !== "./ui/Button.tsx").flatMap(([p, src]) =>
      [...src.matchAll(/variant="bare"(?:\s+className=(?:"|\{`|\{cx\(")([\w-]+))?/g)].filter((m) => !BARE.test(m[1] ?? "")).map((m) => `${p}: ${m[0]}`));
    expect(bad).toEqual([]);
  });

  it("copies to the clipboard, and draws a choice of one, in one place each", () => {
    const where = (re: RegExp) => Object.entries(SOURCES).filter(([, src]) => re.test(src)).map(([p]) => p);
    expect(where(/navigator\.clipboard/)).toEqual(["./ui/CopyLine.tsx"]);
    expect(where(/role="radio(?:group)?"\s*(?!,)[^)]*$/m).filter((p) => p !== "./ui/Button.tsx")).toEqual(["./ui/ChoiceCards.tsx"]);
  });

  it("gives every load its words for a failure: an empty one reads as no failure, and the page waits for ever", () => {
    const bad = Object.entries(SOURCES).filter(([, src]) => /useResource\([^;]*,\s*""\s*[,)]/.test(src)).map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("says a failure's fallback words in lib/messages.ts alone", () => {
    const bad = Object.entries(SOURCES).filter(([p, src]) => p !== "./lib/messages.ts" && /["'`]Couldn't /.test(src))
      .map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("says what's loading through Notice or Loadable: no page marks its own busy line", () => {
    const bad = Object.entries(SOURCES).filter(([p, src]) => !p.startsWith("./ui/") && /<(p|span|div)\b[^>]*aria-busy=/.test(src)
      && !/<div className="app" aria-busy="true">/.test(src.match(/<(p|span|div)\b[^>]*aria-busy=[^>]*>/)?.[0] ?? ""))
      .map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("writes no loading line of its own: a page's \"Loading…\" goes through Notice or Loadable", () => {
    // the words, not only the attribute: a plain element that opens with "Loading" is a busy line no screen reader
    // hears as one. App.tsx's first screen, before the app exists, says it for screen readers alone.
    const bad = Object.entries(SOURCES).filter(([p, src]) => p !== "./App.tsx" && /<(p|span|div)\b[^>]*>\s*Loading/.test(src))
      .map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("names what a submit button is doing while it waits (busyLabel), not just its dots", () => {
    // a tag's attributes run to the first ">" that isn't an arrow's
    const tags = (src: string) => [...src.matchAll(/<Button\b(?:[^>]|=>)*>/g)].map((m) => m[0]);
    const bad = Object.entries(SOURCES).flatMap(([p, src]) => tags(src)
      .filter((t) => /type="submit"/.test(t) && /\bbusy=/.test(t) && !/\bbusyLabel=/.test(t))
      .map((t) => `${p}: ${t.slice(0, 70)}`));
    expect(bad).toEqual([]);
  });

  it("draws icons at their named sizes (ui/icons.tsx), never a size or weight typed in", () => {
    const bad = Object.entries(SOURCES).filter(([, src]) => /<Icon\b[^>]*\b(?:size=\{\s*\d|weight=)/.test(src)).map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("writes numbers, prices, dates and times in lib/format.ts alone", () => {
    const bad = Object.entries(SOURCES).filter(([p, src]) => p !== "./lib/format.ts" && /\.toLocale\w*\(/.test(src))
      .map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("loads data through lib/: no page keeps its own still-mounted flag, or asks the server in a bare effect", () => {
    const FLAG = /\b(?:let|const)\s+(?:live|alive|mounted)\b(?:\s*=\s*(?:true|useRef\(\s*true\s*\)))?/;
    const BARE = /useEffect\(\s*\(\)\s*=>\s*\{?\s*api\.\w+\(/;
    const bad = Object.entries(SOURCES).filter(([p, src]) => !p.startsWith("./lib/") && (FLAG.test(src) || BARE.test(src)))
      .map(([p]) => p);
    expect(bad).toEqual([]);
  });

  it("leaves a lost session to api.ts: no page calls back to sign out on NotSignedIn", () => {
    const bad = Object.entries(SOURCES).filter(([, src]) => /instanceof NotSignedIn\)\s*(return\s+)?on\w+\(/.test(src))
      .map(([p]) => p);
    expect(bad).toEqual([]);
  });
});
