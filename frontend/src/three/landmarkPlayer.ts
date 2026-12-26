import type { Landmark, SignLandmarks } from "../types/landmarks";
import {
  MAX_SPEED,
  MIN_SPEED,
  type PlaybackSnapshot,
  type PlaybackState,
} from "./sequencePlayer";

/** Used when a clip does not record its frame rate. An assumption, not a measurement. */
export const DEFAULT_FPS = 30;
/** Rest pause after every sign, so consecutive signs stay distinct. */
export const REST_GAP_MS = 300;
/** Time constant of the pose smoothing, in playback time. */
export const SMOOTHING_MS = 60;

export interface LandmarkClip {
  /** Position of this sign in the requested sentence. */
  position: number;
  data: SignLandmarks;
}

/** Moves the avatar a fraction `alpha` toward a frame, or toward rest for null. */
export interface PoseDriver {
  blendTo(body: Landmark[] | null, alpha: number): void;
}

function clipMs({ data }: LandmarkClip): number {
  return (data.body.length / (data.fps || DEFAULT_FPS)) * 1000;
}

/** Plays one or more landmark clips in order. Knows nothing about rendering. */
export class LandmarkPlayer {
  private clips: LandmarkClip[] = [];
  private starts: number[] = [];
  private totalMs = 0;
  private elapsedMs = 0;
  private state: PlaybackState = "idle";
  private speed = 1;
  private lastEmitted = "";
  private readonly listeners = new Set<(s: PlaybackSnapshot) => void>();
  private readonly driver: PoseDriver;

  constructor(driver: PoseDriver) {
    this.driver = driver;
  }

  get loaded(): boolean {
    return this.clips.length > 0;
  }

  /** Replaces whatever was loaded. Clips without frames are ignored. */
  load(clips: LandmarkClip[]): boolean {
    this.clips = clips.filter((clip) => clip.data.body.length > 0);
    this.starts = [];
    this.totalMs = 0;

    for (const clip of this.clips) {
      this.starts.push(this.totalMs);
      this.totalMs += clipMs(clip) + REST_GAP_MS;
    }

    this.elapsedMs = 0;
    this.state = "idle";
    this.driver.blendTo(null, 1);
    this.emitIfChanged();

    return this.loaded;
  }

  clear(): void {
    this.load([]);
  }

  /** Starts, resumes, or (after finishing) replays. */
  play(): boolean {
    if (!this.loaded) return false;
    if (this.state === "finished") this.elapsedMs = 0;

    this.state = "playing";
    this.emitIfChanged();
    return true;
  }

  pause(): void {
    if (this.state !== "playing") return;
    this.state = "paused";
    this.emitIfChanged();
  }

  restart(): boolean {
    this.elapsedMs = 0;
    return this.play();
  }

  setSpeed(speed: number): void {
    if (!Number.isFinite(speed) || speed < MIN_SPEED || speed > MAX_SPEED) return;
    this.speed = speed;
    this.emitIfChanged();
  }

  update(deltaSeconds: number): void {
    if (this.state !== "playing") return;

    const stepMs = deltaSeconds * 1000 * this.speed;
    this.elapsedMs = Math.min(this.elapsedMs + stepMs, this.totalMs);

    const done = this.elapsedMs >= this.totalMs;
    this.driver.blendTo(
      this.currentFrame(),
      done ? 1 : 1 - Math.exp(-stepMs / SMOOTHING_MS),
    );

    if (done) this.state = "finished";
    this.emitIfChanged();
  }

  snapshot(): PlaybackSnapshot {
    const index = this.currentIndex();

    return {
      state: this.state,
      currentPosition:
        this.state === "idle" || index < 0 ? null : this.clips[index].position,
      elapsedMs: this.elapsedMs,
      totalMs: this.totalMs,
      speed: this.speed,
    };
  }

  subscribe(listener: (s: PlaybackSnapshot) => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  private currentIndex(): number {
    let index = -1;
    this.starts.forEach((start, i) => {
      if (this.elapsedMs >= start) index = i;
    });
    return index;
  }

  /** The frame due now, or null during the rest gap. */
  private currentFrame(): Landmark[] | null {
    const index = this.currentIndex();
    if (index < 0) return null;

    const { data } = this.clips[index];
    const local = this.elapsedMs - this.starts[index];
    const frame = Math.floor((local / 1000) * (data.fps || DEFAULT_FPS));

    return data.body[frame] ?? null;
  }

  private emitIfChanged(): void {
    const snapshot = this.snapshot();
    const key = `${snapshot.state}|${snapshot.currentPosition}|${snapshot.speed}|${snapshot.totalMs}`;
    if (key === this.lastEmitted) return;

    this.lastEmitted = key;
    this.listeners.forEach((listener) => listener(snapshot));
  }
}
