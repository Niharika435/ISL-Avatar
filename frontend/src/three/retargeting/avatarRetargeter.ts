
import * as THREE from "three";
import type { Landmark } from "../../types/landmarks";
import {
  captureRestPose,
  restoreRestPose,
  type AvatarRestPose,
} from "./restPose";
import { mapLandmarkFrame } from "./landmarkMapper";

export type ArmMode = "right" | "left" | "both";

const BONE_NAMES = {
  leftUpper: "UpperArmL",
  leftLower: "LowerArmL",
  rightUpper: "UpperArmR",
  rightLower: "LowerArmR",
} as const;

export class AvatarRetargeter {
  private readonly model: THREE.Object3D;
  private readonly skeleton: THREE.Skeleton;
  private readonly restPose: AvatarRestPose;
  private readonly bones = new Map<string, THREE.Bone>();

  private armMode: ArmMode = "right";

  constructor(model: THREE.Object3D) {
    this.model = model;

    let skeleton: THREE.Skeleton | undefined;

    model.traverse((object) => {
      if (!skeleton && object instanceof THREE.SkinnedMesh) {
        skeleton = object.skeleton;
      }
    });

    if (!skeleton) {
      throw new Error("Avatar has no skinned mesh or skeleton.");
    }

    this.skeleton = skeleton;
    this.restPose = captureRestPose(skeleton);

    for (const bone of skeleton.bones) {
      this.bones.set(bone.name, bone);
    }

    for (const name of Object.values(BONE_NAMES)) {
      if (!this.bones.has(name)) {
        throw new Error(`Avatar is missing required bone: ${name}`);
      }
    }
  }

  setArmMode(mode: ArmMode): void {
    this.armMode = mode;
    this.reset();
  }

  getArmMode(): ArmMode {
    return this.armMode;
  }

  reset(): void {
    restoreRestPose(this.skeleton, this.restPose);
    this.model.updateMatrixWorld(true);
  }

  /**
   * Moves the arm bones a fraction `alpha` (0 to 1) from where they are now
   * toward this frame, or toward the rest pose when body is null. This avoids
   * jumps between signs and when a wrist drops in or out of confidence.
   */
  blendTo(body: Landmark[] | null, alpha: number): void {
    const bones = Object.values(BONE_NAMES).map((name) => this.bones.get(name)!);
    const previous = bones.map((bone) => bone.quaternion.clone());

    if (body) this.update(body);
    else this.reset();

    bones.forEach((bone, i) => {
      bone.quaternion.copy(previous[i].slerp(bone.quaternion, alpha));
    });

    this.model.updateMatrixWorld(true);
  }

  update(body: Landmark[]): boolean {
    const frame = mapLandmarkFrame(body);

    if (!frame) return false;

    this.reset();

    if (
      (this.armMode === "left" || this.armMode === "both") &&
      frame.left
    ) {
      this.rotateBone(
        BONE_NAMES.leftUpper,
        frame.left.shoulder,
        frame.left.elbow
      );

      this.rotateBone(
        BONE_NAMES.leftLower,
        frame.left.elbow,
        frame.left.wrist
      );
    }

    if (
      (this.armMode === "right" || this.armMode === "both") &&
      frame.right
    ) {
      this.rotateBone(
        BONE_NAMES.rightUpper,
        frame.right.shoulder,
        frame.right.elbow
      );

      this.rotateBone(
        BONE_NAMES.rightLower,
        frame.right.elbow,
        frame.right.wrist
      );
    }

    this.model.updateMatrixWorld(true);
    return true;
  }

  private rotateBone(
    boneName: string,
    start: THREE.Vector3,
    end: THREE.Vector3
  ): void {
    const bone = this.bones.get(boneName);
    const rest = this.restPose.bones.get(boneName);

    if (!bone || !rest?.childDirection) return;

    const targetDirection = end.clone().sub(start);

    if (
      targetDirection.lengthSq() < 1e-10 ||
      rest.childDirection.lengthSq() < 1e-10
    ) {
      return;
    }

    targetDirection.normalize();

    const worldDelta = new THREE.Quaternion().setFromUnitVectors(
      rest.childDirection.clone().normalize(),
      targetDirection
    );

    const desiredWorldQuaternion = worldDelta
      .multiply(rest.worldQuaternion.clone())
      .normalize();

    const parentWorld = bone.parent
      ? bone.parent.getWorldQuaternion(new THREE.Quaternion())
      : new THREE.Quaternion();

    bone.quaternion.copy(
      parentWorld
        .invert()
        .multiply(desiredWorldQuaternion)
        .normalize()
    );

    bone.updateWorldMatrix(true, true);
  }
}
