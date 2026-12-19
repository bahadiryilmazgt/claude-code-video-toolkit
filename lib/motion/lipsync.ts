/**
 * Mouth shapes for 2D character lip sync.
 *
 * Input: the JSON written by `tools/lipsync.py` — per line, Rhubarb visemes
 * (A–H, X; Preston Blair mouth chart) and a per-frame loudness envelope. The
 * envelope alone is enough for a robot/screen mouth or when Rhubarb is unavailable.
 *
 * `mouthAt()` blends visemes over 50 ms and leads the picture by half a frame —
 * perceived sync is better when the mouth moves fractionally before the sound.
 *
 * Adapted from claude-remotion-skill (kids-animation-pilot
 * `animation/TalkingAnimation.ts`), generalised: no episode constants.
 */
import { clamp, lerp } from './easing';

export type MouthShape = { open: number; width: number; round: number; teeth: number; tongue: number; bite: number };

export const VISEMES: Record<string, MouthShape> = {
  X: { open: 0.0, width: 0.55, round: 0, teeth: 0, tongue: 0, bite: 0 }, // rest
  A: { open: 0.0, width: 0.5, round: 0, teeth: 0, tongue: 0, bite: 0 }, // M B P
  B: { open: 0.28, width: 0.78, round: 0, teeth: 1, tongue: 0, bite: 0 }, // K S T EE
  C: { open: 0.55, width: 0.72, round: 0, teeth: 0.6, tongue: 0, bite: 0 }, // EH AE
  D: { open: 0.95, width: 0.8, round: 0, teeth: 0.4, tongue: 1, bite: 0 }, // AA
  E: { open: 0.6, width: 0.48, round: 0.65, teeth: 0, tongue: 0, bite: 0 }, // AO ER
  F: { open: 0.32, width: 0.3, round: 1, teeth: 0, tongue: 0, bite: 0 }, // UW OW W
  G: { open: 0.16, width: 0.62, round: 0, teeth: 1, tongue: 0, bite: 1 }, // F V
  H: { open: 0.62, width: 0.62, round: 0, teeth: 0.5, tongue: 1, bite: 0 }, // L
};

export interface LipsyncLine {
  /** seconds */
  duration: number;
  /** [start s, end s, viseme] */
  cues: [number, number, string][];
  /** 0..1 loudness per frame at `fps` of the file */
  env: number[];
  fps?: number;
}

export type LipsyncData = Record<string, LipsyncLine>;

const mix = (a: MouthShape, b: MouthShape, t: number): MouthShape => ({
  open: lerp(a.open, b.open, t),
  width: lerp(a.width, b.width, t),
  round: lerp(a.round, b.round, t),
  teeth: lerp(a.teeth, b.teeth, t),
  tongue: lerp(a.tongue, b.tongue, t),
  bite: lerp(a.bite, b.bite, t),
});

export interface Speech {
  speaking: boolean;
  shape: MouthShape;
  env: number;
}

export const SILENT: Speech = { speaking: false, shape: VISEMES.X, env: 0 };

/**
 * Mouth state `t` seconds into a line. `lead` (seconds, default half a frame at
 * 24 fps) moves the picture slightly ahead of the sound.
 */
export function mouthAt(line: LipsyncLine | undefined, t: number, lead = 0.5 / 24): Speech {
  if (!line || t < 0 || t > line.duration + 0.1) return SILENT;
  const tt = t + lead;
  let shape = VISEMES.X;
  for (let i = 0; i < line.cues.length; i++) {
    const [s, e, v] = line.cues[i];
    if (tt >= s && tt < e) {
      const cur = VISEMES[v] ?? VISEMES.X;
      const prev = i > 0 ? VISEMES[line.cues[i - 1][2]] ?? VISEMES.X : VISEMES.X;
      shape = mix(prev, cur, clamp((tt - s) / 0.05));
      break;
    }
  }
  const efps = line.fps ?? 24;
  const fi = Math.floor(tt * efps);
  const env = line.env[Math.max(0, Math.min(line.env.length - 1, fi))] ?? 0;
  // No visemes (envelope-only data): open the mouth with loudness.
  if (line.cues.length === 0) shape = mix(VISEMES.X, VISEMES.D, clamp(env * 1.2));
  return { speaking: tt < line.duration, shape, env };
}

/** Deterministic natural blinks: every 2.4–4.6 s plus forced blinks (expression changes). */
export function makeBlinker(opts: { seed: number; totalFrames: number; fps: number; forced?: number[] }) {
  const profile = [0.45, 1, 1, 0.65, 0.25]; // fast close, slower open (frames at 24 fps)
  const scale = opts.fps / 24;
  const h = (n: number) => {
    const s = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
    return s - Math.floor(s);
  };
  const starts: number[] = [];
  let f = Math.round((10 + Math.floor(h(opts.seed) * 40)) * scale);
  while (f < opts.totalFrames) {
    starts.push(f);
    f += Math.round((58 + Math.floor(h(opts.seed * 7.13 + f) * 52)) * scale);
  }
  const all = [...starts, ...(opts.forced ?? [])].sort((a, b) => a - b);
  return (frame: number) => {
    let v = 0;
    for (const s of all) {
      const d = Math.floor((frame - s) / scale);
      if (d >= 0 && d < profile.length) v = Math.max(v, profile[d]);
    }
    return v;
  };
}
