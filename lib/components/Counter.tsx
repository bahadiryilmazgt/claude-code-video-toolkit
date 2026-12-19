/**
 * Counter — animated number with tabular figures (no layout jitter as digits change).
 *
 * Counts on a heavily damped spring by default (fast start, soft landing); pass
 * `easing` to use a token curve over `durationSec` instead.
 *
 * Adapted from claude-remotion-skill (motion-patterns §9 "Animated counter").
 */
import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { useMotion } from '../motion/MotionProvider';

export interface CounterProps {
  /** Final value */
  to: number;
  /** Start value. Default 0 */
  from?: number;
  /** Start time in seconds. Default 0 */
  startSec?: number;
  /** With `easing`: count length in seconds. Default 1.2 */
  durationSec?: number;
  /** Token easing name ('out', 'inOut', ...). When omitted a damped spring is used */
  easing?: string;
  /** Decimal places. Default 0 */
  decimals?: number;
  prefix?: string;
  suffix?: string;
  /** Thousands separator. Default ',' ('' for none, '.' for tr/de style) */
  separator?: string;
  /** Decimal mark. Default '.' */
  decimalMark?: string;
  style?: React.CSSProperties;
}

export const formatNumber = (v: number, decimals: number, separator: string, decimalMark: string) => {
  const fixed = Math.abs(v).toFixed(decimals);
  const [int, frac] = fixed.split('.');
  const grouped = separator ? int.replace(/\B(?=(\d{3})+(?!\d))/g, separator) : int;
  return (v < 0 ? '-' : '') + grouped + (frac ? decimalMark + frac : '');
};

export const Counter: React.FC<CounterProps> = ({
  to,
  from = 0,
  startSec = 0,
  durationSec = 1.2,
  easing,
  decimals = 0,
  prefix = '',
  suffix = '',
  separator = ',',
  decimalMark = '.',
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const start = startSec * fps;
  const p = easing
    ? interpolate(frame, [start, start + durationSec * fps], [0, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
        easing: m.easing(easing),
      })
    : spring({ frame: frame - start, fps, config: { damping: 30, stiffness: 60, mass: 1, overshootClamping: true } });
  const value = from + (to - from) * p;
  return (
    <span style={{ fontVariantNumeric: 'tabular-nums', ...style }}>
      {prefix}
      {formatNumber(value, decimals, separator, decimalMark)}
      {suffix}
    </span>
  );
};
