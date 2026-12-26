import { describe, expect, it } from "vitest";
import type { Landmark, SignLandmarks } from "../types/landmarks";
import { LandmarkPlayer, REST_GAP_MS } from "./landmarkPlayer";

/** A 1 second clip (30 frames) whose frames are tagged with `tag`. */
function clip(position: number, tag: number) {
  const body: Landmark[][] = Array.from({ length: 30 }, () => [[tag, 0, 1]]);
  return { position, data: { body, fps: null } as unknown as SignLandmarks };
}

function setup() {
  const frames: (number | null)[] = [];
  const player = new LandmarkPlayer({
    blendTo: (body) => frames.push(body ? body[0][0] : null),
  });
  player.load([clip(0, 10), clip(2, 20)]);
  return { player, frames };
}

const TOTAL = 2 * (1000 + REST_GAP_MS);

describe("LandmarkPlayer", () => {
  it("plays several signs in order with rest between them", () => {
    const { player, frames } = setup();
    player.play();
    frames.length = 0;
    for (let i = 0; i < 26; i += 1) player.update(0.1);

    const order = frames.filter((tag, i) => tag !== frames[i - 1]);
    expect(order).toEqual([10, null, 20, null]);
  });

  it("reports the position of the sign being played", () => {
    const { player } = setup();
    player.play();
    player.update(0.5);
    expect(player.snapshot().currentPosition).toBe(0);
    player.update(1.0);
    expect(player.snapshot().currentPosition).toBe(2);
  });

  it("holds still while paused and resumes from the same time", () => {
    const { player, frames } = setup();
    player.play();
    player.update(0.4);
    player.pause();
    const count = frames.length;
    player.update(1);
    expect(frames.length).toBe(count);
    expect(player.snapshot()).toMatchObject({ state: "paused", elapsedMs: 400 });

    player.play();
    player.update(0.1);
    expect(player.snapshot().elapsedMs).toBeCloseTo(500);
  });

  it("restarts from the first sign", () => {
    const { player } = setup();
    player.play();
    player.update(1.6);
    player.restart();
    expect(player.snapshot()).toMatchObject({
      state: "playing",
      elapsedMs: 0,
      currentPosition: 0,
    });
  });

  it("applies speed changes during playback", () => {
    const { player } = setup();
    player.play();
    player.setSpeed(2);
    player.update(0.1);
    player.setSpeed(0.5);
    player.update(0.1);
    expect(player.snapshot().elapsedMs).toBeCloseTo(250);
    player.setSpeed(0);
    expect(player.snapshot().speed).toBe(0.5);
  });

  it("finishes at the end, at rest, and can replay", () => {
    const { player, frames } = setup();
    player.play();
    player.update(10);
    expect(player.snapshot()).toMatchObject({ state: "finished", elapsedMs: TOTAL });
    expect(frames.at(-1)).toBeNull();

    player.play();
    expect(player.snapshot()).toMatchObject({ state: "playing", elapsedMs: 0 });
  });

  it("does nothing when nothing is loaded", () => {
    const { player } = setup();
    player.clear();
    expect(player.play()).toBe(false);
    expect(player.snapshot().state).toBe("idle");
  });
});
