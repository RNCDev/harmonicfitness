// Which of a panel's sections shows (the Settings drawer's tabs), and which have been seen: a section's box mounts,
// and loads what it needs, the first time the open drawer shows it, then stays (so nothing reloads as tabs change,
// or as the drawer slides out). The panel provides the shown section's id; ui/Section.tsx hides every other one.
import { createContext, useContext, useEffect, useState } from "react";

/** The shown section's id; null outside a panel of tabs, where every section shows. */
export const ShownSection = createContext<string | null>(null);
export const useShownSection = () => useContext(ShownSection);

/** Whether a section has been shown while its panel was open: `now` is the section shown now, or null while closed. */
export function useSeen(now: string | null): (id: string) => boolean {
  const [seen, setSeen] = useState<ReadonlySet<string>>(() => new Set(now ? [now] : []));
  useEffect(() => {
    if (now && !seen.has(now)) setSeen((s) => new Set(s).add(now));
  }, [now, seen]);
  return (id) => id === now || seen.has(id);
}
