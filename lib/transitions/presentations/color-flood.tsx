/**
 * Color Flood Transition
 *
 * A circle of brand colour grows from a source point until it clears the FARTHEST
 * corner (hypot to the four corners x 1.05), then contracts into a target point,
 * revealing the next scene. The shared colour carries the eye across the cut —
 * the motion-design "flood" handoff.
 *
 * Best for: big reveals on the music drop, logo hand-offs, CTA entrances.
 * Timing: ~0.6–0.8 s total (the flood should cover the frame in ~0.3–0.35 s).
 *
 * Adapted from claude-motion-design (flood rule in SKILL.md §2).
 */
import type { TransitionPresentation, TransitionPresentationComponentProps } from '@remotion/transitions';
import React from 'react';
import { AbsoluteFill, useVideoConfig } from 'remotion';
import { EASE } from '../../motion/easing';

export type ColorFloodProps = {
  /** Flood colour. Default '#7C3AED' — pass your theme primary */
  color?: string;
  /** Source point as fractions of width/height. Default centre */
  from?: { x: number; y: number };
  /** Point the flood contracts into. Default = from */
  to?: { x: number; y: number };
  /** Fraction of the progress spent growing. Default 0.5 */
  split?: number;
};

const farthest = (x: number, y: number, w: number, h: number) =>
  Math.max(Math.hypot(x, y), Math.hypot(w - x, y), Math.hypot(x, h - y), Math.hypot(w - x, h - y)) * 1.05;

const ColorFloodPresentation: React.FC<TransitionPresentationComponentProps<ColorFloodProps>> = ({
  children,
  presentationDirection,
  presentationProgress,
  passedProps,
}) => {
  const { width, height } = useVideoConfig();
  const { color = '#7C3AED', from = { x: 0.5, y: 0.5 }, split = 0.5 } = passedProps;
  const to = passedProps.to ?? from;
  const p = presentationProgress;

  if (presentationDirection === 'exiting') {
    // Once the flood covers the frame the entering scene owns the picture. Hide the
    // exiting one (kept mounted): with transparent scenes over a shared background its
    // full-frame flood would otherwise show through and vanish in one frame at the end.
    if (p >= split) return <AbsoluteFill style={{ opacity: 0 }}>{children}</AbsoluteFill>;
    const fx = from.x * width;
    const fy = from.y * height;
    // grow on inOut: the flood decelerates into the full cover and rests there for a few
    // frames (the beat lands on a solid colour), instead of strobing through one frame
    const r = farthest(fx, fy, width, height) * EASE.inOut(Math.min(1, p / split));
    return (
      <AbsoluteFill>
        {children}
        <AbsoluteFill style={{ background: color, clipPath: `circle(${r}px at ${fx}px ${fy}px)` }} />
      </AbsoluteFill>
    );
  }

  // entering: invisible until the flood has covered the frame
  if (p < split) return <AbsoluteFill style={{ opacity: 0 }}>{children}</AbsoluteFill>;
  const tx = to.x * width;
  const ty = to.y * height;
  const q = (p - split) / (1 - split);
  // Contract from exactly the farthest corner (no margin) on inOut: the last steps are
  // small, because a transition's final frame has progress (n-1)/n, not 1, and an
  // accelerating curve would leave a big disc to vanish in a single frame.
  const r = (farthest(tx, ty, width, height) / 1.05) * (1 - EASE.inOut(q));
  return (
    <AbsoluteFill>
      {children}
      {r > 0.5 && <AbsoluteFill style={{ background: color, clipPath: `circle(${r}px at ${tx}px ${ty}px)` }} />}
    </AbsoluteFill>
  );
};

export const colorFlood = (props: ColorFloodProps = {}): TransitionPresentation<ColorFloodProps> => ({
  component: ColorFloodPresentation,
  props,
});
