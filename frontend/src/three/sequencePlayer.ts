import * as THREE from "three";
import type { PlanItem } from "../types/sequence";
import {
  buildSchedule,
  scheduleEndMs,
  weightsAt,
  type ScheduleItem,
} from "./schedule";

export type PlaybackState = "idle" | "playing" | "paused" | "finished";

export interface PlaybackSnapshot {
  state: PlaybackState;
  currentPosition: number | null;
  elapsedMs: number;
  totalMs: number;
  speed: number;
}

export interface LoadResult {
  playableCount: number;
  skippedClips: string[];
}

export const MIN_SPEED = 0.1;
export const MAX_SPEED = 4;

export class SequencePlayer {
  private readonly mixer: THREE.AnimationMixer;
  private readonly model: THREE.Object3D;
  private readonly clips = new Map<string, THREE.AnimationClip>();
  private readonly listeners = new Set<(snapshot: PlaybackSnapshot) => void>();

  private actions: THREE.AnimationAction[] = [];
  private schedule: ScheduleItem[] = [];
  private totalMs = 0;
  private elapsedMs = 0;
  private state: PlaybackState = "idle";
  private speed = 1;
  private currentPosition: number | null = null;
  private lastEmitted = "";

  constructor(model: THREE.Object3D, clips: THREE.AnimationClip[]) {
    this.model = model;
    this.mixer = new THREE.AnimationMixer(model);
    clips.forEach((clip) => this.clips.set(clip.name, clip));
  }

  load(items: PlanItem[]): LoadResult {
    this.clearActions();

    const requested = buildSchedule(items);
    this.schedule = buildSchedule(items, (name) => this.clips.has(name));

    const kept = new Set(this.schedule.map((s) => s.position));
    const skippedClips = requested
      .filter((s) => !kept.has(s.position))
      .map((s) => s.clipName);

    this.actions = this.schedule.map((entry) => {
      const clip = this.clips.get(entry.clipName) as THREE.AnimationClip;
      const action = this.mixer.clipAction(clip.clone());

      action.play();
      action.paused = true;
      action.enabled = false;

      return action;
    });

    this.totalMs = scheduleEndMs(this.schedule);
    this.elapsedMs = 0;
    this.state = "idle";

    this.applyPose();
    this.emitIfChanged();

    return {
      playableCount: this.schedule.length,
      skippedClips,
    };
  }

  play(): boolean {
    if (this.schedule.length === 0) return false;

    if (this.state === "finished") {
      this.elapsedMs = 0;
    }

    this.state = "playing";
    this.applyPose();
    this.emitIfChanged();

    return true;
  }

  pause(): void {
    if (this.state !== "playing") return;

    this.state = "paused";
    this.emitIfChanged();
  }

  restart(): boolean {
    if (this.schedule.length === 0) return false;

    this.elapsedMs = 0;
    return this.play();
  }

  setSpeed(speed: number): void {
    if (
      !Number.isFinite(speed) ||
      speed < MIN_SPEED ||
      speed > MAX_SPEED
    ) return;

    this.speed = speed;
    this.emitIfChanged();
  }

  seekTo(ms: number): void {
    this.elapsedMs = Math.min(Math.max(ms, 0), this.totalMs);

    if (
      this.state === "finished" &&
      this.elapsedMs < this.totalMs
    ) {
      this.state = "paused";
    }

    this.applyPose();
    this.emitIfChanged();
  }

  update(deltaSeconds: number): void {
    if (this.state !== "playing") return;

    this.elapsedMs += deltaSeconds * 1000 * this.speed;

    if (this.elapsedMs >= this.totalMs) {
      this.elapsedMs = this.totalMs;
      this.state = "finished";
    }

    this.applyPose();
    this.emitIfChanged();
  }

  snapshot(): PlaybackSnapshot {
    return {
      state: this.state,
      currentPosition: this.currentPosition,
      elapsedMs: this.elapsedMs,
      totalMs: this.totalMs,
      speed: this.speed,
    };
  }

  subscribe(listener: (snapshot: PlaybackSnapshot) => void): () => void {
    this.listeners.add(listener);

    return () => {
      this.listeners.delete(listener);
    };
  }

  dispose(): void {
    this.clearActions();
    this.mixer.uncacheRoot(this.model);
    this.listeners.clear();
  }

  private applyPose(): void {
    const active = weightsAt(this.schedule, this.elapsedMs);
    const byIndex = new Map(active.map((a) => [a.index, a]));

    let strongest = -1;
    let strongestWeight = -1;

    this.actions.forEach((action, index) => {
      const entry = byIndex.get(index);

      if (!entry) {
        action.enabled = false;
        return;
      }

      action.enabled = true;
      action.time = entry.localMs / 1000;
      action.setEffectiveWeight(entry.weight);

      if (entry.weight >= strongestWeight) {
        strongest = index;
        strongestWeight = entry.weight;
      }
    });

    this.currentPosition =
      strongest >= 0 ? this.schedule[strongest].position : null;

    this.mixer.update(0);
  }

  private clearActions(): void {
    this.mixer.stopAllAction();

    this.actions.forEach((action) => {
      this.mixer.uncacheClip(action.getClip());
    });

    this.actions = [];
    this.schedule = [];
    this.totalMs = 0;
    this.currentPosition = null;
  }

  private emitIfChanged(): void {
    const key = `${this.state}|${this.currentPosition}|${this.speed}|${this.totalMs}`;

    if (key === this.lastEmitted) return;

    this.lastEmitted = key;

    const snapshot = this.snapshot();

    this.listeners.forEach((listener) => listener(snapshot));
  }
}