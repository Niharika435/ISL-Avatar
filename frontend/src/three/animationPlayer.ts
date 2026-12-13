import * as THREE from "three";

/**
 * Plays animation clips on an avatar model (PRD FR-020).
 * Wraps Three.js AnimationMixer so the rest of the app never touches it directly.
 */
export class AnimationPlayer {
  private readonly mixer: THREE.AnimationMixer;
  private readonly clips = new Map<string, THREE.AnimationClip>();
  private readonly model: THREE.Object3D;
  private current: THREE.AnimationAction | null = null;

  constructor(model: THREE.Object3D, clips: THREE.AnimationClip[]) {
    this.model = model;
    this.mixer = new THREE.AnimationMixer(model);
    clips.forEach((clip) => this.clips.set(clip.name, clip));
  }

  /** Names of all clips available on this avatar. */
  get clipNames(): string[] {
    return [...this.clips.keys()];
  }

  hasClip(name: string): boolean {
    return this.clips.has(name);
  }

  /** True while a clip is actively playing (false once it has finished). */
  get isPlaying(): boolean {
    return this.current?.isRunning() ?? false;
  }

  /** Seconds into the current clip (0 if nothing has played). */
  get currentTime(): number {
    return this.current?.time ?? 0;
  }

  /**
   * Plays one clip once from the start, then holds its last pose.
   * Returns false if the clip does not exist. We never substitute another clip.
   */
  play(name: string): boolean {
    const clip = this.clips.get(name);
    if (!clip) return false;

    this.current?.stop();
    const action = this.mixer.clipAction(clip);
    action.reset();
    action.setLoop(THREE.LoopOnce, 1);
    action.clampWhenFinished = true;
    action.play();
    this.current = action;
    return true;
  }

  /** Advance the animation. Call once per frame with the seconds since the last frame. */
  update(deltaSeconds: number): void {
    this.mixer.update(deltaSeconds);
  }

  dispose(): void {
    this.mixer.stopAllAction();
    this.mixer.uncacheRoot(this.model);
    this.current = null;
  }
}