/** Shapes returned by the backend POST /sequence endpoint. */

export type MissingReason = "no_sign" | "no_animation";

export interface PlanItem {
  position: number;
  gloss: string;
  status: "ok" | "missing";
  reason: MissingReason | null;
  sign_id: string | null;
  animation_clip: string | null;
  start_ms: number | null;
  duration_ms: number;
  validated: boolean;
}

export interface SequencePlan {
  items: PlanItem[];
  total_duration_ms: number;
  transition_ms: number;
  missing_count: number;
  all_validated: boolean;
}