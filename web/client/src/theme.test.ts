// The stylesheet keeps to its tokens. theme.css is the list of parts (styles/*.css); every rule here holds for each
// part, and for the docs pages' docs.css: no colour typed in by hand and no tint mixed in a rule, colours only by their
// role, no token used that tokens.css doesn't define, no type size, spacing or control size typed in pixels, line
// heights, opacities, durations and focus rings only from their tokens, lines drawn with the line tokens, layout widths
// from their tokens, corners only from the corner tokens, the four breakpoints, and no hover look on a disabled
// control. docs/tokens.css is a copy of tokens.css, and the style guide's swatches show its colours.
// The web player page (tools/webcopy.py) inlines tokens.css and keeps to it by hand: this test does not read it.
import { describe, expect, it } from "vitest";
import theme from "./theme.css?raw";
import tokens from "./tokens.css?raw";
import docsCss from "../../../docs/docs.css?raw";
import docsTokens from "../../../docs/tokens.css?raw";
import styleGuide from "../../../docs/style-guide.html?raw";

const PARTS = import.meta.glob("./styles/*.css", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const SCRIPTS = import.meta.glob(["./**/*.{ts,tsx}", "!./**/*.test.{ts,tsx}"], { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const strip = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");
const DOCS = "docs/docs.css";
const each = [...Object.entries(PARTS), [DOCS, docsCss] as [string, string]].map(([path, css]) => [path, strip(css)] as const);
/** What each part breaks of one rule: "part: what", so a failure says where. */
const broken = (find: (css: string) => string[]) => each.flatMap(([p, css]) => find(css).map((x) => `${p}: ${x}`));
const all = (re: RegExp) => (css: string) => css.match(re) ?? [];

describe("theme.css", () => {
  it("imports the tokens first, then every part in styles/, and holds no rules of its own", () => {
    const css = strip(theme).trim();
    expect(css.startsWith('@import "./tokens.css";')).toBe(true);
    const imported = [...css.matchAll(/@import "\.\/(styles\/[\w-]+\.css)";/g)].map((m) => `./${m[1]}`);
    expect(imported.sort()).toEqual(Object.keys(PARTS).sort());
    expect(css.replace(/@import "[^"]+";/g, "").trim()).toBe("");
  });

  it("types in no colour and mixes no tint, uses only tokens tokens.css defines, and names each colour by its role", () => {
    expect(broken(all(/#[0-9a-fA-F]{3,8}\b/g))).toEqual([]);
    expect(broken(all(/\brgba?\(|\bhsla?\(/g))).toEqual([]);
    expect(broken(all(/color-mix\(/g))).toEqual([]);

    const defined = new Set([...strip(tokens).matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]));
    // set on the element by its component (a seek's fill, a section's room, the sky's period), or by the style guide's
    // markup (a swatch's colour)
    const inline = new Set(["--done", "--hold", "--drift", "--s"]);
    expect(broken((css) => {
      const local = new Set([...css.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]));
      return [...new Set([...css.matchAll(/var\((--[\w-]+)/g)].map((m) => m[1]))]
        .filter((t) => !defined.has(t) && !local.has(t) && !inline.has(t));
    })).toEqual([]);

    // the palette is tokens.css's own, never a rule's
    const PALETTE = new RegExp(`var\\(--(${[...strip(tokens).slice(0, strip(tokens).indexOf("--hover:"))
      .matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1].slice(2)).join("|")})\\)`, "g");
    expect(PALETTE.source).toContain("selected");   // every colour named before the tints is the palette
    // a stylesheet's own :root names its roles from the palette, as tokens.css does; its rules use the roles
    const rules = (css: string) => css.replace(/:root\s*\{[^}]*\}/g, "");
    expect(broken((css) => rules(css).match(PALETTE) ?? [])).toEqual([]);
  });

  it("types no font size: the type scale's tokens, or a size relative to the text around it", () => {
    expect(broken(all(/font(?:-size)?:[^;}]*?(?:\b\d+(?:\.\d+)?px|clamp\()/g))).toEqual([]);
  });

  it("types no spacing in pixels: the space scale's tokens (a hairline, or a negative nudge, may be typed)", () => {
    const SPACING = /(?:^|[;{\s])(?:padding|margin|gap|row-gap|column-gap|inset|top|left|right|bottom)[\w-]*\s*:([^;}]*)/g;
    expect(broken((css) => [...css.matchAll(SPACING)].flatMap((m) =>
      (m[1].match(/(?<![\w.-])\d+px/g) ?? []).filter((v) => parseInt(v, 10) > 2)))).toEqual([]);
  });

  it("draws every line, ring and lift from the tokens: a geometry and a colour, never typed", () => {
    // each part of a shadow is a token (a geometry, then its colour, or transparent as a glow fades), or none
    expect(broken((css) => (css.match(/box-shadow:[^;}]+/g) ?? []).map((d) => d.trim())
      .filter((d) => !d.replace(/^box-shadow:/, "").split(",")
        .every((part) => /^\s*(none|(var\(--[\w-]+\)\s*)+(transparent)?)\s*$/.test(part))))).toEqual([]);
  });

  it("sets weights and layers only from their tokens", () => {
    expect(broken(all(/font-weight:\s*\d+/g))).toEqual([]);
    expect(broken(all(/font:\s*\d{3}\b/g))).toEqual([]);
    expect(broken(all(/z-index:\s*-?\d+/g))).toEqual([]);
  });

  it("sizes a control only by the size tokens (a hairline, a small mark under 16px, or a layout width may be typed)", () => {
    const SIZE = /(?:^|[;{\s])(?:width|height|min-width|min-height)\s*:([^;}]*)/g;
    expect(broken((css) => [...css.matchAll(SIZE)].flatMap((m) =>
      (m[1].match(/(?<![\w.-])\d+px/g) ?? []).filter((v) => parseInt(v, 10) >= 16 && parseInt(v, 10) <= 64)))).toEqual([]);
  });

  it("sets line height, opacity, motion and focus only from their tokens", () => {
    // a line's height may also match a control's, so a label sits level with the dot beside it
    expect(broken(all(/line-height:(?!\s*(?:var\(--(?:lh-[\w-]+|chip|control)\)|inherit|normal))[^;}]+/g))).toEqual([]);
    expect(broken(all(/font:[^;}]*\/\s*[\d.]+/g))).toEqual([]);
    expect(broken(all(/opacity:(?!\s*(?:0|1|var\(--(?:o-[\w-]+|disabled)\))\s*(?:[;}!]|$))[^;}]+/g))).toEqual([]);
    expect(broken((css) => (css.match(/(?:transition|animation)[\w-]*:[^;}]+/g) ?? [])
      .flatMap((d) => (d.match(/(?<![\w.-])\d*\.?\d+m?s\b/g) ?? []).filter((t) => t !== ".01ms")))).toEqual([]);
    expect(broken(all(/outline-offset:(?!\s*var\(--focus-(?:offset|inset)\))[^;}]+/g))).toEqual([]);
    expect(broken(all(/outline:\s*\d+px solid[^;}]*/g))).toEqual([]);
  });

  it("gives every control drawn under a fingertip's size a full tap area on a touch screen", () => {
    // the rule in primitives.css that grows a small control's tap area to --hit
    const prim = strip(PARTS["./styles/primitives.css"]);
    const coarse = prim.slice(prim.indexOf("@media (pointer: coarse)"));
    const grown = new Set([...coarse.slice(0, coarse.indexOf("}")).matchAll(/\.([\w-]+)/g)].map((m) => m[1]));
    // what's sized below --hit but isn't tapped alone: a text field (40px, set by --control), the seek line, the body
    // chart's dots and rows (request.css grows its own), and the switch inside its whole-row label
    // and, on the docs pages, the demo card's play circle, which the whole card around it answers
    const OWN = /^(input|seek|bdot|barea|switch|btn)$/;
    const SMALL = /(?:^|[;{\s])(?:width|height|min-height)\s*:\s*var\(--(?:control|control-sm|chip)\)/;
    const small = each.flatMap(([p, css]) => [...css.matchAll(/([^{}@]+)\{([^{}]*)\}/g)]
      .filter((m) => SMALL.test(m[2]))
      // the element sized is the selector's last part; one with no class there (a textarea) is a text field
      .flatMap((m) => m[1].split(",").map((s) => s.trim().split(/[\s>+~]+/).pop()!.match(/^\.([\w-]+)/)?.[1] ?? "")
        .filter(Boolean)
        .filter((c) => !OWN.test(c) && !grown.has(c)).map((c) => `${p}: .${c}`)));
    expect(small).toEqual([]);
  });

  it("draws \"this one\" (pressed, or a radio chosen) in primitives.css alone, in its two looks", () => {
    // a page may set a pressed or chosen control's colour or fill (a rating is a value, filled), never its ring
    // (the forced-colours block in primitives.css draws them as outlines, so it's primitives.css's too)
    expect(broken((css) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
      .filter((m) => /\[aria-(?:pressed|checked)="true"\]/.test(m[1]) && /box-shadow:(?!\s*none\b)/.test(m[2]))
      .map((m) => m[1].trim().split("\n").pop()!.trim()))
      .filter((x) => !x.startsWith("./styles/primitives.css:"))).toEqual([]);
  });

  it("draws lines, rings and focus again where Windows' high contrast drops every shadow", () => {
    const prim = strip(PARTS["./styles/primitives.css"]);
    const block = prim.slice(prim.indexOf("@media (forced-colors: active)"));
    expect(block.length).toBeGreaterThan(0);
    expect(block).toContain(":focus-visible");
    expect(block).toContain("var(--hc-line)");
    expect(block).toContain("var(--hc-focus)");
  });

  it("rounds corners only by the corner tokens (or a circle)", () => {
    expect(broken((css) => (css.match(/border-radius:\s*[^;}]+/g) ?? []).map((d) => d.trim())
      .filter((d) => !/^border-radius:\s*(var\(--radius-(control|sheet|pill)\)|50%|inherit)$/.test(d)))).toEqual([]);
  });

  it("changes layout only at the four breakpoints tokens.css names", () => {
    expect(broken((css) => [...css.matchAll(/@media[^{]*?\((?:max|min)-width:\s*(\d+)px\)/g)].map((m) => m[1])
      .filter((w) => !["480", "640", "760", "1000"].includes(w)))).toEqual([]);
    // and the script never asks how wide the window is: the layout is the stylesheet's alone
    const asking = Object.entries(SCRIPTS).filter(([, src]) => /matchMedia\(\s*["'`]\((?:max|min)-width/.test(src))
      .map(([p]) => p);
    expect(asking).toEqual([]);
  });

  it("never gives a disabled control a hover look, and lifts on hover only where a pointer hovers", () => {
    const LINKS = /^(a|a\.[\w-]+)$/;   // links can't be disabled
    // the docs pages have no control to switch off: their hovers are links and cards
    const broken = (find: (css: string) => string[]) => each.filter(([p]) => p !== DOCS).flatMap(([p, css]) => find(css).map((x) => `${p}: ${x}`));
    expect(broken((css) => {
      const outside = css.replace(/@media \(hover: hover\)\s*\{(?:[^{}]*\{[^{}]*\})*\s*\}/g, "");
      return (outside.match(/[^{},]*:hover[^{,]*/g) ?? []).map((s) => s.trim())
        .filter((s) => !/:hover:not\(:disabled\)/.test(s) && !LINKS.test(s.split(":hover")[0].trim()));
    })).toEqual([]);
  });

  it("draws a line with the line tokens, never a border (a table's cells and a rule excepted, where a shadow can't)", () => {
    expect(broken((css) => [...css.matchAll(/([^{}]+)\{[^}]*\bborder(?:-(?:top|bottom|left|right))?:\s*[12]px solid/g)]
      .map((m) => m[1].trim()).filter((sel) => !/(^|[\s,(>])(hr|th|td)\b/.test(sel))
      .map((sel) => sel.split("\n").pop()!.trim()))).toEqual([]);
  });

  it("caps a layout's width with its token, not pixels, and a measure of text with its own", () => {
    // a width of more than a control's: a column, a panel, a player (the docs' own page width is theirs)
    expect(broken((css) => [...css.matchAll(/(?:^|[;{\s])(?:max-)?width\s*:([^;}]*)/g)]
      .flatMap((m) => (m[1].match(/(?<![\w.-])\d+px/g) ?? []).filter((v) => parseInt(v, 10) > 400)))).toEqual([]);
    // and in em or rem: a measure (--measure and its kin) or a layout width; a short one (a label's few words) may be typed
    expect(broken((css) => [...css.matchAll(/(?:^|[;{\s])(?:max-)?width\s*:([^;}]*)/g)]
      .flatMap((m) => (m[1].match(/(?<![\w.-])\d*\.?\d+r?em\b/g) ?? []).filter((v) => parseFloat(v) > 20)))).toEqual([]);
  });
});

describe("the tokens", () => {
  const value = new Map([...strip(tokens).matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
  const hex = (name: string): string => {
    const v = value.get(name) ?? "";
    return v.startsWith("var(") ? hex(v.slice(4, -1)) : v;
  };
  const light = (name: string) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex(name).slice(i, i + 2), 16) / 255)
      .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };

  it("draw the line that shows a control at 3:1 or more on every surface (WCAG 1.4.11)", () => {
    for (const on of ["--surface", "--surface-drawer", "--surface-raised", "--surface-2"]) {
      const [a, b] = [light("--border-control"), light(on)].sort((x, y) => y - x);
      expect((a + 0.05) / (b + 0.05), on).toBeGreaterThanOrEqual(3);
    }
  });

  it("draw the focus ring in a role, never a palette colour", () => {
    expect(value.get("--focus-ring")).toContain("var(--text)");
    expect(value.get("--focus-ring-inset")).toContain("var(--text)");
  });
});

describe("the docs pages' copy of the tokens", () => {
  it("is tokens.css exactly", () => {
    expect(docsTokens).toBe(tokens);
  });

  it("shows in the style guide only colours tokens.css defines", () => {
    const defined = new Set([...strip(tokens).matchAll(/--[\w-]+:\s*(#[0-9A-Fa-f]{6})\b/g)].map((m) => m[1].toUpperCase()));
    const shown = [...styleGuide.matchAll(/#[0-9A-Fa-f]{6}\b/g)].map((m) => m[0].toUpperCase());
    expect(shown.length).toBeGreaterThan(0);
    expect(shown.filter((h) => !defined.has(h))).toEqual([]);
  });
});
