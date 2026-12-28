import { describe, expect, it, vi } from "vitest";
import { NO_START, StartContext } from "../../lib/start";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { Chat } from "./Chat";
import { planOf, stepsOf } from "../../lib/steps";
import type { Offer } from "../../lib/api";

// a photo is shrunk by drawing it on a canvas, which jsdom has none of: each comes back named for its file
vi.mock("../../lib/photos", () => ({ MOST_PHOTOS: 3, shrink: vi.fn(async (f: File) => `jpeg-of-${f.name}`) }));

const base = { lines: [], working: false, error: null, onSend: () => {} };

const offer: Offer = {
  name: "Workout 10 min", coach: "Coach Fraser", service: "gemini", minutes: 10, charge: 10,
  plan: { rows: [{ what: "Air squat", kind: "movement", segments: 2, seconds: 100 },
                 { what: "Rests", kind: "rest", segments: 5, seconds: 150 },
                 { what: "Talk and changeovers", kind: "talk", segments: 2, seconds: 80 }], seconds: 330 },
};

describe("the chat", () => {
  it("sends a line and shows Thinking while working", () => {
    const onSend = vi.fn();
    const { rerender } = render(<Chat {...base} lines={[{ role: "agent", text: "Hello there" }]} onSend={onSend} />);
    expect(screen.getByText("Hello there")).toBeInTheDocument();
    const box = screen.getByRole("textbox", { name: "Message" });
    fireEvent.change(box, { target: { value: "  my knee is sore " } });
    fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();
    fireEvent.keyDown(box, { key: "Enter" });
    expect(onSend).toHaveBeenCalledWith("my knee is sore");
    expect(box).toHaveValue("");

    rerender(<Chat {...base} working onSend={onSend} />);
    expect(screen.getByText(/Your coach is working…/)).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Message" })).toHaveAttribute("readonly");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.change(screen.getByRole("textbox", { name: "Message" }), { target: { value: "and this" } });
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Message" }), { key: "Enter" });
    expect(onSend).toHaveBeenCalledTimes(1);   // read-only still gets keys: nothing is sent
  });

  it("keeps the keyboard's place as a sent message opens the conversation, and reads out no clock", () => {
    const start = { ...NO_START, info: { coaches: [{ slug: "a", name: "Coach Amy", first: "Amy", service: "s", service_name: "S",
      ready: true, own: false, current: true }], kits: [], minutes: 30, limits: [], setup_quick: false }, starting: false };
    const page = (over: object) => <StartContext.Provider value={start}><Chat {...base} {...over} /></StartContext.Provider>;
    const { rerender } = render(page({}));
    expect(screen.queryByRole("log")).toBeNull();   // the first screen's form is never read out as it changes
    const box = screen.getByRole("textbox", { name: "Message" });
    box.focus();
    fireEvent.change(box, { target: { value: "legs" } });
    fireEvent.keyDown(box, { key: "Enter" });
    rerender(page({ working: true, lines: [{ role: "user", text: "legs" }] }));
    expect(screen.getByRole("textbox", { name: "Message" })).toHaveFocus();
    expect(screen.getByRole("log").querySelector(".clock")).toHaveAttribute("aria-hidden", "true");
  });

  it("keeps the approval card up, with the box locked and nothing to stop, while its answer is on the way", async () => {
    let answer!: (ok: boolean) => void;
    const onRecord = vi.fn(() => new Promise<boolean>((r) => { answer = r; }));
    const lines = [{ role: "agent" as const, text: "Ready." }];
    const { rerender } = render(<Chat {...base} lines={lines} offers={{ offer, onRecord }} />);
    const press = screen.getByRole("button", { name: /^Record it/ });
    fireEvent.click(press);
    fireEvent.click(press);
    expect(onRecord).toHaveBeenCalledTimes(1);   // two presses, one recording
    rerender(<Chat {...base} approving lines={lines} offers={{ offer, onRecord }} onStop={() => {}} />);
    expect(screen.getByRole("button", { name: "Starting…" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
    expect(screen.getByRole("textbox", { name: "Message" })).toHaveAttribute("readonly");
    await act(async () => { answer(false); });
    expect(screen.getByRole("button", { name: /^Record it/ })).toBeInTheDocument();
  });

  it("sends kit photos with the line, shrunk, and keeps them when the line is refused", async () => {
    let n = 0;
    Object.assign(URL, { createObjectURL: () => `blob:photo-${(n += 1)}`, revokeObjectURL: () => {} });
    const onSend = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    const { container } = render(<Chat {...base} onSend={onSend} />);
    const picker = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = (name: string) => new File(["x"], name, { type: "image/jpeg" });
    await act(async () => {
      fireEvent.change(picker, { target: { files: [file("a.jpg"), file("b.jpg"), file("c.jpg"), file("d.jpg")] } });
    });
    expect(within(screen.getByRole("list", { name: "Photos to send" })).getAllByRole("img")).toHaveLength(3);
    expect(screen.getByText("Up to 3 photos in one message.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add photos of your kit" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Remove photo 3" }));
    expect(screen.getAllByRole("img")).toHaveLength(2);
    // a line of photos alone still sends, in words of its own
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Send" })); });
    expect(onSend).toHaveBeenLastCalledWith("Here are photos of my kit.", undefined, ["jpeg-of-a.jpg", "jpeg-of-b.jpg"]);
    expect(screen.getAllByRole("img")).toHaveLength(2);   // refused: they wait to be sent again
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Send" })); });
    expect(screen.queryByRole("list", { name: "Photos to send" })).not.toBeInTheDocument();
  });

  it("says how many photos a line carried, never showing them", () => {
    render(<Chat {...base} lines={[{ role: "user", text: "My garage", photos: 2 }, { role: "user", text: "One more", photos: 1 }]} />);
    expect(screen.getByText("2 photos")).toBeInTheDocument();
    expect(screen.getByText("1 photo")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });

  it("shows the coach's steps while it works: the latest last, running, done, failed and thinking", () => {
    const eight = Array.from({ length: 8 }, (_, i) => ({ text: `step ${i + 1}` }));
    const { rerender } = render(<Chat {...base} working steps={eight} />);
    expect(screen.queryByText("step 1")).toBeNull();
    expect(screen.getByText("2 earlier steps")).toBeInTheDocument();
    expect(screen.getByText("step 8")).not.toHaveClass("now");   // finished: none is running

    // repeated steps collapse
    rerender(<Chat {...base} working steps={[{ text: "Reading" }, { text: "Reading" }, { text: "Writing" }]} />);
    expect(screen.getAllByText("Reading")).toHaveLength(1);

    const steps = stepsOf([
      { stage: "step", text: "Reading", id: 1, state: "running" }, { stage: "step", text: "Reading", id: 1, state: "done" },
      { stage: "step", text: "Checking", id: 2, state: "running" }, { stage: "step", text: "Checking", id: 2, state: "failed", failed: true },
      { stage: "step", text: "Recording your workout", id: 3, state: "running" },
    ]);
    expect(steps).toEqual([{ text: "Reading", failed: false, running: false, think: false, key: "s1" },
      { text: "Checking", failed: true, running: false, think: false, key: "s2" },
      { text: "Recording your workout", failed: false, running: true, think: false, key: "s3" }]);
    rerender(<Chat {...base} working steps={steps} />);
    expect(screen.getByText("Recording your workout")).toHaveClass("now");
    expect(screen.getByText("Reading")).not.toHaveClass("now");
    expect(screen.getByText("Checking")).toHaveClass("bad");

    // a step from before ids reads as done
    expect(stepsOf([{ stage: "folder" }, { stage: "step", text: "Old", failed: false }]))
      .toEqual([{ text: "Old", failed: false, running: false, think: false, key: "i0" }]);

    // what the coach is thinking about shows only while it thinks
    const ev = [
      { stage: "step", text: "Reading your message", id: 1, state: "running", think: true },
      { stage: "step", text: "Reading your message", id: 1, state: "done", think: true },
      { stage: "step", text: "Working out today's safe moves", id: 2, state: "running" },
      { stage: "step", text: "Working out today's safe moves", id: 2, state: "done" },
      { stage: "step", text: "Writing your script", id: 3, state: "running", think: true },
    ];
    rerender(<Chat {...base} working steps={stepsOf(ev)} />);
    expect(screen.queryByText(/Reading your message/)).toBeNull();      // done thinking is dropped
    expect(screen.getByText("Working out today's safe moves")).not.toHaveClass("now");
    expect(screen.getByText("Writing your script…")).toHaveClass("now", "think");
    rerender(<Chat {...base} working steps={stepsOf([...ev, { stage: "step", text: "Writing your script", id: 3, state: "done", think: true }])} />);
    expect(screen.queryByText(/Writing your script/)).toBeNull();

    // wrapping up shows once, not as a step and then a thought
    rerender(<Chat {...base} working steps={stepsOf([
      { stage: "step", text: "Recording your workout: 18 of 40", id: 2, state: "running" },
      { stage: "step", text: "Recording your workout (a little off its planned length)", id: 2, state: "done" },
      { stage: "step", text: "Wrapping up", id: 3, state: "running", think: true },
      { stage: "step", text: "Wrapping up", id: 3, state: "done", think: true },
      { stage: "step", text: "Wrapping up", id: 4, state: "done" },
      { stage: "step", text: "Wrapping up", id: 5, state: "running", think: true },
    ])} />);
    expect(screen.getByText("Recording your workout (a little off its planned length)")).not.toHaveClass("bad");
    expect(screen.getAllByText(/Wrapping up/)).toHaveLength(1);
    expect(screen.getByText("Wrapping up…")).toHaveClass("now", "think");
  });

  it("shows the workout's plan while its words are written, and a long wait's own clock", () => {
    const plan = { rows: [{ what: "Air squat", kind: "movement" as const, segments: 2, seconds: 100 }], seconds: 100 };
    // the plan is the newest plan event's, never a step, and none when empty or malformed
    const events = [{ stage: "step", text: "Planning the script's timing", id: 1, state: "done" },
      { stage: "plan", plan: { ...plan, seconds: 90 } }, { stage: "plan", plan },
      { stage: "step", text: "Writing your script", id: 2, state: "running" }];
    expect(planOf(events)).toEqual(plan);
    expect(stepsOf(events).map((s) => s.text)).toEqual(["Planning the script's timing", "Writing your script"]);
    expect(planOf([])).toBeNull();
    expect(planOf([{ stage: "plan", plan: { rows: [], seconds: 0 } }])).toBeNull();
    expect(planOf([{ stage: "plan", plan: "nope" }])).toBeNull();
    render(<Chat {...base} working steps={stepsOf(events)} plan={plan} />);
    expect(screen.getByRole("table", { name: "Your workout, while the words are written" })).toHaveTextContent("Air squat");
    cleanup();

    vi.useFakeTimers();
    try {
      render(<Chat {...base} working steps={stepsOf([{ stage: "step", text: "Recording your workout", id: 1, state: "running", kind: "recording" }])} />);
      expect(screen.queryByText("Recording a full workout takes a few minutes.")).toBeNull();
      act(() => { vi.advanceTimersByTime(30_000); });
      expect(screen.getByText("Recording a full workout takes a few minutes.")).toBeInTheDocument();
      expect(screen.getByText("Recording your workout")).toHaveTextContent(/30s$/);
    } finally {
      vi.useRealTimers();
    }
  });

  it("plays and offers a workout's audio while it's kept, and says when it's gone", () => {
    const later = new Date(Date.now() + 3600_000).toISOString();
    const { container, rerender } = render(<Chat {...base} lines={[{ role: "agent", text: "",
      audio: { id: "abc", name: "Workout 5 min", expires_at: later } }]} />);
    expect(container.querySelector("audio")?.getAttribute("src")).toBe("/api/media/abc");
    expect(screen.getByRole("link", { name: "Download the MP3" })).toHaveAttribute("href", "/api/media/abc?download=1");
    rerender(<Chat {...base} lines={[{ role: "agent", text: "",
      audio: { id: "abc", name: "Workout 5 min", expires_at: "2020-01-01T00:00:00Z" } }]} />);
    expect(container.querySelector("audio")).toBeNull();
    expect(screen.getByText(/no longer kept/)).toBeInTheDocument();
    // a workout's: no expiry, played until a newer workout replaces it, then marked gone
    rerender(<Chat {...base} lines={[{ role: "agent", text: "", audio: { id: "abc", name: "Workout 5 min", expires_at: null } }]} />);
    expect(container.querySelector("audio")?.getAttribute("src")).toBe("/api/media/abc");
    expect(screen.queryByText(/kept until/)).toBeNull();
    rerender(<Chat {...base} lines={[{ role: "agent", text: "",
      audio: { id: "abc", name: "Workout 5 min", expires_at: null, gone: true } }]} />);
    expect(container.querySelector("audio")).toBeNull();
    expect(screen.getByText(/five newest workouts/)).toBeInTheDocument();
  });

  it("offers the recording in minutes with its plan, never dollars, and more minutes when they've run out", () => {
    const onRecord = vi.fn();
    const onGetMinutes = vi.fn();
    render(<Chat {...base} offers={{ offer, onRecord }} />);
    const table = screen.getByRole("table");
    expect(within(table).getByText("Air squat")).toBeInTheDocument();
    expect(within(table).getByText("1:40")).toBeInTheDocument();
    expect(within(table).getByText("5:30")).toBeInTheDocument();
    expect(screen.getByText(/takes 10 minutes from your balance/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/\$|your own key/);
    expect(screen.queryByRole("button", { name: "Get minutes" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Record it (10 minutes)" }));
    expect(onRecord).toHaveBeenCalled();

    cleanup();

    // a second take of a script already paid for
    render(<Chat {...base} offers={{ offer: { ...offer, charge: 0 }, onRecord }} />);
    expect(screen.getByRole("button", { name: "Record it (free)" })).toBeInTheDocument();
    cleanup();

    render(<Chat {...base} noMinutes error="This workout takes 10 minutes, and you have 4." onGetMinutes={onGetMinutes} />);
    fireEvent.click(screen.getByRole("button", { name: "Get minutes" }));
    expect(onGetMinutes).toHaveBeenCalled();
  });

  it("a workout for later is scheduled with its minutes, then waits with Cancel", () => {
    const at = new Date(Date.now() + 3 * 3600000).toISOString();
    const later = { at, local: "x", minutes: 15, coach: "Coach Freya" };
    const onSchedule = vi.fn();
    const { rerender } = render(<Chat {...base} lines={[{ role: "agent", text: "Planned." }]} offers={{ later, onSchedule }} />);
    expect(screen.getByText(/takes 15 minutes from your balance/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Schedule it (15 minutes)" }));
    expect(onSchedule).toHaveBeenCalled();
    const onCancel = vi.fn();
    rerender(<Chat {...base} lines={[{ role: "agent", text: "Planned." }]} offers={{ scheduled: true, onCancel,
      later: { ...later, due: new Date(Date.now() + 2.75 * 3600000).toISOString() } }} />);
    expect(screen.queryByRole("button", { name: /Schedule it/ })).toBeNull();
    expect(screen.getByText(/Scheduled for/)).toBeInTheDocument();
    expect(screen.getByRole("textbox")).toHaveAttribute("readonly");
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).not.toHaveBeenCalled();   // it asks first
    fireEvent.click(screen.getByRole("button", { name: "Cancel it" }));
    expect(onCancel).toHaveBeenCalled();
    rerender(<Chat {...base} lines={[{ role: "agent", text: "Planned." }]}
      offers={{ later: { ...later, at: new Date(Date.now() - 60000).toISOString() } }} />);
    expect(screen.queryByRole("button", { name: /Schedule it/ })).toBeNull();   // its time has passed
  });

  it("Stop sits beside Send while the coach works, and only then", () => {
    const { rerender, container } = render(<Chat {...base} working onStop={() => {}} />);
    const form = container.querySelector(".chat-form")!;
    expect(form).toContainElement(screen.getByRole("button", { name: "Stop" }));
    rerender(<Chat {...base} working={false} onStop={() => {}} />);
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
  });

  it("Stop asks before it throws the plan away, then says it's stopping and asks the server once", () => {
    const onStop = vi.fn();
    render(<Chat {...base} working onStop={onStop} />);
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(onStop).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Keep going" })).toHaveFocus();   // Enter never stops by accident
    fireEvent.click(screen.getByRole("button", { name: "Keep going" }));
    expect(screen.getByRole("textbox", { name: "Message" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    fireEvent.click(screen.getByRole("button", { name: "Stop it" }));
    expect(onStop).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/Stopping…/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
  });

  it("never renders the listener's own line as Markdown", () => {
    render(<Chat {...base} lines={[{ role: "user", text: "**not bold**" }]} />);
    expect(screen.getByText("**not bold**")).toBeInTheDocument();
  });

  it("shows the starter once what it's filled in with is known, and the box stays open", () => {
    const { rerender } = render(<Chat {...base} first={{}} />);
    expect(screen.queryByRole("region", { name: "Plan a workout" })).toBeNull();
    rerender(
      <StartContext.Provider value={{ ...NO_START, info: { coaches: [], kits: [], minutes: 25, limits: [], last: null, setup_quick: false } }}>
        <Chat {...base} first={{}} />
      </StartContext.Provider>,
    );
    expect(screen.getByRole("region", { name: "Plan a workout" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Message" })).toBeEnabled();
  });

  it("keeps the unsent text across a reload, and clears it on send", () => {
    sessionStorage.clear();
    const onSend = vi.fn();
    const { unmount } = render(<Chat {...base} onSend={onSend} />);
    fireEvent.change(screen.getByRole("textbox", { name: "Message" }), { target: { value: "20 minutes, legs" } });
    unmount();
    render(<Chat {...base} onSend={onSend} />);
    const box = screen.getByRole("textbox", { name: "Message" });
    expect(box).toHaveValue("20 minutes, legs");
    fireEvent.keyDown(box, { key: "Enter" });
    expect(onSend).toHaveBeenCalledWith("20 minutes, legs");
    expect(sessionStorage.getItem("hf-chat-draft")).toBeNull();
  });
});
