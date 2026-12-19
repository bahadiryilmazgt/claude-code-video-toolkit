/**
 * ColorGrade — unifies mismatched assets (AI stills, B-roll, screenshots, type)
 * into one look. Layer 4 of the five-layer stack: ABOVE all content, BELOW grain
 * and vignette.
 *
 * A soft-light tint in the brand colour + a top/bottom density gradient. Opacity
 * 0.10–0.15 for light themes, 0.18–0.25 for dark (tokens.grade).
 *
 * Adapted from claude-remotion-skill (motion-patterns §5 "Color grade overlay").
 */
import React from 'react';
import { AbsoluteFill } from 'remotion';
import { useMotion } from '../motion/MotionProvider';
import { useTheme } from '../theme';

export interface ColorGradeProps {
  /** Tint colour. Default theme primary */
  tint?: string;
  /** Tint opacity. Default tokens.grade.darkOpacity (or lightOpacity with `light`) */
  opacity?: number;
  /** Light theme: weaker tint, lighter gradient */
  light?: boolean;
  /** Blend mode of the tint. Default 'soft-light' */
  blendMode?: React.CSSProperties['mixBlendMode'];
  /** Top/bottom density gradient. Default true */
  density?: boolean;
  /** Extra CSS filter applied as a backdrop is not possible in Remotion; use per-asset filters instead */
}

export const ColorGrade: React.FC<ColorGradeProps> = ({ tint, opacity, light = false, blendMode = 'soft-light', density = true }) => {
  const m = useMotion();
  const theme = useTheme();
  const o = opacity ?? (light ? m.tokens.grade.lightOpacity : m.tokens.grade.darkOpacity);
  const a = light ? 0.06 : 0.1;
  const b = light ? 0.1 : 0.2;
  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <AbsoluteFill style={{ backgroundColor: tint ?? theme.colors.primary, mixBlendMode: blendMode, opacity: o }} />
      {density && (
        <AbsoluteFill
          style={{
            background: `linear-gradient(180deg, rgba(0,0,0,${a}), transparent 28%, transparent 72%, rgba(0,0,0,${b}))`,
          }}
        />
      )}
    </AbsoluteFill>
  );
};
