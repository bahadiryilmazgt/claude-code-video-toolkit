/**
 * Brand Configuration
 *
 * `tools/project.py new --brand <name>` regenerates this file (and brand-motion.json)
 * from brands/<name>/brand.json. The defaults below are the neutral dark
 * motion-graphics palette; override per project.
 */

import type { Theme } from './types';

// Project brand name (for reference)
export const brandName = 'default';

export const brand = {
  name: 'Neutral Dark',
  colors: {
    primary: '#7C3AED',
    primaryLight: '#A78BFA',
    accent: '#22D3EE',
    textDark: '#0A0A0F',
    textMedium: '#A1A1AA',
    textLight: '#F4F4F5',
    bgLight: '#F4F4F5',
    bgDark: '#0A0A0F',
    bgAlt: '#12121A',
    bgOverlay: 'rgba(10, 10, 15, 0.92)',
    divider: '#27272A',
    shadow: 'rgba(0, 0, 0, 0.35)',
  },
  fonts: {
    primary: 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif',
    mono: '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace',
  },
  spacing: { xs: 8, sm: 16, md: 24, lg: 48, xl: 80, xxl: 120 },
  borderRadius: { sm: 8, md: 14, lg: 24 },
  typography: {
    h1: { size: 104, weight: 800 },
    h2: { size: 76, weight: 700 },
    h3: { size: 52, weight: 700 },
    body: { size: 40, weight: 400 },
    label: { size: 28, weight: 600, letterSpacing: 4 },
  },
  assets: {
    logo: undefined as string | undefined,
    logoLight: undefined as string | undefined,
  },
};

// Theme derived from brand (for component use)
export const brandTheme: Theme = {
  colors: brand.colors,
  fonts: brand.fonts,
  spacing: brand.spacing,
  borderRadius: brand.borderRadius,
  typography: brand.typography,
};
