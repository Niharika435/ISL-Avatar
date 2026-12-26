import * as THREE from "three";
import { describe, expect, it } from "vitest";
import {
  calculateLocalBoneRotation,
  directionBetween,
} from "./rotationMath";

describe("rotationMath", () => {
  it("rotates a bone direction toward the target", () => {
    const restWorld = new THREE.Quaternion();
    const parentWorld = new THREE.Quaternion();

    const result = calculateLocalBoneRotation({
      restWorldQuaternion: restWorld,
      parentRestWorldQuaternion: parentWorld,
      restChildDirection: new THREE.Vector3(-1, 0, 0),
      targetDirection: new THREE.Vector3(1, 0, 0),
    });

    expect(result).not.toBeNull();

    const resultingWorld = parentWorld.clone().multiply(result!);

    const rotated = new THREE.Vector3(-1, 0, 0)
      .applyQuaternion(resultingWorld);

    expect(rotated.x).toBeCloseTo(1);
    expect(rotated.y).toBeCloseTo(0);
    expect(rotated.z).toBeCloseTo(0);
  });

  it("accounts for the parent's world rotation", () => {
    const parentWorld = new THREE.Quaternion()
      .setFromAxisAngle(
        new THREE.Vector3(0, 0, 1),
        Math.PI / 2
      );

    const restWorld = parentWorld.clone();

    // Local Y points toward world -X after the parent's rotation.
    const restWorldDirection = new THREE.Vector3(-1, 0, 0);

    const result = calculateLocalBoneRotation({
      restWorldQuaternion: restWorld,
      parentRestWorldQuaternion: parentWorld,
      restChildDirection: restWorldDirection,
      targetDirection: new THREE.Vector3(1, 0, 0),
    });

    expect(result).not.toBeNull();

    const localDirection = new THREE.Vector3(-1, 0, 0)
      .applyQuaternion(restWorld.clone().invert());

    const resultingWorld = parentWorld.clone().multiply(result!);

    const rotated = localDirection.applyQuaternion(resultingWorld);

    expect(rotated.x).toBeCloseTo(1);
    expect(rotated.y).toBeCloseTo(0);
    expect(rotated.z).toBeCloseTo(0);
  });

  it("returns null for a zero-length direction", () => {
    const result = calculateLocalBoneRotation({
      restWorldQuaternion: new THREE.Quaternion(),
      parentRestWorldQuaternion: new THREE.Quaternion(),
      restChildDirection: new THREE.Vector3(),
      targetDirection: new THREE.Vector3(1, 0, 0),
    });

    expect(result).toBeNull();
  });

  it("calculates direction between two points", () => {
    const result = directionBetween(
      new THREE.Vector3(0, 0, 0),
      new THREE.Vector3(0, 3, 0)
    );

    expect(result?.x).toBeCloseTo(0);
    expect(result?.y).toBeCloseTo(1);
    expect(result?.z).toBeCloseTo(0);
  });

  it("returns null for identical points", () => {
    const point = new THREE.Vector3(1, 2, 3);

    expect(directionBetween(point, point)).toBeNull();
  });
});
