import * as THREE from "three";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { PlanItem } from "../types/sequence";
import { parseAvatar } from "./avatarLoader";
import { SequencePlayer, type PlaybackSnapshot } from "./sequencePlayer";

function item(position: number, clip: string, start: number, duration: number): PlanItem {
  return {
    position, gloss: `G${position}`, status: "ok", reason: null, sign_id: `s${position}`,
    animation_clip: clip, start_ms: start, duration_ms: duration, validated: false,
  };
}

async function setup() {
  const buf = readFileSync(new URL("../../../avatar/test-avatar.glb", import.meta.url));
  const data = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer;
  const avatar = await parseAvatar(data);
  return { avatar, player: new SequencePlayer(avatar.model, avatar.clips) };
}

function pose(model: THREE.Object3D): string {
  const parts: string[] = [];
  model.traverse((o) => {
    if (o instanceof THREE.Bone) {
      parts.push(o.quaternion.toArray().map((n) => n.toFixed(4)).join(","));
    }
  });
  return parts.join("|");
}

const PLAN = [item(0, "Wave", 0, 1833), item(1, "Yes", 1583, 1667)];

describe("SequencePlayer", () => {
  it("loads a plan and waits in idle", async () => {
    const { player } = await setup();
    const result = player.load(PLAN);
    expect(result).toEqual({ playableCount: 2, skippedClips: [] });
    expect(player.snapshot().state).toBe("idle");
    expect(player.snapshot().totalMs).toBe(3250);
  });

  it("plays signs in order and reports which one is current", async () => {
    const { player } = await setup();
    player.load(PLAN);
    player.play();
    expect(player.snapshot().currentPosition).toBe(0);
    player.update(1.0);
    expect(player.snapshot().currentPosition).toBe(0);
    player.update(1.0);
    expect(player.snapshot().currentPosition).toBe(1);
  });

  it("finishes and holds the final pose", async () => {
    const { player } = await setup();
    player.load(PLAN);
    player.play();
    player.update(10);
    expect(player.snapshot().state).toBe("finished");
    expect(player.snapshot().elapsedMs).toBe(3250);
  });

  it("pauses without moving and resumes from the same place", async () => {
    const { player } = await setup();
    player.load(PLAN);
    player.play();
    player.update(0.5);
    player.pause();
    expect(player.snapshot().state).toBe("paused");
    player.update(0.5);
    expect(player.snapshot().elapsedMs).toBeCloseTo(500);
    player.play();
    player.update(0.25);
    expect(player.snapshot().elapsedMs).toBeCloseTo(750);
  });

  it("restart goes back to the beginning", async () => {
    const { player } = await setup();
    player.load(PLAN);
    player.play();
    player.update(2.5);
    expect(player.restart()).toBe(true);
    expect(player.snapshot().elapsedMs).toBe(0);
    expect(player.snapshot().state).toBe("playing");
  });

  it("play after finishing replays from the start", async () => {
    const { player } = await setup();
    player.load(PLAN);
    player.play();
    player.update(10);
    player.play();
    expect(player.snapshot().elapsedMs).toBe(0);
    expect(player.snapshot().state).toBe("playing");
  });

  it("speed scales how fast the timeline moves, and bad speeds are ignored", async () => {
    const { player } = await setup();
    player.load(PLAN);
    player.setSpeed(0.5);
    player.play();
    player.update(1);
    expect(player.snapshot().elapsedMs).toBeCloseTo(500);
    player.setSpeed(0);
    player.setSpeed(-2);
    player.setSpeed(Number.NaN);
    player.setSpeed(99);
    expect(player.snapshot().speed).toBe(0.5);
  });

  it("the avatar's pose really changes as time moves, and is repeatable", async () => {
    const { avatar, player } = await setup();
    player.load(PLAN);
    player.seekTo(0);
    const atStart = pose(avatar.model);
    player.seekTo(900);
    const middle = pose(avatar.model);
    player.seekTo(0);
    expect(middle).not.toBe(atStart);
    expect(pose(avatar.model)).toBe(atStart);
  });

  it("the same sign twice in a row (overlapping) does not break", async () => {
    const { player } = await setup();
    player.load([item(0, "Wave", 0, 1833), item(1, "Wave", 1583, 1833)]);
    player.play();
    player.update(1.7);
    expect(player.snapshot().state).toBe("playing");
    player.update(10);
    expect(player.snapshot().state).toBe("finished");
  });

  it("skips clips the avatar does not have and says so", async () => {
    const { player } = await setup();
    const result = player.load([
      item(0, "Wave", 0, 1833),
      item(1, "NoSuchClip", 1583, 1000),
    ]);
    expect(result.playableCount).toBe(1);
    expect(result.skippedClips).toEqual(["NoSuchClip"]);
  });

  it("play does nothing when there is nothing to play", async () => {
    const { player } = await setup();
    player.load([]);
    expect(player.play()).toBe(false);
    expect(player.restart()).toBe(false);
    expect(player.snapshot().state).toBe("idle");
  });

  it("notifies listeners only when something visible changes, and can unsubscribe", async () => {
    const { player } = await setup();
    const seen: PlaybackSnapshot[] = [];
    const stop = player.subscribe((s) => seen.push(s));
    player.load(PLAN);
    const afterLoad = seen.length;
    player.play();
    const afterPlay = seen.length;
    player.update(0.016);
    player.update(0.016);
    expect(seen.length).toBe(afterPlay);
    expect(afterPlay).toBeGreaterThan(afterLoad);
    stop();
    player.pause();
    expect(seen.length).toBe(afterPlay);
  });
});