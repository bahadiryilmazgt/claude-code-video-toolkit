/**
 * Deterministic randomness. Never use Math.random in a composition or a seek(t)
 * film: rendering the same frame twice must give identical pixels.
 *
 * Adapted from claude-remotion-skill (kids-animation-pilot `animation/noise.ts`)
 * and claude-motion-design (mulberry32 rule, `rand(n, s)` in remake/core.js).
 */

/** Hash of a number into [0, 1). */
export function hash(n: number, seed = 0): number {
  const s = Math.sin(n * 127.1 + seed * 311.7 + 311.7) * 43758.5453123;
  return s - Math.floor(s);
}

/** Smooth 1D value noise in [-1, 1]. */
export function noise1(x: number, seed = 0): number {
  const i = Math.floor(x);
  const f = x - i;
  const u = f * f * (3 - 2 * f);
  const a = hash(i, seed);
  const b = hash(i + 1, seed);
  return (a + (b - a) * u) * 2 - 1;
}

/** Seeded PRNG (mulberry32). Create once per element, call in a fixed order. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
