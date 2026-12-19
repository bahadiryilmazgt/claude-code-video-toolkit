/**
 * Theme + motion bridge for the motion-graphics template.
 *
 * Colour, type and spacing come from brand.ts (lib/theme). Motion (easing, springs,
 * durations, stagger, safe areas) comes from lib/motion/tokens.json with this
 * project's brand-motion.json overrides on top. The scenes never hard-code either.
 */
import { createMotionTokens } from '../../../../lib/motion';
import type { Theme } from './types';
import { brandTheme } from './brand';
import motionOverrides from './brand-motion.json';

export const theme: Theme = brandTheme;
// JSON imports type arrays as number[], not the [x1, y1, x2, y2] tuples the tokens use:
// go through unknown (createMotionTokens validates nothing; tokens.json documents the shape).
export const motionTokens = createMotionTokens(motionOverrides as unknown as Parameters<typeof createMotionTokens>[0]);

const luminance = (hex: string) => {
  const m = hex.replace('#', '').match(/^([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i);
  if (!m) return 0.5;
  const ch = m.slice(1, 4).map((h) => {
    const c = parseInt(h, 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
};
const contrast = (a: string, b: string) => {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};

/**
 * Brands disagree on what textDark/textLight mean (light-page vs dark-page naming),
 * so pick the text colour by measured contrast against the background instead.
 */
export const palette = (t: Theme) => {
  const bg = t.colors.bgDark;
  const ink = contrast(t.colors.textLight, bg) >= contrast(t.colors.textDark, bg) ? t.colors.textLight : t.colors.textDark;
  return {
    bg,
    ink,
    muted: t.colors.textMedium,
    primary: t.colors.primary,
    accent: t.colors.accent ?? t.colors.primaryLight,
    hero: t.colors.primaryLight,
    line: t.colors.divider,
    font: t.fonts.primary,
    mono: t.fonts.mono,
  };
};
