/**
 * Safe-area container. Margins come from the motion tokens' format presets
 * (Reels/Shorts/TikTok UI chrome), scaled to the composition size, so text never
 * hides under the platform's buttons and captions.
 */
import React from 'react';
import { AbsoluteFill, useVideoConfig } from 'remotion';
import { safeAreaFor, useMotion } from '../../../../lib/motion';

export const Safe: React.FC<{
  justify?: React.CSSProperties['justifyContent'];
  align?: React.CSSProperties['alignItems'];
  gap?: number;
  children: React.ReactNode;
}> = ({ justify = 'center', align = 'flex-start', gap = 0, children }) => {
  const { width, height } = useVideoConfig();
  const m = useMotion();
  const s = safeAreaFor(width, height, m.tokens);
  return (
    <AbsoluteFill
      style={{
        paddingTop: s.top,
        paddingBottom: s.bottom,
        paddingLeft: s.left,
        paddingRight: s.right,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: justify,
        alignItems: align,
        gap,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

/** Type scale relative to a 1080 px short side, so 16:9 and 9:16 share sizes. */
export const useUnit = () => {
  const { width, height } = useVideoConfig();
  return Math.min(width, height) / 1080;
};
