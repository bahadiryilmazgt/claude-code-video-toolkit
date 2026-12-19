/**
 * Easing curves and small math helpers — pure functions, no React, no Remotion.
 *
 * Shared by Remotion compositions, the character-animation helpers and anything
 * that runs under `tsx` (audio cue export scripts). Every curve returns EXACTLY 0
 * at t=0 and 1 at t=1: a bisection-solved bezier that returns 1e-9 at the start
 * makes `if (e > 0)` guards fire early (a hard-won motion-design gotcha).
 *
 * Adapted from claude-remotion-skill (kids-animation-pilot `animation/easing.ts`,
 * remotion-motion-graphics `assets/theme.ts`) and claude-motion-design
 * (`remake/core.js` easing set). See docs/unified/SOURCE_ATTRIBUTION.md.
 */
import tokens from './tokens.json';

export type EaseFn = (t: number) => number;

export const clamp = (v: number, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
/** 0..1 position of v between a and b, clamped */
export const invLerp = (a: number, b: number, v: number) => (b === a ? (v >= b ? 1 : 0) : clamp((v - a) / (b - a)));

/**
 * CSS-style cubic-bezier, solved with Newton iterations + bisection fallback.
 * Endpoints are exact.
 */
export function cubicBezier(x1: number, y1: number, x2: number, y2: number): EaseFn {
  const cx = 3 * x1;
  const bx = 3 * (x2 - x1) - cx;
  const ax = 1 - cx - bx;
  const cy = 3 * y1;
  const by = 3 * (y2 - y1) - cy;
  const ay = 1 - cy - by;
  const sx = (t: number) => ((ax * t + bx) * t + cx) * t;
  const sy = (t: number) => ((ay * t + by) * t + cy) * t;
  const dx = (t: number) => (3 * ax * t + 2 * bx) * t + cx;
  const solve = (x: number) => {
    let t = x;
    for (let i = 0; i < 8; i++) {
      const err = sx(t) - x;
      if (Math.abs(err) < 1e-7) return t;
      const d = dx(t);
      if (Math.abs(d) < 1e-6) break;
      t -= err / d;
    }
    let lo = 0;
    let hi = 1;
    t = x;
    for (let i = 0; i < 40; i++) {
      const v = sx(t);
      if (Math.abs(v - x) < 1e-7) return t;
      if (v < x) lo = t;
      else hi = t;
      t = (lo + hi) / 2;
    }
    return t;
  };
  return (t: number) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    return sy(solve(t));
  };
}

type BezierTuple = [number, number, number, number];
const fromToken = (name: keyof typeof tokens.easing): EaseFn => {
  const v = tokens.easing[name] as unknown as BezierTuple;
  return cubicBezier(v[0], v[1], v[2], v[3]);
};

/** Named token curves (see tokens.json `easingUse`). */
export const EASE = {
  out: fromToken('out'),
  inOut: fromToken('inOut'),
  in: fromToken('in'),
  soft: fromToken('soft'),
  standard: fromToken('standard'),
  loopIn: fromToken('loopIn'),
  loopOut: fromToken('loopOut'),
};

const c1 = 1.70158;
const c3 = c1 + 1;

/** Classic curve library (character animation, keyframe tracks). */
export const ease = {
  /** Only for constant-velocity motion: marquees, gears, timers. */
  linear: (t: number) => t,
  inOut: (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  in: (t: number) => t * t * t,
  out: (t: number) => 1 - Math.pow(1 - t, 3),
  outQuint: (t: number) => 1 - Math.pow(1 - t, 5),
  outExpo: (t: number) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  inOutSine: (t: number) => -(Math.cos(Math.PI * t) - 1) / 2,
  /** Slight overshoot (follow-through) */
  outBack: (t: number) => 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2),
  outBackBig: (t: number) => {
    const k = 2.6;
    return 1 + (k + 1) * Math.pow(t - 1, 3) + k * Math.pow(t - 1, 2);
  },
  /** Anticipation: pull back first */
  inBack: (t: number) => c3 * t * t * t - c1 * t * t,
  outElastic: (t: number) =>
    t === 0 || t === 1 ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * ((2 * Math.PI) / 3)) + 1,
  outBounce: (t: number) => {
    const n1 = 7.5625;
    const d1 = 2.75;
    if (t < 1 / d1) return n1 * t * t;
    if (t < 2 / d1) return n1 * (t -= 1.5 / d1) * t + 0.75;
    if (t < 2.5 / d1) return n1 * (t -= 2.25 / d1) * t + 0.9375;
    return n1 * (t -= 2.625 / d1) * t + 0.984375;
  },
  /** Jump at the end of the segment (pose changes, hard cuts) */
  hold: (t: number) => (t >= 1 ? 1 : 0),
  /** Quintic smootherstep */
  smooth: (t: number) => t * t * t * (t * (t * 6 - 15) + 10),
  // Token curves under their own names (EASE.out etc.), so `inOut` above stays cubic.
  entrance: EASE.out,
  move: EASE.inOut,
  exit: EASE.in,
  soft: EASE.soft,
  standard: EASE.standard,
} satisfies Record<string, EaseFn>;

export type EaseName = keyof typeof ease;

/** Eased 0→1 progress of `f` across [a, b]. */
export const progress = (f: number, a: number, b: number, e: EaseName | EaseFn = 'inOut') =>
  (typeof e === 'function' ? e : ease[e])(invLerp(a, b, f));

/** 0→1→0 sine bump across [a, b]. */
export const pulse = (f: number, a: number, b: number) => Math.sin(Math.PI * invLerp(a, b, f));

/** Seconds → frames at a given fps (rounded), so timing never hard-codes 30 fps. */
export const sec = (seconds: number, fps: number) => Math.round(seconds * fps);
