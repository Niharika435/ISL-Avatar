
import type * as THREE from "three";

/** Result of loading an avatar GLB file. */
export interface LoadedAvatar {
  /** The 3D model, ready to add to a scene. */
  model: THREE.Object3D;
  /** Animation clips found inside the file. */
  clips: THREE.AnimationClip[];
}
