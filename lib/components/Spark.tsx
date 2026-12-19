/**
 * Spark — radial logo mark / burst with staggered rays: bouncy container scale,
 * smooth rotation from -120°, glow on the hero colour only.
 *
 * Adapted from claude-remotion-skill (motion-patterns §10, examples `Spark`).
 */
import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { useMotion } from '../motion/MotionProvider';
import { useTheme } from '../theme';

export interface SparkProps {
  /** px. Default 220 */
  size?: number;
  /** Seconds. Default 0 */
  delaySec?: number;
  rays?: number;
  color?: string;
  glow?: boolean;
}

export const Spark: React.FC<SparkProps> = ({ size = 220, delaySec = 0, rays = 12, color, glow = true }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const theme = useTheme();
  const c = color ?? theme.colors.primary;
  const d = delaySec * fps;
  const container = spring({ frame: frame - d, fps, config: m.spring('playful') });
  const rot = spring({ frame: frame - d, fps, config: m.spring('smooth') });
  return (
    <div
      style={{
        position: 'relative',
        width: size,
        height: size,
        transform: `scale(${container}) rotate(${interpolate(rot, [0, 1], [-120, 0])}deg)`,
        filter: glow ? `drop-shadow(0 0 ${size * 0.25}px ${c}66)` : undefined,
      }}
    >
      {Array.from({ length: rays }).map((_, i) => {
        const p = spring({ frame: frame - d - i * 0.04 * fps, fps, config: m.spring('snappy') });
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: '50%',
              top: '50%',
              width: size * 0.085,
              height: size * 0.46 * p,
              background: c,
              borderRadius: size,
              transformOrigin: '50% 0%',
              transform: `translateX(-50%) rotate(${(360 / rays) * i}deg) translateY(${size * 0.07}px)`,
            }}
          />
        );
      })}
    </div>
  );
};
