import { describe, expect, it } from "vitest";
import type { StartInfo } from "./api";
import { areaName, kitWords, lineText, requestParts, requestPicks, sentence, lastType, type RequestValues } from "./request";

const V: RequestValues = { coach: "Nolan", minutes: 25, place: "at home", type: "leg workout", body: {} };
/** A start screen's answer whose last workout was `last`, the rest empty. */
const info = (last: StartInfo["last"]): StartInfo =>
  ({ coaches: [], kits: [], minutes: 25, limits: [], last, setup_quick: false });
const blanks = (v: RequestValues) => requestParts(v).flat().filter((p) => p.blank);

describe("the request's parts", () => {
  it("mark nothing sore as calm, keep off as off, and go easy as neither", () => {
    expect(blanks(V).find((p) => p.key === "body")?.tone).toBe("calm");
    const body = blanks({ ...V, body: { "left knee": "easy", neck: "off" } }).filter((p) => p.key === "body");
    expect(body.map((p) => [p.label, p.blank, p.tone])).toEqual([["Go easy on", "left knee", undefined], ["Keep off", "neck", "off"]]);
    expect(lineText(requestParts({ ...V, body: { neck: "off" } })[1])).toBe("Keep off my neck at the moment.");
  });
});

describe("the request's words", () => {
  it("for kits, the request, a limit's area and the last workout's type", () => {
    expect(kitWords({ id: "bodyweight", label: "the park", preset: true })).toBe("with no equipment");
    expect(kitWords({ id: "travel", label: "travel", preset: false })).toBe("with my travel kit");
    expect(kitWords({ id: "Home", label: "home", preset: false })).toBe("at home");
    expect(sentence({ coach: "Nolan", minutes: 20, place: "at home", type: "cardio workout", body: {} }))
      .toBe("Hey, coach Nolan, I'd like a 20-minute cardio workout at home, right now. No physical limitations at the moment.");
    expect(sentence({ coach: "Nolan", minutes: 18, place: "at home", type: "core workout", body: { "left knee": "easy", "right knee": "easy", neck: "off" } }))
      .toBe("Hey, coach Nolan, I'd like an 18-minute core workout at home, right now. Go easy on my left knee and right knee, and keep off my neck at the moment.");
    // a limit's area and the last workout's type
    expect(areaName("low-back", null)).toBe("low back");
    expect(areaName("knee", "left")).toBe("left knee");
    expect(lastType(info({ goal: "targeted", target: "legs" }))).toBe("leg workout");
    expect(lastType(info({ goal: "mobility" }))).toBe("mobility session");
    expect(lastType(info({ goal: "targeted", target: "balance" }))).toBeNull();   // not one we offer
    expect(lastType(info(null))).toBeNull();
    expect(lastType(null)).toBeNull();
  });
});

describe("the picks sent beside the sentence", () => {
  const info: StartInfo = { minutes: 25, limits: [], last: null, setup_quick: false,
    coaches: [{ slug: "coach-mike-local", name: "Coach Mike", first: "Mike", service: "", service_name: "", ready: true, own: false, current: true }],
    kits: [{ id: "Home", label: "Home", preset: false }, { id: "hotel-room", label: "a hotel room", preset: true }] };
  const v = { coach: "Mike", minutes: 30, place: "in a hotel room", type: "strength workout", body: { "left knee": "easy" as const } };
  it("name the coach and the kit as the server knows them, or aren't sent", () => {
    expect(requestPicks(v, info)).toEqual({ coach: "coach-mike-local", minutes: 30, type: "strength workout", kit: "hotel-room",
      preset: true, body: { "left knee": "easy" } });
    expect(requestPicks({ ...v, place: "at home" }, info)).toMatchObject({ kit: "Home", preset: false });
    expect(requestPicks({ ...v, place: "on the moon" }, info)).toBeUndefined();
    expect(requestPicks(v, null)).toBeUndefined();
  });
  it("a limit on both sides has no side, so the chart holds both", () => {
    expect([areaName("low-back", "both"), areaName("knee", "left")]).toEqual(["low back", "left knee"]);
  });
});
