/**
 * Small decorative pieces shared by the scenes: a drawn accent rule, a kicker label
 * and a beat-pulsed wrapper.
 */
import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { useMotion } from '../../../../lib/motion';
import { useBeatPulse } from './film-context';

/** Rule that draws from the left on the entrance curve. */
export const AccentRule: React.FC<{ startSec: number; width: number; color: string; thickness?: number }> = ({
  startSec,
  width,
  color,
  thickness = 6,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const p = interpolate(frame, [startSec * fps, (startSec + m.tokens.duration.slow) * fps], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: m.easing('out'),
  });
  return (
    <div
      style={{
        width,
        height: thickness,
        borderRadius: thickness,
        background: color,
        transform: `scaleX(${p})`,
        transformOrigin: '0% 50%',
      }}
    />
  );
};

/** Kicker / eyebrow label in the brand label style. */
export const Kicker: React.FC<{ text: string; color: string; size: number; spacing: number; font: string }> = ({
  text,
  color,
  size,
  spacing,
  font,
}) => (
  <div style={{ fontFamily: font, fontSize: size, fontWeight: 700, letterSpacing: spacing, color, textTransform: 'uppercase' }}>
    {text}
  </div>
);

/** Scales its children by a beat pulse (amount = peak extra scale). */
export const BeatPunch: React.FC<{ amount?: number; decay?: number; style?: React.CSSProperties; children: React.ReactNode }> = ({
  amount = 0.035,
  decay = 0.14,
  style,
  children,
}) => {
  const pulse = useBeatPulse(decay);
  return <div style={{ transform: `scale(${1 + amount * pulse})`, ...style }}>{children}</div>;
};
