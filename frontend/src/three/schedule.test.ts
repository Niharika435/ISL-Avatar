import { describe, expect, it } from "vitest";
import type { PlanItem } from "../types/sequence";
import { buildSchedule, scheduleEndMs, weightsAt } from "./schedule";

function ok(position: number, clip: string, start: number, duration: number): PlanItem {
  return {
    position, gloss: `G${position}`, status: "ok", reason: null, sign_id: `s${position}`,
    animation_clip: clip, start_ms: start, duration_ms: duration, validated: false,
  };
}

function missing(position: number): PlanItem {
  return {
    position, gloss: `G${position}`, status: "missing", reason: "no_sign", sign_id: null,
    animation_clip: null, start_ms: null, duration_ms: 0, validated: false,
  };
}

describe("buildSchedule", () => {
  it("leaves out missing items and keeps the gloss positions", () => {
    const schedule = buildSchedule([ok(0, "A", 0, 1000), missing(1), ok(2, "B", 1000, 1000)]);
    expect(schedule.map((s) => s.position)).toEqual([0, 2]);
  });

  it("works out the overlap between neighbours", () => {
    const schedule = buildSchedule([ok(0, "A", 0, 2000), ok(1, "B", 1750, 1000)]);
    expect(schedule[0].overlapOutMs).toBe(250);
    expect(schedule[1].overlapInMs).toBe(250);
    expect(scheduleEndMs(schedule)).toBe(2750);
  });

  it("can drop clips the avatar does not have, and recomputes the overlap", () => {
    const items = [ok(0, "A", 0, 2000), ok(1, "Gone", 1750, 1000), ok(2, "C", 2500, 1000)];
    const schedule = buildSchedule(items, (name) => name !== "Gone");
    expect(schedule.map((s) => s.clipName)).toEqual(["A", "C"]);
    expect(schedule[0].overlapOutMs).toBe(0);
  });

  it("handles an empty plan", () => {
    expect(buildSchedule([])).toEqual([]);
    expect(scheduleEndMs([])).toBe(0);
    expect(weightsAt([], 500)).toEqual([]);
  });
});

describe("weightsAt", () => {
  const schedule = buildSchedule([ok(0, "A", 0, 2000), ok(1, "B", 1750, 1000)]);

  it("shows only the first clip at full weight before the overlap", () => {
    expect(weightsAt(schedule, 1000)).toEqual([{ index: 0, localMs: 1000, weight: 1 }]);
  });

  it("blends the two clips during the overlap, and the weights add up to 1", () => {
    const active = weightsAt(schedule, 1875);
    expect(active).toHaveLength(2);
    expect(active[0].weight).toBeCloseTo(0.5);
    expect(active[1].weight).toBeCloseTo(0.5);
    expect(active.reduce((sum, a) => sum + a.weight, 0)).toBeCloseTo(1);
  });

  it("weights always add up to 1 at every moment of the timeline", () => {
    for (let t = 0; t <= 2750; t += 25) {
      const total = weightsAt(schedule, t).reduce((sum, a) => sum + a.weight, 0);
      expect(total).toBeCloseTo(1, 5);
    }
  });

  it("plays the second clip alone after the overlap, at the right local time", () => {
    expect(weightsAt(schedule, 2200)).toEqual([{ index: 1, localMs: 450, weight: 1 }]);
  });

  it("holds the last pose after the end", () => {
    expect(weightsAt(schedule, 9999)).toEqual([{ index: 1, localMs: 1000, weight: 1 }]);
  });

  it("holds the first pose before the start", () => {
    expect(weightsAt(schedule, -5)).toEqual([{ index: 0, localMs: 0, weight: 1 }]);
  });
});