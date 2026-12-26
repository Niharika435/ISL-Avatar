import * as THREE from "three";

export interface BoneRotationInput {
  restWorldQuaternion: THREE.Quaternion;
  parentRestWorldQuaternion: THREE.Quaternion;
  restChildDirection: THREE.Vector3;
  targetDirection: THREE.Vector3;
}

/**
 * restChildDirection and targetDirection are WORLD-space directions.
 * Returns the desired LOCAL bone quaternion.
 */
export function calculateLocalBoneRotation(
  input: BoneRotationInput
): THREE.Quaternion | null {
  const {
    restWorldQuaternion,
    parentRestWorldQuaternion,
    restChildDirection,
    targetDirection,
  } = input;

  if (
    restChildDirection.lengthSq() < 1e-10 ||
    targetDirection.lengthSq() < 1e-10
  ) {
    return null;
  }

  const restDirection = restChildDirection.clone().normalize();
  const target = targetDirection.clone().normalize();

  // World-space change needed to align the original direction.
  const worldDelta = new THREE.Quaternion()
    .setFromUnitVectors(restDirection, target);

  // Apply the world-space change to the original bone orientation.
  const desiredWorldQuaternion = worldDelta
    .multiply(restWorldQuaternion.clone())
    .normalize();

  // Convert the desired world orientation into local space.
  return parentRestWorldQuaternion
    .clone()
    .invert()
    .multiply(desiredWorldQuaternion)
    .normalize();
}

export function directionBetween(
  start: THREE.Vector3,
  end: THREE.Vector3
): THREE.Vector3 | null {
  const direction = end.clone().sub(start);

  if (direction.lengthSq() < 1e-10) {
    return null;
  }

  return direction.normalize();
}
