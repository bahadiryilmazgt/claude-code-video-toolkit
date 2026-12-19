/**
 * MeshGradient — slowly drifting blurred colour fields. Layer 1 of the
 * five-layer stack: never a flat solid background.
 *
 * Colours default to the theme (bgDark base, primary + accent/primaryLight blobs).
 * Drift periods are in seconds, so the motion speed is the same at any fps; the
 * drift is deterministic (pure function of time).
 *
 * Adapted from claude-remotion-skill (motion-patterns §4 "Background mesh") and
 * the drifting-blob backgrounds of claude-motion-design films.
 */
import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { useTheme } from '../theme';

export interface MeshBlob {
  color: string;
  /** Diameter as a fraction of the larger canvas side */
  size: number;
  /** Centre as fractions of width/height */
  x: number;
  y: number;
  /** Drift radius in px */
  drift?: number;
  /** Drift period in seconds */
  period?: number;
  /** 0..1 */
  opacity?: number;
}

export interface MeshGradientProps {
  /** Base colour. Default theme.colors.bgDark */
  base?: string;
  /** Custom blobs. Default: primary top-left, accent bottom-right, soft third */
  blobs?: MeshBlob[];
  /** Blur in px. Default 70 */
  blur?: number;
  /** Optional dotted grid overlay (spacing px, 0 = off). Default 0 */
  dotGrid?: number;
  style?: React.CSSProperties;
}

export const MeshGradient: React.FC<MeshGradientProps> = ({ base, blobs, blur = 70, dotGrid = 0, style }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const theme = useTheme();
  const t = frame / fps;
  const big = Math.max(width, height);
  const accent = theme.colors.accent ?? theme.colors.primaryLight;
  const list: MeshBlob[] = blobs ?? [
    { color: theme.colors.primary, size: 1.1, x: 0.15, y: 0.1, drift: 60, period: 11, opacity: 0.32 },
    { color: accent, size: 0.9, x: 0.9, y: 0.92, drift: 50, period: 14, opacity: 0.22 },
    { color: theme.colors.primaryLight, size: 0.6, x: 0.75, y: 0.35, drift: 40, period: 17, opacity: 0.12 },
  ];
  return (
    <AbsoluteFill style={{ background: base ?? theme.colors.bgDark, overflow: 'hidden', ...style }}>
      {list.map((b, i) => {
        const d = b.drift ?? 50;
        const p = b.period ?? 12;
        const dx = Math.sin((2 * Math.PI * t) / p + i * 1.7) * d;
        const dy = Math.cos((2 * Math.PI * t) / (p * 1.3) + i * 0.9) * d * 0.7;
        const s = b.size * big;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              width: s,
              height: s,
              left: b.x * width - s / 2 + dx,
              top: b.y * height - s / 2 + dy,
              borderRadius: '50%',
              opacity: b.opacity ?? 0.25,
              filter: `blur(${blur}px)`,
              background: `radial-gradient(circle, ${b.color} 0%, transparent 65%)`,
            }}
          />
        );
      })}
      {dotGrid > 0 && (
        <AbsoluteFill
          style={{
            backgroundImage: `radial-gradient(rgba(255,255,255,0.10) 1.4px, transparent 1.6px)`,
            backgroundSize: `${dotGrid}px ${dotGrid}px`,
            WebkitMaskImage: 'radial-gradient(ellipse 80% 70% at 50% 45%, #000 30%, transparent 80%)',
            maskImage: 'radial-gradient(ellipse 80% 70% at 50% 45%, #000 30%, transparent 80%)',
          }}
        />
      )}
    </AbsoluteFill>
  );
};
