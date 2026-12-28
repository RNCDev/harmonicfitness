// What every page leans on the shared pieces for, said once: a busy button, a field's error, asking before a delete.
import { describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Button } from "./Button";
import { ChoiceCards } from "./ChoiceCards";
import { ConfirmInline } from "./ConfirmInline";
import { CopyLine } from "./CopyLine";
import { Field } from "./Field";
import { FileButton } from "./ActionLink";

describe("Button", () => {
  it("never submits by accident, says when it's busy or pressed, and a file button hands over the file", () => {
    const { rerender } = render(<Button>Go</Button>);
    expect(screen.getByRole("button", { name: "Go" })).toHaveAttribute("type", "button");

    // while busy: it takes no press (nor submits), says what it's doing, and keeps the focus a disabled one would lose
    const press = vi.fn(), submit = vi.fn((e: { preventDefault: () => void }) => e.preventDefault());
    const form = (busy: boolean) => <form onSubmit={submit}><Button type="submit" busy={busy} busyLabel="Saving…" onClick={press}>Save</Button></form>;
    rerender(form(false));
    screen.getByRole("button", { name: "Save" }).focus();
    rerender(form(true));
    const b = screen.getByRole("button", { name: "Saving…" });
    expect(b).toHaveFocus();
    expect(b).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(b);
    expect(press).not.toHaveBeenCalled();
    expect(submit).not.toHaveBeenCalled();
    expect(b).toHaveAttribute("aria-busy", "true");
    rerender(<Button busy>Save</Button>);
    expect(screen.getByRole("button")).toHaveTextContent("Save…");   // no label: its words, then dots

    rerender(<Button pressed>Bloom</Button>);
    expect(screen.getByRole("button", { name: "Bloom" })).toHaveAttribute("aria-pressed", "true");
    cleanup();

    const onFile = vi.fn();
    const { container, rerender: again } = render(<FileButton onFile={onFile}>Bring in a folder</FileButton>);
    const input = container.querySelector("input")!;
    const f = new File(["x"], "me.zip");
    fireEvent.change(input, { target: { files: [f] } });
    expect(onFile).toHaveBeenCalledWith(f);
    again(<FileButton onFile={onFile} busy busyLabel="Bringing it in…">Bring in a folder</FileButton>);
    expect(screen.getByText("Bringing it in…")).toBeInTheDocument();
    expect(fireEvent.click(input)).toBe(false);   // it opens nothing
  });
});

describe("Field", () => {
  it("ties its label, hint and error to the input, the error read as its description and never an alert", () => {
    const { rerender } = render(<Field id="pw" label="Password" hint="At least ten letters." error="Too short.">
      <input />
    </Field>);
    const input = screen.getByLabelText("Password");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("At least ten letters. Too short.");
    expect(screen.queryByRole("alert")).toBeNull();   // a tried form moves focus here, where it's read (useChecked)

    rerender(<Field id="pw" label="Password"><input /></Field>);
    expect(screen.getByLabelText("Password")).not.toHaveAttribute("aria-invalid");
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("ConfirmInline", () => {
  it("puts focus on the way back, or on its field, and confirms only once allowed", () => {
    const onConfirm = vi.fn(), onKeep = vi.fn();
    render(<ConfirmInline question="Delete it?" detail="It can't be undone." confirm="Delete it" onConfirm={onConfirm} onKeep={onKeep} />);
    expect(screen.getByRole("button", { name: "Keep it" })).toHaveFocus();   // Enter never deletes by accident
    expect(screen.getByText("It can't be undone.")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Delete it?" })).toHaveAccessibleDescription("It can't be undone.");
    fireEvent.click(screen.getByRole("button", { name: "Delete it" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    cleanup();

    const onAccount = vi.fn();
    const { rerender } = render(<ConfirmInline question="Delete your account?" confirm="Delete everything" canConfirm={false}
      onConfirm={onAccount} onKeep={() => {}} field={<input aria-label="Your password" />} />);
    const box = screen.getByLabelText("Your password");
    expect(box).toHaveFocus();
    fireEvent.submit(box.closest("form")!);
    expect(onAccount).not.toHaveBeenCalled();
    rerender(<ConfirmInline question="Delete your account?" confirm="Delete everything" canConfirm
      onConfirm={onAccount} onKeep={() => {}} field={<input aria-label="Your password" />} />);
    fireEvent.submit(box.closest("form")!);
    expect(onAccount).toHaveBeenCalledTimes(1);
  });
});

describe("ChoiceCards", () => {
  it("is one Tab stop on the chosen card, and the arrows move along it without choosing", () => {
    const onChoose = vi.fn();
    render(<ChoiceCards labelledBy="x" value="b" onChoose={onChoose} choices={["a", "b", "c"].map((v) => ({ value: v, content: v }))} />);
    const [a, b, c] = screen.getAllByRole("radio");
    expect([a, b, c].map((r) => r.tabIndex)).toEqual([-1, 0, -1]);
    b.focus();
    fireEvent.keyDown(b, { key: "ArrowRight" });
    expect(c).toHaveFocus();
    fireEvent.keyDown(c, { key: "ArrowDown" });   // round to the first
    expect(a).toHaveFocus();
    expect(onChoose).not.toHaveBeenCalled();       // each choice is saved: moving past one must not send it
    fireEvent.click(a);
    expect(onChoose).toHaveBeenCalledWith("a");
  });
});

describe("CopyLine", () => {
  it("says so, and selects the text, where the browser won't let the page copy", async () => {
    vi.stubGlobal("navigator", { clipboard: { writeText: () => Promise.reject(new Error("no")) } });
    render(<CopyLine value="the-key" label="Copy the key" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy the key" }));
    expect(await screen.findByRole("status")).toHaveTextContent("copy it from there");
    expect(window.getSelection()?.toString()).toBe("the-key");
    vi.unstubAllGlobals();
  });
});
