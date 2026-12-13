import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { AnimationPlayer } from "./animationPlayer";
import { parseAvatar } from "./avatarLoader";

async function makePlayer(): Promise<AnimationPlayer> {
  const buf = readFileSync(new URL("../../../avatar/test-avatar.glb", import.meta.url));
  const data = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer;
  const avatar = await parseAvatar(data);
  return new AnimationPlayer(avatar.model, avatar.clips);
}

describe("AnimationPlayer", () => {
  it("lists the clips from the avatar file", async () => {
    const player = await makePlayer();
    expect(player.clipNames).toContain("Wave");
    expect(player.hasClip("Wave")).toBe(true);
  });

  it("returns false for a clip that does not exist, and plays nothing", async () => {
    const player = await makePlayer();
    expect(player.play("NoSuchClip")).toBe(false);
    expect(player.isPlaying).toBe(false);
  });

  it("plays a clip and advances its time", async () => {
    const player = await makePlayer();
    expect(player.play("Wave")).toBe(true);
    expect(player.isPlaying).toBe(true);

    player.update(0.1);
    expect(player.currentTime).toBeCloseTo(0.1, 2);
  });

  it("stops playing when the clip finishes", async () => {
    const player = await makePlayer();
    player.play("Wave");
    player.update(60); // far longer than any clip
    expect(player.isPlaying).toBe(false);
  });

  it("restarts from the beginning when played again", async () => {
    const player = await makePlayer();
    player.play("Wave");
    player.update(0.5);
    player.play("Wave");
    expect(player.currentTime).toBe(0);
    expect(player.isPlaying).toBe(true);
  });
});