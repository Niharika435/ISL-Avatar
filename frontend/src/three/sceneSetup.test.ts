import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { PLACEHOLDER_NAME, createCamera, createScene } from "./sceneSetup";

describe("createScene", () => {
  it("contains at least one light", () => {
    const scene = createScene();
    const lights: THREE.Light[] = [];
    scene.traverse((o) => {
      if (o instanceof THREE.Light) lights.push(o);
    });
    expect(lights.length).toBeGreaterThanOrEqual(2);
  });

  it("contains the placeholder shape", () => {
    const scene = createScene();
    expect(scene.getObjectByName(PLACEHOLDER_NAME)).toBeDefined();
  });
});

describe("createCamera", () => {
  it("uses the aspect ratio it is given", () => {
    expect(createCamera(2).aspect).toBe(2);
  });
});