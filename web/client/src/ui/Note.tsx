// A quiet line of explanation, under a heading, a control or a figure: two sizes and two greys, and no other look for
// one. Notice is for what the page says back (an error, something saved), which a screen reader is told; this isn't.
import type { HTMLAttributes, ReactNode } from "react";
import { cx } from "../lib/cx";

export function Note({ size = "md", tone = "soft", as: Tag = "p", className, children, ...rest }: HTMLAttributes<HTMLElement> & {
  size?: "sm" | "md"; tone?: "soft" | "muted";
  /** `span` where a paragraph can't go: inside a table's heading. */
  as?: "p" | "span"; children: ReactNode;
}) {
  return <Tag className={cx("note", size === "sm" && "sm", tone === "muted" && "muted", className)} {...rest}>{children}</Tag>;
}
