
import * as THREE from "three";
import { GLTFLoader, type GLTF } from "three/addons/loaders/GLTFLoader.js";
import type { LoadedAvatar } from "../types/avatar";

/** Standard avatar height in scene units, so every avatar fits the camera the same way. */
export const AVATAR_HEIGHT = 1.6;

/** True if the model contains at least one skinned (rigged) mesh. */
export function isRigged(model: THREE.Object3D): boolean {
  let rigged = false;
  model.traverse((obj) => {
    if (obj instanceof THREE.SkinnedMesh) rigged = true;
  });
  return rigged;
}

/** Scales the model to a standard height, centers it left/right, and stands its feet on the floor (y = 0). */
export function normalizeAvatar(model: THREE.Object3D, targetHeight = AVATAR_HEIGHT): void {
  model.updateMatrixWorld(true);
  const size = new THREE.Box3().setFromObject(model).getSize(new THREE.Vector3());
  if (size.y === 0) return;

  model.scale.multiplyScalar(targetHeight / size.y);
  model.updateMatrixWorld(true);

  const box = new THREE.Box3().setFromObject(model);
  const center = box.getCenter(new THREE.Vector3());
  model.position.x -= center.x;
  model.position.z -= center.z;
  model.position.y -= box.min.y;
  model.updateMatrixWorld(true);
}

function toLoadedAvatar(gltf: GLTF): LoadedAvatar {
  if (!isRigged(gltf.scene)) {
    throw new Error("This file has no rigged (skinned) mesh, so it cannot be used as an avatar.");
  }
  normalizeAvatar(gltf.scene);
  return { model: gltf.scene, clips: gltf.animations };
}

/** Parses GLB file data (already downloaded) into an avatar. */
export function parseAvatar(data: ArrayBuffer): Promise<LoadedAvatar> {
  return new Promise((resolve, reject) => {
    new GLTFLoader().parse(
      data,
      "",
      (gltf) => {
        try {
          resolve(toLoadedAvatar(gltf));
        } catch (err) {
          reject(err);
        }
      },
      (err) => reject(err instanceof Error ? err : new Error("Could not read the avatar file.")),
    );
  });
}

/** Downloads a GLB file from a URL and parses it into an avatar. */
export async function loadAvatar(url: string): Promise<LoadedAvatar> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Avatar file could not be downloaded (HTTP ${response.status}).`);
  }
  return parseAvatar(await response.arrayBuffer());
}
