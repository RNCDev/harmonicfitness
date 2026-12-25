import { beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Logs } from "./Logs";
import { arrange } from "../../lib/arrange";
import { api, ApiError, type Workout } from "../../lib/api";

vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, api: { workouts: vi.fn(), workoutScript: vi.fn(), workoutFeedback: vi.fn(),
    rateWorkout: vi.fn(), deleteWorkout: vi.fn() } };
});

const m = api as unknown as Record<"workouts" | "workoutScript" | "workoutFeedback" | "rateWorkout" | "deleteWorkout",
  ReturnType<typeof vi.fn>>;

const W = (over: Partial<Workout>): Workout => ({ n: 1, date: "2026-10-30", minutes: 15, kit: "home", coach: "Coach Reed",
  format: "intervals", movements: ["easy spin", "seated climb"], topics: "Sixers", build_id: "aaa111", feedback: [],
  rating: null, has_script: true, ...over });
const LIST = [W({}), W({ n: 2, date: "2026-10-29", minutes: 25, format: "circuit", kit: "gym", build_id: "bbb222",
  movements: ["goblet squat"], rating: "positive", feedback: ["loved it"] }),
  W({ n: 3, date: "2026-10-28", minutes: 10, build_id: null, rating: "negative", has_script: false })];

beforeEach(() => {
  vi.clearAllMocks();
  m.workouts.mockResolvedValue(LIST);
  m.workoutScript.mockResolvedValue("Evening. Fifteen minutes on the bike.");
  for (const k of ["workoutFeedback", "rateWorkout", "deleteWorkout"] as const) m[k].mockResolvedValue(undefined);
});

const cards = () => screen.getAllByRole("listitem").filter((li) => li.classList.contains("logs-card"));
/** Open a workout's line to its details. */
const open = (card: HTMLElement) => fireEvent.click(card.querySelector(".logs-toggle")!);

