import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import type { StartCoach, StartInfo } from "../lib/api";
import { NO_START, StartContext, type Start } from "../lib/start";
import { CoachesPage } from "./Coaches";

const coaches: StartCoach[] = [
  { slug: "coach-reed-fish", name: "Coach Reed", first: "Reed", service: "fish", service_name: "Fish Audio", ready: true, own: false, current: false },
  { slug: "coach-nolan-gemini", name: "Coach Nolan", first: "Nolan", service: "gemini", service_name: "Gemini", ready: true, own: false, current: true },
  { slug: "coach-owen-inworld", name: "Coach Owen", first: "Owen", service: "inworld", service_name: "Inworld", ready: false, own: false, current: false },
  { slug: "coach-nora-openrouter", name: "Coach Nora", first: "Nora", service: "openrouter", service_name: "OpenRouter", ready: false, own: false,
    current: false, tone: "Direct and precise.", sample: true, powered_by: "ElevenLabs" },
];

type Given = { coaches: StartCoach[] | null; onCoach: (slug: string) => void; onClose: () => void; loadError?: string | null;
  onRetry?: () => void; error?: string | null };

/** The page as the signed-in page gives it its coaches (lib/start.ts). */
const page = (over: Partial<Given> = {}) => {
  const props: Given = { coaches, onCoach: vi.fn(), onClose: vi.fn(), ...over };
  const start: Start = { ...NO_START, info: props.coaches ? { ...START, coaches: props.coaches } : { ...START, coaches: [] },
    onCoach: props.onCoach, coachError: props.error ?? null, loadError: props.loadError ?? null, onRetry: props.onRetry };
  render(<StartContext.Provider value={start}><CoachesPage onClose={props.onClose} /></StartContext.Provider>);
  return props;
};

const START: StartInfo = { coaches: [], kits: [], minutes: 25, limits: [], last: null, setup_quick: false };

/** The names as they're drawn, line by line. */
const lines = () => screen.getAllByRole("list").map((ul) => within(ul).getAllByRole("listitem").map((li) => li.querySelector(".cg-word")?.textContent));
const stage = () => screen.getByRole("region", { name: /, on stage$/ });

// jsdom's media elements don't play: a tap on a name plays its sample, so this stands in
let play: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  play?.mockRestore();
  play = vi.spyOn(HTMLMediaElement.prototype, "play").mockImplementation(() => Promise.resolve());
});

describe("the Coaches page", () => {
  it("a failed load says so with Try again", () => {
    const onRetry = vi.fn();
    page({ coaches: null, loadError: "Couldn't load your coaches.", onRetry });
    expect(screen.getByRole("alert")).toHaveTextContent("Couldn't load your coaches.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalled();
  });

  it("a tap puts a coach on the stage and plays their sample; Choose chooses", () => {
    const p = page({ coaches: [...coaches, { ...coaches[3], slug: "coach-tess-openrouter", first: "Tess", name: "Coach Tess", ready: true }] });
    expect(screen.getByRole("button", { name: "Hear Coach Nolan" })).toHaveAttribute("aria-pressed", "true");
    expect(play).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Hear Coach Tess" }));
    expect(screen.getByRole("button", { name: "Hear Coach Tess" })).toHaveAttribute("aria-pressed", "true");
    expect(play).toHaveBeenCalled();
    expect(p.onCoach).not.toHaveBeenCalled();   // hearing never chooses
    fireEvent.click(within(stage()).getByRole("button", { name: "Make Tess my coach" }));
    expect(p.onCoach).toHaveBeenCalledWith("coach-tess-openrouter");
  });

  it("the coaches that can speak in lines, the women's voices then the men's, each A to Z, and who makes the voices at the foot", () => {
    const gem = (first: string, gender: "f" | "m", current = false): StartCoach => ({
      slug: `coach-${first.toLowerCase()}-openrouter`, name: `Coach ${first}`, first, service: "openrouter",
      service_name: "OpenRouter", ready: true, own: false, current, sample: true, powered_by: "Google Gemini", gender,
      tone: `${first} talks like this.` });
    const p = page({ coaches: [gem("Cole", "m"), gem("Ruth", "f"), gem("Ana", "f", true), gem("Ben", "m"),
      { ...gem("Dora", "f"), ready: false }, { ...gem("Zed", "m"), own: true }] });
    // the listener's own first; one that can't speak isn't listed; no line is labelled
    expect(lines()).toEqual([["Zed"], ["Ana", "Ruth"], ["Ben", "Cole"]]);
    expect(screen.queryByText(/^(Women|Men)$/)).toBeNull();
    expect(screen.getByTitle("Your coach")).toBeInTheDocument();   // the mark on the name of the coach coaching you
    expect(stage()).toHaveAccessibleName("Coach Ana, on stage");
    expect(within(stage()).getByText("Ana talks like this.", { exact: false })).toBeInTheDocument();   // how the coach on stage talks
    expect(within(stage()).getByText(/Coaching you now/)).toBeInTheDocument();
    expect(within(stage()).queryByText(/OpenRouter/)).toBeNull();
    expect(screen.getByText("Voices by Google Gemini, through OpenRouter")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Hear Coach Ruth" }));
    expect(play).toHaveBeenCalled();
    expect(lines()).toEqual([["Zed"], ["Ana", "Ruth"], ["Ben", "Cole"]]);   // hearing a coach moves no name
    expect(within(stage()).getByText("Ruth talks like this.", { exact: false })).toBeInTheDocument();
    fireEvent.click(within(stage()).getByRole("button", { name: "Make Ruth my coach" }));
    expect(p.onCoach).toHaveBeenCalledWith("coach-ruth-openrouter");
    fireEvent.click(screen.getByRole("button", { name: "Close, back to the chat" }));
    expect(p.onClose).toHaveBeenCalled();
  });
});
