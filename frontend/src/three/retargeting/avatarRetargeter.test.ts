import { readFileSync } from "node:fs";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { Landmark } from "../../types/landmarks";
import { parseAvatar } from "../avatarLoader";
import { AvatarRetargeter } from "./avatarRetargeter";

async function setup() {
  const file = readFileSync(new URL("../../../public/models/test-avatar.glb", import.meta.url));
  const { model } = await parseAvatar(
    file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength),
  );
  const arm = model.getObjectByName("UpperArmR") as THREE.Bone;
  return { retargeter: new AvatarRetargeter(model), arm };
}

/** Right arm stretched out sideways, far from the rest pose. */
const raised: Landmark[] = Array.from({ length: 17 }, () => [0, 0, 0]);
raised[5] = [200, 100, 1];
raised[6] = [100, 100, 1];
raised[8] = [20, 100, 1];
raised[10] = [20, 20, 1];

describe("AvatarRetargeter.blendTo", () => {
  it("approaches a pose in small steps and returns to rest", async () => {
    const { retargeter, arm } = await setup();
    const rest = arm.quaternion.clone();

    retargeter.blendTo(raised, 1);
    const full = rest.angleTo(arm.quaternion);
    retargeter.blendTo(null, 1);
    expect(arm.quaternion.angleTo(rest)).toBeCloseTo(0);

    retargeter.blendTo(raised, 0.25);
    expect(arm.quaternion.angleTo(rest)).toBeCloseTo(full * 0.25);

    for (let i = 0; i < 40; i += 1) retargeter.blendTo(null, 0.25);
    expect(arm.quaternion.angleTo(rest)).toBeCloseTo(0, 3);
  });
});
