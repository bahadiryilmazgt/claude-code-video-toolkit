/**
 * Typed access to tokens.json, plus brand overrides.
 *
 *   const m = createMotionTokens(brand.motion);   // deep-merged copy
 *   m.duration.entrance                            // seconds
 *   getFormat('reels').safe.bottom                 // px
 *
 * Brand profiles may carry an optional `motion` block in brands/<name>/brand.json
 * with the same shape as tokens.json (any subset). Nothing here hard-codes a brand.
 */
import raw from './tokens.json';

export type Bezier = [number, number, number, number];

export interface SafeArea {
  top: number;
  bottom: number;
  left: number;
  right: number;
}

export interface FormatPreset {
  width: number;
  height: number;
  fps: number;
  aspect: string;
  safe: SafeArea;
  maxSeconds: number | null;
  platforms: string[];
}

export interface MotionTokens {
  version: number;
  easing: Record<string, Bezier>;
  spring: Record<string, { damping: number; stiffness: number; mass: number; use?: string }>;
  duration: Record<string, number>;
  stagger: Record<string, number>;
  distance: Record<string, number>;
  idle: Record<string, number>;
  pacing: Record<string, number>;
  grade: Record<string, number>;
  formats: Record<string, FormatPreset>;
  render: Record<string, number | string>;
}

const strip = (o: unknown): unknown => {
  if (Array.isArray(o)) return o;
  if (o && typeof o === 'object') {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(o)) if (!k.startsWith('$')) out[k] = strip(v);
    return out;
  }
  return o;
};

export const MOTION_TOKENS = strip(raw) as MotionTokens;

type DeepPartial<T> = { [K in keyof T]?: T[K] extends object ? DeepPartial<T[K]> : T[K] };

const merge = <T>(base: T, over: DeepPartial<T> | undefined): T => {
  if (!over) return base;
  if (Array.isArray(base) || typeof base !== 'object' || base === null) return (over as T) ?? base;
  const out: Record<string, unknown> = { ...(base as Record<string, unknown>) };
  for (const [k, v] of Object.entries(over as Record<string, unknown>)) {
    if (k.startsWith('$') || v === undefined) continue;
    const b = (base as Record<string, unknown>)[k];
    out[k] = b && typeof b === 'object' && !Array.isArray(b) && v && typeof v === 'object' && !Array.isArray(v)
      ? merge(b, v as DeepPartial<typeof b>)
      : v;
  }
  return out as T;
};

/** Tokens with brand/project overrides applied (pure; returns a new object). */
export const createMotionTokens = (overrides?: DeepPartial<MotionTokens>): MotionTokens =>
  merge(MOTION_TOKENS, overrides);

export const FORMAT_NAMES = Object.keys(MOTION_TOKENS.formats);

export function getFormat(name: string, tokens: MotionTokens = MOTION_TOKENS): FormatPreset {
  const f = tokens.formats[name];
  if (!f) throw new Error(`Unknown format "${name}". Known: ${Object.keys(tokens.formats).join(', ')}`);
  return f;
}

/**
 * Safe area scaled to an arbitrary canvas of the same aspect (a 540x960 draft of a
 * 1080x1920 reel gets half the margins).
 */
export function safeAreaFor(width: number, height: number, tokens: MotionTokens = MOTION_TOKENS): SafeArea {
  const aspect = width / height;
  let best: FormatPreset | null = null;
  for (const f of Object.values(tokens.formats)) {
    if (f.platforms.includes('preview')) continue;
    if (!best || Math.abs(f.width / f.height - aspect) < Math.abs(best.width / best.height - aspect)) best = f;
  }
  const f = best as FormatPreset;
  const s = width / f.width;
  return {
    top: Math.round(f.safe.top * s),
    bottom: Math.round(f.safe.bottom * s),
    left: Math.round(f.safe.left * s),
    right: Math.round(f.safe.right * s),
  };
}
