import * as THREE from "three";
import type { LoadedAvatar } from "../types/avatar";
import type { PlanItem } from "../types/sequence";
import {
  PLACEHOLDER_NAME,
  createCamera,
  createScene,
} from "./sceneSetup";
import {
  SequencePlayer,
  type LoadResult,
  type PlaybackSnapshot,
} from "./sequencePlayer";

export class Viewport {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly resizeObserver: ResizeObserver;
  private readonly clock = new THREE.Clock();
  private readonly container: HTMLElement;
  private player: SequencePlayer | null = null;

  constructor(container: HTMLElement) {
    this.container = container;
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

    this.scene = createScene();
    this.camera = createCamera(1);

    container.appendChild(this.renderer.domElement);
    this.handleResize();

    this.resizeObserver = new ResizeObserver(() => this.handleResize());
    this.resizeObserver.observe(container);
  }

  setAvatar(avatar: LoadedAvatar): void {
    this.removePlaceholder();
    this.player?.dispose();
    this.scene.add(avatar.model);
    this.player = new SequencePlayer(avatar.model, avatar.clips);
  }

  loadSequence(items: PlanItem[]): LoadResult | null {
    return this.player?.load(items) ?? null;
  }

  play(): boolean {
    return this.player?.play() ?? false;
  }

  pause(): void {
    this.player?.pause();
  }

  restart(): boolean {
    return this.player?.restart() ?? false;
  }

  setSpeed(speed: number): void {
    this.player?.setSpeed(speed);
  }

  subscribePlayback(
    listener: (snapshot: PlaybackSnapshot) => void,
  ): () => void {
    return this.player?.subscribe(listener) ?? (() => {});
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

        const materials = Array.isArray(obj.material)
          ? obj.material
          : [obj.material];

        materials.forEach((material) => material.dispose());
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
    const delta = Math.min(this.clock.getDelta(), 0.1);

    this.player?.update(delta);

    const placeholder = this.scene.getObjectByName(PLACEHOLDER_NAME);

    if (placeholder) {
      placeholder.rotation.y += delta * 0.8;
    }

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