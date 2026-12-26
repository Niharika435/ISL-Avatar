import * as THREE from "three";

export interface BoneRestTransform {
  name: string;
  parentName: string | null;
  localPosition: THREE.Vector3;
  localQuaternion: THREE.Quaternion;
  localScale: THREE.Vector3;
  worldPosition: THREE.Vector3;
  worldQuaternion: THREE.Quaternion;
  childDirection: THREE.Vector3 | null;
}

export interface AvatarRestPose {
  bones: Map<string, BoneRestTransform>;
  boneNames: string[];
}

export function captureRestPose(
  skeleton: THREE.Skeleton
): AvatarRestPose {
  const bones = new Map<string, BoneRestTransform>();

  for (const bone of skeleton.bones) {
    const worldPosition = bone.getWorldPosition(
      new THREE.Vector3()
    );

    const worldQuaternion = bone.getWorldQuaternion(
      new THREE.Quaternion()
    );

    const childBone = bone.children.find(
      (child): child is THREE.Bone =>
        child instanceof THREE.Bone
    );

    let childDirection: THREE.Vector3 | null = null;

    if (childBone) {
      const childWorldPosition = childBone.getWorldPosition(
        new THREE.Vector3()
      );

      childDirection = childWorldPosition
        .sub(worldPosition)
        .normalize();
    }

    bones.set(bone.name, {
      name: bone.name,
      parentName:
        bone.parent instanceof THREE.Bone
          ? bone.parent.name
          : null,
      localPosition: bone.position.clone(),
      localQuaternion: bone.quaternion.clone(),
      localScale: bone.scale.clone(),
      worldPosition: worldPosition.clone(),
      worldQuaternion: worldQuaternion.clone(),
      childDirection,
    });
  }

  return {
    bones,
    boneNames: [...bones.keys()],
  };
}

export function restoreRestPose(
  skeleton: THREE.Skeleton,
  restPose: AvatarRestPose
): void {
  for (const bone of skeleton.bones) {
    const rest = restPose.bones.get(bone.name);

    if (!rest) continue;

    bone.position.copy(rest.localPosition);
    bone.quaternion.copy(rest.localQuaternion);
    bone.scale.copy(rest.localScale);
  }

  skeleton.bones[0]?.updateWorldMatrix(true, true);
}
