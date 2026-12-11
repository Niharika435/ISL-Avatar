
import * as THREE from "three";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { AVATAR_HEIGHT, isRigged, normalizeAvatar, parseAvatar } from "./avatarLoader";

const GLB_URL = new URL("../../../avatar/test-avatar.glb", import.meta.url);

function readGlb(): ArrayBuffer {
  const buf = readFileSync(GLB_URL);
  return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer;
}

describe("normalizeAvatar", () => {
  it("scales to the target height and puts the feet on the floor", () => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(2, 10, 2));
    mesh.position.set(5, 7, 3);
    const group = new THREE.Group();
    group.add(mesh);

    normalizeAvatar(group);

    const box = new THREE.Box3().setFromObject(group);
    expect(box.getSize(new THREE.Vector3()).y).toBeCloseTo(AVATAR_HEIGHT, 3);
    expect(box.min.y).toBeCloseTo(0, 3);
    expect(box.getCenter(new THREE.Vector3()).x).toBeCloseTo(0, 3);
  });
});

describe("isRigged", () => {
  it("is false for a plain mesh", () => {
    expect(isRigged(new THREE.Mesh())).toBe(false);
  });
});

describe("parseAvatar with the real test avatar", () => {
  it("loads a rigged model with animation clips", async () => {
    const avatar = await parseAvatar(readGlb());
    expect(isRigged(avatar.model)).toBe(true);
    expect(avatar.clips.length).toBeGreaterThan(0);
    expect(avatar.clips.map((c) => c.name)).toContain("Wave");
  });

  it("rejects a file that is not a valid GLB", async () => {
    await expect(parseAvatar(new ArrayBuffer(16))).rejects.toThrow();
  });
});
