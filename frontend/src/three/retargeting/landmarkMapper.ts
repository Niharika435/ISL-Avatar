
import * as THREE from "three";
import type { Landmark } from "../../types/landmarks";

export interface ArmLandmarks {
  shoulder: THREE.Vector3;
  elbow: THREE.Vector3;
  wrist: THREE.Vector3;
}

export interface MappedLandmarkFrame {
  left: ArmLandmarks | null;
  right: ArmLandmarks | null;
}

const CONFIDENCE_THRESHOLD = 0.3;
const MIN_SEGMENT_LENGTH = 0.015;
const MAX_SEGMENT_LENGTH = 2.5;

/**
 * How far a raised forearm is tipped toward the viewer, as a multiple of its
 * on-screen length. The landmarks are 2D, so this depth is NOT measured: it is
 * a display choice that keeps the hand in front of the avatar's large head.
 */
export const FORWARD_LIFT = 1.2;

function valid(point: Landmark | undefined): point is Landmark {
  return Boolean(
    point &&
      point.length >= 3 &&
      point.every(Number.isFinite) &&
      point[2] >= CONFIDENCE_THRESHOLD
  );
}

function toCameraPlane(
  point: Landmark,
  centerX: number,
  centerY: number,
  scale: number
): THREE.Vector3 {
  return new THREE.Vector3(
    (point[0] - centerX) / scale,
    (centerY - point[1]) / scale,
    0
  );
}

/** 0 for a hanging forearm, 0.5 for horizontal, 1 for pointing straight up. */
function liftForearm(arm: ArmLandmarks): void {
  const length = arm.elbow.distanceTo(arm.wrist);
  const raise = ((arm.wrist.y - arm.elbow.y) / length + 1) / 2;
  arm.wrist.z = arm.elbow.z + FORWARD_LIFT * length * raise * raise;
}

function validArmGeometry(arm: ArmLandmarks): boolean {
  const upperLength = arm.shoulder.distanceTo(arm.elbow);
  const lowerLength = arm.elbow.distanceTo(arm.wrist);

  return (
    upperLength >= MIN_SEGMENT_LENGTH &&
    lowerLength >= MIN_SEGMENT_LENGTH &&
    upperLength <= MAX_SEGMENT_LENGTH &&
    lowerLength <= MAX_SEGMENT_LENGTH
  );
}

export function mapLandmarkFrame(
  body: Landmark[]
): MappedLandmarkFrame | null {
  if (!body || body.length < 11) {
    return null;
  }

  // COCO WholeBody 133 body landmark indices.
  const leftShoulder = body[5];
  const rightShoulder = body[6];

  if (!valid(leftShoulder) || !valid(rightShoulder)) {
    return null;
  }

  const shoulderWidth = Math.hypot(
    rightShoulder[0] - leftShoulder[0],
    rightShoulder[1] - leftShoulder[1]
  );

  if (shoulderWidth < 1e-5) {
    return null;
  }

  const centerX = (leftShoulder[0] + rightShoulder[0]) / 2;
  const centerY = (leftShoulder[1] + rightShoulder[1]) / 2;

  function mapArm(
    shoulder: Landmark,
    elbow: Landmark | undefined,
    wrist: Landmark | undefined
  ): ArmLandmarks | null {
    if (!valid(elbow) || !valid(wrist)) {
      return null;
    }

    const arm: ArmLandmarks = {
      shoulder: toCameraPlane(
        shoulder,
        centerX,
        centerY,
        shoulderWidth
      ),
      elbow: toCameraPlane(
        elbow,
        centerX,
        centerY,
        shoulderWidth
      ),
      wrist: toCameraPlane(
        wrist,
        centerX,
        centerY,
        shoulderWidth
      ),
    };

    if (!validArmGeometry(arm)) {
      return null;
    }

    liftForearm(arm);

    return arm;
  }

  return {
    // Anatomical left: shoulder 5, elbow 7, wrist 9.
    left: mapArm(leftShoulder, body[7], body[9]),

    // Anatomical right: shoulder 6, elbow 8, wrist 10.
    right: mapArm(rightShoulder, body[8], body[10]),
  };
}
