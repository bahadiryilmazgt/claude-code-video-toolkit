/**
 * Entrance / Exit / Stagger / Breathe — the motion workhorses.
 *
 * Rules these encode (see .claude/skills/motion-design/):
 *  - an entrance animates 2–3 properties together (opacity + rise + scale), never a lone fade
 *  - children enter staggered (words 0.1 s, items 0.14 s, blocks 0.2 s)
 *  - exits exist and are faster than entrances (~0.35 s vs ~0.65 s) on the `in` curve
 *  - anything on screen longer than ~2 s keeps breathing (sine micro-motion)
 *  - all timing is in seconds or derived from fps, never magic frame numbers
 *
 * Springs and curves come from lib/motion tokens (MotionProvider overrides them).
 *
 * Adapted from claude-remotion-skill (`Entrance`, `SceneExit`, idle breathing in
 * references/motion-patterns.md). See docs/unified/SOURCE_ATTRIBUTION.md.
 */
import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { useMotion } from '../motion/MotionProvider';

const clampOpts = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

export interface EntranceProps {
  /** Delay in frames (use `delaySec` for fps-independent timing). Default 0 */
  delay?: number;
  /** Delay in seconds; wins over `delay` when set */
  delaySec?: number;
  /** Spring token name. Default 'smooth' */
  spring?: string;
  /** Rise distance in px (negative = from above). Default tokens.distance.rise */
  rise?: number;
  /** Horizontal travel in px. Default 0 */
  slide?: number;
  /** Start scale. Default tokens.distance.entranceScale */
  fromScale?: number;
  /** Start blur in px (0 = none). Default 0 */
  blur?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}

/** Fade + rise + scale on a spring. */
export const Entrance: React.FC<EntranceProps> = ({
  delay = 0,
  delaySec,
  spring: springName = 'smooth',
  rise,
  slide = 0,
  fromScale,
  blur = 0,
  style,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const d = delaySec !== undefined ? delaySec * fps : delay;
  const p = spring({ frame: frame - d, fps, config: m.spring(springName) });
  const r = rise ?? m.tokens.distance.rise;
  const s0 = fromScale ?? m.tokens.distance.entranceScale;
  return (
    <div
      style={{
        opacity: Math.min(1, p),
        transform: `translate(${(1 - p) * slide}px, ${(1 - p) * r}px) scale(${interpolate(p, [0, 1], [s0, 1])})`,
        filter: blur > 0 && p < 0.999 ? `blur(${(1 - Math.min(1, p)) * blur}px)` : undefined,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export interface ExitProps {
  /** Frame (local) at which the exit finishes. Usually the scene's durationInFrames */
  at: number;
  /** Exit length in seconds. Default tokens.duration.exit */
  durationSec?: number;
  /** Upward travel in px. Default tokens.distance.exitRise */
  rise?: number;
  /** End scale. Default 1 */
  toScale?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}

/** Faster-than-entrance exit on the `in` curve. Wrap a whole scene or one element. */
export const Exit: React.FC<ExitProps> = ({ at, durationSec, rise, toScale = 1, style, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const len = Math.max(1, Math.round((durationSec ?? m.tokens.duration.exit) * fps));
  const start = at - len;
  const t = interpolate(frame, [start, at - 1], [0, 1], { ...clampOpts, easing: m.easing('in') });
  const o = interpolate(frame, [start, at - 1], [1, 0], clampOpts);
  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        opacity: o,
        transform: `translateY(${-t * (rise ?? m.tokens.distance.exitRise)}px) scale(${1 + (toScale - 1) * t})`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export interface StaggerProps {
  /** First child delay in seconds. Default 0 */
  startSec?: number;
  /** Seconds between children. Default tokens.stagger.item */
  stepSec?: number;
  /** Entrance props applied to every child */
  entrance?: Omit<EntranceProps, 'children' | 'delay' | 'delaySec'>;
  /** Wrapper style (e.g. flex column with a px gap) */
  style?: React.CSSProperties;
  children: React.ReactNode;
}

/** Enters children one after another. Use px gaps, not em, around big type. */
export const Stagger: React.FC<StaggerProps> = ({ startSec = 0, stepSec, entrance, style, children }) => {
  const m = useMotion();
  const step = stepSec ?? m.tokens.stagger.item;
  return (
    <div style={style}>
      {React.Children.toArray(children).map((child, i) => (
        <Entrance key={i} {...entrance} delaySec={startSec + i * step}>
          {child}
        </Entrance>
      ))}
    </div>
  );
};

export interface BreatheProps {
  /** Scale amplitude. Default tokens.idle.breatheAmplitude */
  amplitude?: number;
  /** Float in px. Default tokens.idle.floatAmplitude */
  float?: number;
  /** Phase offset in seconds, so neighbours don't breathe in unison */
  phaseSec?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}

/** Idle micro-motion for anything held on screen: nothing is ever fully frozen. */
export const Breathe: React.FC<BreatheProps> = ({ amplitude, float, phaseSec = 0, style, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const t = frame / fps + phaseSec;
  const s = 1 + Math.sin((2 * Math.PI * t) / m.tokens.idle.breathePeriod) * (amplitude ?? m.tokens.idle.breatheAmplitude);
  const y = Math.sin((2 * Math.PI * t) / m.tokens.idle.floatPeriod) * (float ?? m.tokens.idle.floatAmplitude);
  return <div style={{ transform: `translateY(${y}px) scale(${s})`, ...style }}>{children}</div>;
};
