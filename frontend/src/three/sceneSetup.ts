import * as THREE from "three";

/** Name of the temporary stand-in shape (removed in Task 1.3 when the real avatar loads). */
export const PLACEHOLDER_NAME = "placeholder";

/** Builds the 3D scene: background, lights, floor grid, and a placeholder shape. No browser needed. */
export function createScene(): THREE.Scene {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x1e2330);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x444466, 1.0));

  const keyLight = new THREE.DirectionalLight(0xffffff, 1.5);
  keyLight.position.set(2, 4, 3);
  scene.add(keyLight);

  scene.add(new THREE.GridHelper(10, 20, 0x555a6e, 0x333849));

  const placeholder = new THREE.Mesh(
    new THREE.BoxGeometry(0.6, 1.6, 0.4),
    new THREE.MeshStandardMaterial({ color: 0x4f9dff }),
  );
  placeholder.name = PLACEHOLDER_NAME;
  placeholder.position.y = 0.8;
  scene.add(placeholder);

  return scene;
}

/** Creates a camera that looks at roughly chest height from the front. */
export function createCamera(aspect: number): THREE.PerspectiveCamera {
  const camera = new THREE.PerspectiveCamera(35, aspect, 0.1, 100);
  camera.position.set(0, 1.4, 4);
  camera.lookAt(0, 1.0, 0);
  return camera;
}