describe("the Logs page", () => {
  it("lays a recording out by exercise: says what's on, and a scrub before it has loaded lands there once it has", async () => {
    const steps = [{ at: 0, kind: "talk", part: "work" }, { at: 60, kind: "movement", part: "warm-up", what: "Inchworm" },
      { at: 120, kind: "movement", part: "work", what: "Split squat" }, { at: 170, kind: "rest", part: "work" },
      { at: 200, kind: "movement", part: "work", what: "Split squat" }] as const;
    const timeline = { exact: true, seconds: 300, steps: [...steps] };
    const load = vi.spyOn(HTMLMediaElement.prototype, "load").mockImplementation(() => {});
    m.workouts.mockResolvedValue([W({ timeline, audio: { id: "m-1", name: "Workout", expires_at: null } }),
      W({ n: 2, build_id: "bbb222", timeline })]);
    render(<Logs onClose={() => {}} />);
    await waitFor(() => expect(cards()).toHaveLength(2));
    cards().forEach(open);
    const [kept, gone] = cards();
    const slider = within(kept).getByRole("slider", { name: "Workout, position" });
    fireEvent.change(slider, { target: { value: "210" } });
    expect(slider).toHaveAttribute("aria-valuetext", "3:30 of 5:00, Split squat");
    expect(within(kept).getByText("Main work, set 2 of 2")).toBeInTheDocument();
    const audio = kept.querySelector("audio")!;
    expect(load).toHaveBeenCalledTimes(1);
    fireEvent(audio, new Event("loadedmetadata"));
    expect(audio.currentTime).toBe(210);
    expect(within(kept).getByRole("button", { name: "Split squat, 2 sets, play from 2:00" })).toHaveAttribute("aria-current", "true");
    // no recording kept: the exercises, and nothing to play
    expect(gone).toHaveTextContent("Inchworm");
    expect(within(gone).queryByRole("slider")).toBeNull();
    expect(within(gone).queryByRole("button", { name: /play from/ })).toBeNull();
    load.mockRestore();
  });

  it("lists the workouts newest first, arranges and filters them, and offers an MP3 only while it's kept", async () => {
    // arrange: by words, rating, format and kit, and sorted
    expect(arrange(LIST, "goblet", "all", "all", "all", "newest").map((w) => w.n)).toEqual([2]);
    expect(arrange(LIST, "", "unrated", "all", "all", "newest").map((w) => w.n)).toEqual([1]);
    expect(arrange(LIST, "", "all", "intervals", "home", "oldest").map((w) => w.n)).toEqual([3, 1]);
    expect(arrange(LIST, "", "all", "all", "all", "longest").map((w) => w.n)).toEqual([2, 1, 3]);
    expect(arrange(LIST, "", "all", "all", "all", "best").map((w) => w.n)).toEqual([2, 3, 1]);
    expect(arrange(LIST, "", "all", "all", "all", "worst").map((w) => w.n)).toEqual([3, 2, 1]);

    render(<Logs onClose={() => {}} />);
    await waitFor(() => expect(cards()).toHaveLength(3));
    expect(screen.getByText("3 workouts")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Rating"), { target: { value: "positive" } });
    expect(cards()).toHaveLength(1);
    expect(cards()[0]).not.toHaveTextContent("loved it");   // shut: the line only
    open(cards()[0]);
    expect(cards()[0]).toHaveTextContent("loved it");
    fireEvent.change(screen.getByLabelText("Rating"), { target: { value: "all" } });
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "nothing like this" } });
    expect(screen.getByText(/No workouts match/)).toBeInTheDocument();
    cleanup();

    m.workouts.mockResolvedValue([W({ audio: { id: "m-1", name: "Workout 2026-10-30", expires_at: new Date(Date.now() + 86400000).toISOString() } }),
      W({ n: 2, build_id: "bbb222" })]);
    render(<Logs onClose={() => {}} />);
    await waitFor(() => expect(cards()).toHaveLength(2));
    expect(within(cards()[0]).queryByRole("link", { name: "Download the MP3" })).toBeNull();   // until opened
    cards().forEach(open);
    expect(within(cards()[0]).getByLabelText("Workout 2026-10-30")).toHaveAttribute("src", "/api/media/m-1");
    expect(within(cards()[0]).getByRole("link", { name: "Download the MP3" })).toHaveAttribute("href", "/api/media/m-1?download=1");
    expect(within(cards()[1]).queryByRole("link", { name: "Download the MP3" })).toBeNull();
  });

  it("rates, a second press clears the rating, and a refused one is put back with why", async () => {
    render(<Logs onClose={() => {}} />);
    await waitFor(() => expect(cards()).toHaveLength(3));
    const first = cards()[0];
    fireEvent.click(within(first).getByRole("button", { name: "Positive" }));
    await waitFor(() => expect(m.rateWorkout).toHaveBeenCalledWith("aaa111", "positive"));
    const second = cards()[1];
    fireEvent.click(within(second).getByRole("button", { name: "Positive" }));
    await waitFor(() => expect(m.rateWorkout).toHaveBeenCalledWith("bbb222", "none"));
    cleanup();

    m.rateWorkout.mockRejectedValue(new ApiError(409, "Your files changed at the same moment. Try again."));
    render(<Logs onClose={() => {}} />);
    await waitFor(() => expect(cards()).toHaveLength(3));
    const btn = within(cards()[0]).getByRole("button", { name: "Neutral" });
    fireEvent.click(btn);
    expect(await within(cards()[0]).findByRole("alert")).toHaveTextContent("Try again");   // on its own card
    await waitFor(() => expect(btn).toHaveAttribute("aria-pressed", "false"));
  });

  it("shows the script, saves feedback and deletes after a confirm", async () => {
    render(<Logs onClose={() => {}} />);
    await waitFor(() => expect(cards()).toHaveLength(3));
    cards().forEach(open);
    const first = cards()[0];
    expect(first.querySelector(".logs-toggle")).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(within(first).getByRole("button", { name: "Show the script" }));
    expect(await within(first).findByText(/Fifteen minutes on the bike/)).toBeInTheDocument();
    expect(within(cards()[2]).queryByRole("button", { name: "Show the script" })).toBeNull();   // none was kept

    fireEvent.change(within(first).getByLabelText("Feedback on this workout"), { target: { value: "too long" } });
    fireEvent.click(within(first).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(m.workoutFeedback).toHaveBeenCalledWith("aaa111", "too long"));

    fireEvent.click(within(cards()[2]).getByRole("button", { name: "Delete" }));
    expect(m.deleteWorkout).not.toHaveBeenCalled();
    fireEvent.click(within(cards()[2]).getByRole("button", { name: "Delete it" }));
    await waitFor(() => expect(m.deleteWorkout).toHaveBeenCalledWith("3"));   // no build id: its number
  });
});
