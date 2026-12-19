/**
 * KenBurns — slow zoom + pan for every still image (no static pasted images).
 *
 * Alternate `direction` between consecutive shots (in, out, in…). The move runs
 * over the parent Sequence's duration on the `inOut` token curve; the pan is
 * linear on purpose (a constant-velocity camera drift reads as natural).
 *
 * Adapted from claude-remotion-skill (motion-patterns §8 "Ken Burns").
 */
import React from 'react';
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { useMotion } from '../motion/MotionProvider';

export interface KenBurnsProps {
  /** Image path under public/ (staticFile) or an absolute/remote URL */
  src: string;
  /** 'in' zooms 1 -> zoom, 'out' zooms zoom -> 1. Default 'in' */
  direction?: 'in' | 'out';
  /** Peak scale. Default 1.1 */
  zoom?: number;
  /** Horizontal drift in px over the shot. Default -25 */
  panX?: number;
  /** Vertical drift in px over the shot. Default 0 */
  panY?: number;
  /** Override the move length in frames (default: the Sequence duration) */
  durationInFrames?: number;
  /** CSS filter for per-asset correction, e.g. 'saturate(1.1) contrast(1.08)' */
  filter?: string;
  objectPosition?: string;
  style?: React.CSSProperties;
}

const isUrl = (s: string) => /^(https?:|data:|blob:|\/)/.test(s);

export const KenBurns: React.FC<KenBurnsProps> = ({
  src,
  direction = 'in',
  zoom = 1.1,
  panX = -25,
  panY = 0,
  durationInFrames,
  filter,
  objectPosition = 'center',
  style,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames: seqLen } = useVideoConfig();
  const m = useMotion();
  const len = Math.max(1, durationInFrames ?? seqLen);
  const opts = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
  const [a, b] = direction === 'in' ? [1, zoom] : [zoom, 1];
  const scale = interpolate(frame, [0, len], [a, b], { ...opts, easing: m.easing('inOut') });
  const x = interpolate(frame, [0, len], [0, panX], opts);
  const y = interpolate(frame, [0, len], [0, panY], opts);
  return (
    <AbsoluteFill style={{ overflow: 'hidden', ...style }}>
      <Img
        src={isUrl(src) ? src : staticFile(src)}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          objectPosition,
          transform: `scale(${scale}) translate(${x}px, ${y}px)`,
          filter,
        }}
      />
    </AbsoluteFill>
  );
};
