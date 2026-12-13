import type { PlanItem } from "../types/sequence";

export interface ScheduleItem {
  position: number;
  clipName: string;
  startMs: number;
  durationMs: number;
  overlapInMs: number;
  overlapOutMs: number;
}

export interface ActiveClip {
  index: number;
  localMs: number;
  weight: number;
}

export function buildSchedule(
  items: PlanItem[],
  canPlay: (clipName: string) => boolean = () => true,
): ScheduleItem[] {
  const schedule: ScheduleItem[] = [];

  for (const item of items) {
    if (
      item.status !== "ok" ||
      item.animation_clip === null ||
      item.start_ms === null ||
      item.duration_ms <= 0
    ) continue;

    if (!canPlay(item.animation_clip)) continue;

    schedule.push({
      position: item.position,
      clipName: item.animation_clip,
      startMs: item.start_ms,
      durationMs: item.duration_ms,
      overlapInMs: 0,
      overlapOutMs: 0,
    });
  }

  for (let i = 1; i < schedule.length; i++) {
    const previous = schedule[i - 1];
    const current = schedule[i];

    const overlap = Math.max(
      0,
      previous.startMs + previous.durationMs - current.startMs,
    );

    previous.overlapOutMs = overlap;
    current.overlapInMs = overlap;
  }

  return schedule;
}

export function scheduleEndMs(schedule: ScheduleItem[]): number {
  return schedule.reduce(
    (end, item) => Math.max(end, item.startMs + item.durationMs),
    0,
  );
}

export function weightsAt(
  schedule: ScheduleItem[],
  tMs: number,
): ActiveClip[] {
  const active: ActiveClip[] = [];

  schedule.forEach((item, index) => {
    const local = tMs - item.startMs;
    if (local < 0 || local > item.durationMs) return;

    let weight = 1;

    if (item.overlapInMs > 0 && local < item.overlapInMs) {
      weight = Math.min(weight, local / item.overlapInMs);
    }

    if (
      item.overlapOutMs > 0 &&
      local > item.durationMs - item.overlapOutMs
    ) {
      weight = Math.min(
        weight,
        (item.durationMs - local) / item.overlapOutMs,
      );
    }

    if (weight > 0) {
      active.push({ index, localMs: local, weight });
    }
  });

  if (active.length === 0 && schedule.length > 0) {
    let held = -1;

    schedule.forEach((item, index) => {
      if (item.startMs + item.durationMs <= tMs) held = index;
    });

    if (held >= 0) {
      active.push({
        index: held,
        localMs: schedule[held].durationMs,
        weight: 1,
      });
    } else {
      active.push({ index: 0, localMs: 0, weight: 1 });
    }
  }

  return active;
}