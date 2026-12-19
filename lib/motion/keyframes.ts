/**
 * Keyframe tracks — the central timeline primitives for character animation,
 * camera moves and any per-frame property.
 *
 *   track(keys, f)      numeric track, eased per segment, holds before/after
 *   poseTrack(keys, f)  chained pose blending (each key blends from wherever the
 *                       previous blend had got to, so poses never snap)
 *   stepTrack(keys, f)  discrete values (expression names, scene states)
 *   cameraTrack(keys,f) camera with zoom interpolated in LOG space (constant
 *                       perceived zoom speed; linear zoom feels like it accelerates)
 *
 * Frames can be fractional, so the same tracks drive motion-blur subframes.
 *
 * Adapted from claude-remotion-skill (kids-animation-pilot `animation/keyframes.ts`)
 * and claude-motion-design (`kf()` in remake/core.js, log-space camera rule).
 */
import { clamp, ease, EaseFn, EaseName, lerp } from './easing';

/** [frame, value, easing of the segment that ENDS at this key] */
export type Key = [number, number, (EaseName | EaseFn)?];

const resolve = (e: EaseName | EaseFn | undefined): EaseFn =>
  typeof e === 'function' ? e : ease[e ?? 'inOut'];

export function track(keys: Key[], f: number): number {
  if (keys.length === 0) return 0;
  if (f <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [f1, v1, e] = keys[i];
    if (f < f1) {
      const [f0, v0] = keys[i - 1];
      return lerp(v0, v1, resolve(e)(clamp((f - f0) / (f1 - f0))));
    }
  }
  return keys[keys.length - 1][1];
}

/** Per-frame derivative of a track (footstep timing, motion-blur amount, QA). */
export const velocity = (keys: Key[], f: number) => track(keys, f + 0.5) - track(keys, f - 0.5);

export type NumRecord = Record<string, number>;
/** [frame, pose, blend length in frames (default 6), easing] */
export type PoseKey<T extends NumRecord> = [number, T, number?, (EaseName | EaseFn)?];

export function poseTrack<T extends NumRecord>(keys: PoseKey<T>[], f: number): T {
  if (keys.length === 0) throw new Error('poseTrack: empty track');
  let idx = -1;
  for (let i = 0; i < keys.length; i++) if (keys[i][0] <= f) idx = i;
  if (idx <= 0) return keys[Math.max(0, idx)][1];
  // The previous blend may not have finished when this key starts: chain from it.
  const prev = poseTrack(keys.slice(0, idx), keys[idx][0]);
  const [fk, target, blend = 6, e] = keys[idx];
  const t = blend <= 0 ? 1 : resolve(e)(clamp((f - fk) / blend));
  const out: NumRecord = {};
  for (const k of Object.keys(target)) out[k] = lerp(prev[k] ?? target[k], target[k], t);
  return out as T;
}

export function stepTrack<T>(keys: [number, T][], f: number): T {
  let v = keys[0][1];
  for (const [kf, kv] of keys) if (kf <= f) v = kv;
  return v;
}

/** Current discrete value, the previous one, and frames since it changed. */
export function stepAge<T>(keys: [number, T][], f: number): { value: T; prev: T; age: number } {
  let idx = 0;
  for (let i = 0; i < keys.length; i++) if (keys[i][0] <= f) idx = i;
  return { value: keys[idx][1], prev: keys[Math.max(0, idx - 1)][1], age: f - keys[idx][0] };
}

export interface CameraKey {
  /** frame */
  f: number;
  /** zoom, 1 = no zoom */
  zoom: number;
  x: number;
  y: number;
  /** easing of the segment ending here */
  ease?: EaseName | EaseFn;
}

/** Camera at a frame; zoom eased in log space. */
export function cameraTrack(keys: CameraKey[], f: number): { zoom: number; x: number; y: number } {
  if (f <= keys[0].f) return { zoom: keys[0].zoom, x: keys[0].x, y: keys[0].y };
  for (let i = 1; i < keys.length; i++) {
    const b = keys[i];
    if (f < b.f) {
      const a = keys[i - 1];
      const t = resolve(b.ease ?? 'move')(clamp((f - a.f) / (b.f - a.f)));
      return {
        zoom: Math.exp(lerp(Math.log(a.zoom), Math.log(b.zoom), t)),
        x: lerp(a.x, b.x, t),
        y: lerp(a.y, b.y, t),
      };
    }
  }
  const z = keys[keys.length - 1];
  return { zoom: z.zoom, x: z.x, y: z.y };
}

/**
 * Decaying punch on each hit frame (beat punches, impacts).
 * Returns the summed offset; `amount` per hit, `decay` frames to fall to ~37%.
 * `attack` frames (default 1.5) ramp each hit in on an ease-out: a zero-length attack
 * jumps the whole picture in one frame, which reads as a glitch rather than a hit.
 */
export function punch(f: number, hits: number[], amount: number, decay = 6, attack = 1.5): number {
  let v = 0;
  for (const h of hits) {
    const x = f - h;
    if (x < 0) continue;
    if (attack > 0 && x < attack) {
      const u = x / attack;
      v += amount * (1 - (1 - u) * (1 - u));
    } else v += amount * Math.exp(-(x - attack) / decay);
  }
  return v;
}
