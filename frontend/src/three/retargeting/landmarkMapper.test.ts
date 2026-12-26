import { describe, expect, it } from "vitest";
import type { Landmark } from "../../types/landmarks";
import { mapLandmarkFrame } from "./landmarkMapper";

/** Upright body facing the camera. Image y grows downward. */
function body(rightWrist: Landmark): Landmark[] {
  const points: Landmark[] = Array.from({ length: 17 }, () => [0, 0, 0]);
  points[5] = [200, 100, 1];
  points[6] = [100, 100, 1];
  points[8] = [90, 180, 1];
  points[10] = rightWrist;
  return points;
}

describe("mapLandmarkFrame", () => {
  it("tips a raised forearm toward the viewer", () => {
    const arm = mapLandmarkFrame(body([110, 100, 0.9]))!.right!;
    expect(arm.wrist.z).toBeGreaterThan(arm.elbow.z);
  });

  it("leaves a hanging forearm flat", () => {
    const arm = mapLandmarkFrame(body([90, 260, 0.9]))!.right!;
    expect(arm.wrist.z).toBeCloseTo(0);
  });

  it("drops an arm whose wrist has low confidence", () => {
    expect(mapLandmarkFrame(body([110, 100, 0.1]))!.right).toBeNull();
  });
});
