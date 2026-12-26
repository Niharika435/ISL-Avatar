import * as THREE from "three";
import { describe, expect, it } from "vitest";
import {
  captureRestPose,
  restoreRestPose,
} from "./restPose";

function createTestSkeleton() {
  const root = new THREE.Bone();
  root.name = "Root";
  root.position.set(1, 0, 0);

  const child = new THREE.Bone();
  child.name = "Child";
  child.position.set(0, 2, 0);

  root.add(child);
  root.updateWorldMatrix(true, true);

  const skeleton = new THREE.Skeleton([root, child]);

  return { root, child, skeleton };
}

describe("restPose", () => {
  it("captures all bones and hierarchy", () => {
    const { skeleton } = createTestSkeleton();
    const pose = captureRestPose(skeleton);

    expect(pose.boneNames).toEqual(["Root", "Child"]);
    expect(pose.bones.size).toBe(2);
    expect(pose.bones.get("Root")?.parentName).toBeNull();
    expect(pose.bones.get("Child")?.parentName).toBe("Root");
  });

  it("captures world positions and child directions", () => {
    const { skeleton } = createTestSkeleton();
    const pose = captureRestPose(skeleton);

    const root = pose.bones.get("Root")!;
    const child = pose.bones.get("Child")!;

    expect(root.worldPosition.distanceTo(
      new THREE.Vector3(1, 0, 0)
    )).toBeCloseTo(0);

    expect(child.worldPosition.distanceTo(
      new THREE.Vector3(1, 2, 0)
    )).toBeCloseTo(0);

    expect(root.childDirection?.x).toBeCloseTo(0);
    expect(root.childDirection?.y).toBeCloseTo(1);
    expect(child.childDirection).toBeNull();
  });

  it("restores modified bones to their original transforms", () => {
    const { root, child, skeleton } = createTestSkeleton();
    const pose = captureRestPose(skeleton);

    root.position.set(5, 5, 5);
    root.rotation.set(0.5, 0.5, 0.5);
    child.position.set(9, 9, 9);
    child.scale.set(2, 2, 2);

    restoreRestPose(skeleton, pose);

    expect(root.position.distanceTo(
      new THREE.Vector3(1, 0, 0)
    )).toBeCloseTo(0);

    expect(root.quaternion.angleTo(
      pose.bones.get("Root")!.localQuaternion
    )).toBeCloseTo(0);

    expect(child.position.distanceTo(
      new THREE.Vector3(0, 2, 0)
    )).toBeCloseTo(0);

    expect(child.scale.distanceTo(
      new THREE.Vector3(1, 1, 1)
    )).toBeCloseTo(0);
  });
});
