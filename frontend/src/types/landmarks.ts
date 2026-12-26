export type Landmark = [number, number, number];

export interface SignLandmarks {
  sign: string;
  source: "mmpose";
  layout: string;
  frames: number;
  fps: number | null;
  clip: string;
  body: Landmark[][];
  left_hand: Landmark[][];
  right_hand: Landmark[][];
  notes: string[];
}