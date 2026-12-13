import * as THREE from "three";
import type { LoadedAvatar } from "../types/avatar";
import { AnimationPlayer } from "./animationPlayer";
import { PLACEHOLDER_NAME, createCamera, createScene } from "./sceneSetup";

/**
 * Owns the WebGL renderer and the render loop for one container element.
 * Call start() to begin drawing and dispose() to clean everything up.
 */
export class Viewport {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly resizeObserver: ResizeObserver;
  private readonly clock = new THREE.Clock();
  private readonly container: HTMLElement;
  private player: AnimationPlayer | null = null;

  constructor(container: HTMLElement) {
    this.container = container;
    // Throws if the browser has no WebGL; the React component guards against that.
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

    this.scene = createScene();
    this.camera = createCamera(1);

    container.appendChild(this.renderer.domElement);
    this.handleResize();

    this.resizeObserver = new ResizeObserver(() => this.handleResize());
    this.resizeObserver.observe(container);
  }

  /** Shows the loaded avatar in the scene and removes the placeholder shape. */
  setAvatar(avatar: LoadedAvatar): void {
    this.removePlaceholder();
    this.player?.dispose();
    this.scene.add(avatar.model);
    this.player = new AnimationPlayer(avatar.model, avatar.clips);
  }

  /** Plays a named clip on the avatar once. Returns false if there is no avatar or no such clip. */
  playClip(name: string): boolean {
    return this.player?.play(name) ?? false;
  }

  start(): void {
    this.clock.start();
    this.renderer.setAnimationLoop(this.tick);
  }

  stop(): void {
    this.renderer.setAnimationLoop(null);
  }

  dispose(): void {
    this.stop();
    this.player?.dispose();
    this.player = null;
    this.resizeObserver.disconnect();
    this.scene.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.geometry.dispose();
        const materials = Array.isArray(obj.material) ? obj.material : [obj.material];
        materials.forEach((m) => m.dispose());
      }
    });
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }

  private removePlaceholder(): void {
    const placeholder = this.scene.getObjectByName(PLACEHOLDER_NAME);
    if (placeholder instanceof THREE.Mesh) {
      placeholder.removeFromParent();
      placeholder.geometry.dispose();
      (placeholder.material as THREE.Material).dispose();
    }
  }

  private readonly tick = (): void => {
    const delta = this.clock.getDelta();
    this.player?.update(delta);
    const placeholder = this.scene.getObjectByName(PLACEHOLDER_NAME);
    if (placeholder) placeholder.rotation.y += delta * 0.8; // proves the render loop is running
    this.renderer.render(this.scene, this.camera);
  };

  private handleResize(): void {
    const width = this.container.clientWidth;
    const height = this.container.clientHeight;
    if (width === 0 || height === 0) return;
    this.renderer.setSize(width, height);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }
}