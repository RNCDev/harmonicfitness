// The listener's own settings that the page around Settings keeps: the minutes (the header shows what's left), the
// background (the sky draws behind every page) and recording without asking (the chat reads it). The signed-in page
// provides them once; the Settings drawer and its sections read them here instead of taking each as a prop. A part
// left out is a section Settings doesn't show.
import { createContext, useContext } from "react";
import type { Minutes } from "./useMinutes";
import type { SkyKind } from "../ui/Sky";

/** A setting that switches at once and saves behind (useSaved): its value, choosing another, and why the last
 * choice didn't hold. */
export type Saved<T> = { value: T; choose: (v: T) => void; error: string | null };

export type AccountSettings = {
  minutes?: Minutes;
  /** How the listener just came back from the checkout page, said once in the minutes section. */
  back?: "bought" | "cancelled" | null;
  sky?: Saved<SkyKind>;
  autoRecord?: Saved<boolean>;
};

export const AccountContext = createContext<AccountSettings>({});

export const useAccount = () => useContext(AccountContext);
