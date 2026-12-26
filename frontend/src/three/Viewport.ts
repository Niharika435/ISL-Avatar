
import * as THREE from "three";
import type { LoadedAvatar } from "../types/avatar";
import type { SignLandmarks } from "../types/landmarks";
import type { PlanItem } from "../types/sequence";
import {
  SequencePlayer,
  type PlaybackSnapshot,
  type LoadResult,
} from "./sequencePlayer";
import { LandmarkPlayer, type LandmarkClip } from "./landmarkPlayer";
import type { ArmMode } from "./retargeting/avatarRetargeter";
import { AvatarRetargeter } from "./retargeting/avatarRetargeter";

const DEFAULT_SNAPSHOT: PlaybackSnapshot = {
  state: "idle",
  currentPosition: null,
  elapsedMs: 0,
  totalMs: 0,
  speed: 1,
};

export class Viewport {
  private readonly container: HTMLElement;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly resizeObserver: ResizeObserver;

  private model: THREE.Object3D | null = null;
  private player: SequencePlayer | null = null;
  private playerUnsubscribe: (() => void) | null = null;
  private retargeter: AvatarRetargeter | null = null;

  private landmarks: LandmarkPlayer | null = null;
  private speed = 1;

  private readonly listeners = new Set<
    (snapshot: PlaybackSnapshot) => void
  >();

  private running = false;
  private animationFrame = 0;
  private previousTime = 0;

  constructor(container: HTMLElement) {
    this.container = container;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xf1f3f5);

    this.camera = new THREE.PerspectiveCamera(
      35,
      1,
      0.1,
      100
    );

    this.camera.position.set(0, 0.9, 3.5);
    this.camera.lookAt(0, 0.8, 0);

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
    });

    this.renderer.setPixelRatio(
      Math.min(window.devicePixelRatio || 1, 2)
    );

    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1;

    this.container.appendChild(this.renderer.domElement);

    const ambient = new THREE.HemisphereLight(
      0xffffff,
      0x777777,
      2
    );

    this.scene.add(ambient);

    const keyLight = new THREE.DirectionalLight(
      0xffffff,
      2
    );

    keyLight.position.set(2, 4, 4);
    this.scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(
      0xffffff,
      1
    );

    fillLight.position.set(-3, 2, -2);
    this.scene.add(fillLight);

    this.resizeObserver = new ResizeObserver(() => {
      this.resize();
    });

    this.resizeObserver.observe(this.container);
    this.resize();
  }

  start(): void {
    if (this.running) return;

    this.running = true;
    this.previousTime = performance.now();

    this.animationFrame = requestAnimationFrame(
      this.animate
    );
  }

  private animate = (time: number): void => {
    if (!this.running) return;

    const deltaSeconds = Math.min(
      (time - this.previousTime) / 1000,
      0.1
    );

    this.previousTime = time;

    this.tick(deltaSeconds);

    this.renderer.render(this.scene, this.camera);

    this.animationFrame = requestAnimationFrame(
      this.animate
    );
  };

  private resize(): void {
    const width = Math.max(
      this.container.clientWidth,
      1
    );

    const height = Math.max(
      this.container.clientHeight,
      1
    );

    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();

    this.renderer.setSize(width, height, false);
  }

  setAvatar(avatar: LoadedAvatar): void {
    this.stopLandmarkPlayback();

    this.playerUnsubscribe?.();
    this.playerUnsubscribe = null;

    this.player?.dispose();
    this.player = null;

    if (this.model) {
      this.scene.remove(this.model);
    }

    this.model = avatar.model;

    this.model.updateMatrixWorld(true);

    this.scene.add(this.model);

    this.player = new SequencePlayer(
      avatar.model,
      avatar.clips
    );

    this.playerUnsubscribe = this.player.subscribe(
      () => this.emitSnapshot()
    );

    this.retargeter = new AvatarRetargeter(
      avatar.model
    );

    this.landmarks = new LandmarkPlayer(this.retargeter);
    this.landmarks.subscribe(() => this.emitSnapshot());

    this.emitSnapshot();
  }

  loadSequence(items: PlanItem[]): LoadResult {
    this.stopLandmarkPlayback();

    if (!this.player) {
      return {
        playableCount: 0,
        skippedClips: items
          .map((item) => item.animation_clip)
          .filter((name): name is string => Boolean(name)),
      };
    }

    return this.player.load(items);
  }

  subscribePlayback(
    listener: (snapshot: PlaybackSnapshot) => void
  ): () => void {
    this.listeners.add(listener);

    listener(this.getSnapshot());

    return () => {
      this.listeners.delete(listener);
    };
  }

  private getSnapshot(): PlaybackSnapshot {
    if (this.landmarks?.loaded) return this.landmarks.snapshot();

    return this.player?.snapshot() ?? DEFAULT_SNAPSHOT;
  }

  private emitSnapshot(): void {
    const snapshot = this.getSnapshot();

    this.listeners.forEach((listener) => {
      listener(snapshot);
    });
  }

  setSpeed(speed: number): void {
    this.speed = speed;
    this.player?.setSpeed(speed);
    this.landmarks?.setSpeed(speed);
    this.emitSnapshot();
  }

  /** Loads one sign, for the individual dataset test. */
  loadLandmarkSequence(data: SignLandmarks): boolean {
    return this.loadLandmarkSequences([{ position: 0, data }]);
  }

  /** Loads several signs to be played in order. */
  loadLandmarkSequences(clips: LandmarkClip[]): boolean {
    if (!this.landmarks) return false;

    this.player?.pause();
    this.landmarks.setSpeed(this.speed);

    const loaded = this.landmarks.load(clips);
    this.emitSnapshot();

    return loaded;
  }

  setLandmarkArmMode(mode: ArmMode): boolean {
    if (!this.retargeter) return false;

    this.retargeter.setArmMode(mode);
    if (this.landmarks?.loaded) this.landmarks.restart();

    return true;
  }

  playLandmarkSequence(): boolean {
    return this.landmarks?.restart() ?? false;
  }

  stopLandmarkPlayback(): void {
    this.landmarks?.clear();
    this.emitSnapshot();
  }

  play(): void {
    if (this.landmarks?.loaded) this.landmarks.play();
    else this.player?.play();
  }

  pause(): void {
    if (this.landmarks?.loaded) this.landmarks.pause();
    else this.player?.pause();
  }

  restart(): void {
    if (this.landmarks?.loaded) this.landmarks.restart();
    else this.player?.restart();
  }

  tick(deltaSeconds: number): void {
    if (this.landmarks?.loaded) this.landmarks.update(deltaSeconds);
    else this.player?.update(deltaSeconds);
  }

  dispose(): void {
    this.running = false;

    cancelAnimationFrame(this.animationFrame);

    this.resizeObserver.disconnect();

    this.playerUnsubscribe?.();
    this.playerUnsubscribe = null;

    this.player?.dispose();
    this.player = null;

    this.retargeter?.reset();
    this.retargeter = null;
    this.landmarks = null;

    if (this.model) {
      this.scene.remove(this.model);
      this.model = null;
    }

    this.renderer.dispose();

    this.renderer.domElement.remove();

    this.listeners.clear();
  }
}
