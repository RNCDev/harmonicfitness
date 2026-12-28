// An address or a key to copy: the text itself, Copy beside any other actions on it (`children`), and what happened.
// Where the browser won't let the page copy, the text is selected and the page says so, so a key shown only once is
// never lost to a button that did nothing.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Button } from "./Button";
import { Notice } from "./Notice";

export function CopyLine({ value, label, children }: { value: string; label: string; children?: ReactNode }) {
  /** null until Copy is pressed; then whether the clipboard took it. */
  const [copied, setCopied] = useState<boolean | null>(null);
  const text = useRef<HTMLElement>(null);
  useEffect(() => setCopied(null), [value]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      setCopied(false);
      if (text.current) window.getSelection?.()?.selectAllChildren(text.current);
    }
  }
  return (
    <>
      <p className="link"><code ref={text}>{value}</code></p>
      <div className="act-row">
        <Button onClick={() => void copy()}>{copied ? "Copied" : label}</Button>
        {children}
      </div>
      <Notice>{copied === false && "This browser didn't let the page copy. It's selected: copy it from there."}</Notice>
    </>
  );
}
