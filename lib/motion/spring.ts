/**
 * Closed-form damped springs — deterministic, frame-rate independent.
 *
 * `springStep(t, p)` is the exact step response (0 → 1) of a damped harmonic
 * oscillator after `t` SECONDS, so the same motion renders at 24, 30 or 60 fps and
 * any subframe in between (needed for motion-blur subframes and seek(t) engines).
 * Remotion's `spring()` takes frames; use these when you need seconds, sums of
 * springs (one value with many targets), or the same curve in non-React code.
 *
 * Presets come from tokens.json (Remotion configs). `fromConfig` converts a
 * Remotion config {stiffness, damping, mass} into {freq (Hz), zeta}.
 *
 * Adapted from claude-motion-design (`step(tau, f, z)` in the film engines) and
 * claude-remotion-skill (spring presets). See docs/unified/SOURCE_ATTRIBUTION.md.
 */
import tokens from './tokens.json';

export interface SpringParams {
  /** Natural frequency in Hz */
  freq: number;
  /** Damping ratio: < 1 overshoots, 1 critical, > 1 sluggish. Premium motion: >= 0.72 */
  zeta: number;
}

export interface RemotionSpringConfig {
  damping: number;
  stiffness: number;
  mass: number;
}

export type SpringPresetName = 'snappy' | 'ui' | 'smooth' | 'container' | 'heavy' | 'settle' | 'playful';

/** Remotion `spring({ config })` value for a token preset. */
export const springConfig = (name: SpringPresetName): RemotionSpringConfig => {
  const s = (tokens.spring as unknown as Record<string, RemotionSpringConfig & { use?: string }>)[name];
  if (!s) throw new Error(`Unknown spring preset "${name}"`);
  return { damping: s.damping, stiffness: s.stiffness, mass: s.mass };
};

/** Remotion config → natural frequency (Hz) + damping ratio. */
export const fromConfig = (c: RemotionSpringConfig): SpringParams => {
  const w0 = Math.sqrt(c.stiffness / c.mass);
  return { freq: w0 / (2 * Math.PI), zeta: c.damping / (2 * Math.sqrt(c.stiffness * c.mass)) };
};

/** Damping ratio of a Remotion config (lint: premium motion keeps this >= 0.72). */
export const dampingRatio = (c: RemotionSpringConfig) => fromConfig(c).zeta;

export const SPRING: Record<SpringPresetName, SpringParams> = {
  snappy: fromConfig(springConfig('snappy')),
  ui: fromConfig(springConfig('ui')),
  smooth: fromConfig(springConfig('smooth')),
  container: fromConfig(springConfig('container')),
  heavy: fromConfig(springConfig('heavy')),
  settle: fromConfig(springConfig('settle')),
  playful: fromConfig(springConfig('playful')),
};

/** Exact step response, 0 at t<=0, settling to 1. `t` in seconds. */
export function springStep(t: number, p: SpringParams | SpringPresetName = 'smooth'): number {
  if (t <= 0) return 0;
  const { freq, zeta } = typeof p === 'string' ? SPRING[p] : p;
  const w0 = 2 * Math.PI * freq;
  if (zeta < 1 - 1e-6) {
    const wd = w0 * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + ((zeta * w0) / wd) * Math.sin(wd * t));
  }
  if (zeta <= 1 + 1e-6) {
    return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
  }
  const s = Math.sqrt(zeta * zeta - 1);
  const r1 = -w0 * (zeta - s);
  const r2 = -w0 * (zeta + s);
  return 1 + (r2 * Math.exp(r1 * t) - r1 * Math.exp(r2 * t)) / (r1 - r2);
}

/** Spring progress at a frame (fractional frames allowed), delayed by `delayFrames`. */
export const springAt = (
  frame: number,
  fps: number,
  p: SpringParams | SpringPresetName = 'smooth',
  delayFrames = 0,
) => springStep((frame - delayFrames) / fps, p);

/**
 * One value with many targets: sum of one spring per change, so a value that is
 * redirected mid-flight stays continuous in position AND velocity.
 * changes: [timeSeconds, newTarget][] sorted by time; `initial` is the value before.
 */
export function springTrack(
  t: number,
  initial: number,
  changes: [number, number][],
  p: SpringParams | SpringPresetName = 'container',
): number {
  let v = initial;
  let prev = initial;
  for (const [t0, target] of changes) {
    v += (target - prev) * springStep(t - t0, p);
    prev = target;
  }
  return v;
}

/** Seconds until the response stays within `tolerance` of 1 (for scheduling holds). */
export function settleTime(p: SpringParams | SpringPresetName, tolerance = 0.005, maxSeconds = 10): number {
  const dt = 1 / 240;
  let lastOutside = 0;
  for (let t = 0; t <= maxSeconds; t += dt) {
    if (Math.abs(1 - springStep(t, p)) > tolerance) lastOutside = t;
  }
  return Math.round((lastOutside + dt) * 1000) / 1000;
}
