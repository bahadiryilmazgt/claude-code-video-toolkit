/**
 * MotionProvider — React context carrying the motion tokens (easing, springs,
 * durations, stagger, safe areas) for a composition. Components in
 * lib/components read it through useMotion(); without a provider they get the
 * toolkit defaults from tokens.json, so the provider is optional.
 *
 *   <MotionProvider overrides={brand.motion}>
 *     <MyComposition />
 *   </MotionProvider>
 *
 * Colours stay in lib/theme (ThemeProvider / useTheme): motion and colour are
 * separate concerns so a brand can override one without the other.
 */
import React, { createContext, useContext, useMemo } from 'react';
import { createMotionTokens, MOTION_TOKENS, MotionTokens } from './tokens';
import { cubicBezier, EaseFn } from './easing';
import type { RemotionSpringConfig } from './spring';

export interface Motion {
  tokens: MotionTokens;
  /** token easing as a function */
  easing: (name: string) => EaseFn;
  /** token spring as a Remotion spring config */
  spring: (name: string) => RemotionSpringConfig;
  /** seconds -> frames for this composition's fps */
  frames: (seconds: number, fps: number) => number;
}

const build = (tokens: MotionTokens): Motion => {
  const cache = new Map<string, EaseFn>();
  return {
    tokens,
    easing: (name) => {
      let fn = cache.get(name);
      if (!fn) {
        const b = tokens.easing[name];
        if (!b) throw new Error(`Unknown easing token "${name}"`);
        fn = cubicBezier(b[0], b[1], b[2], b[3]);
        cache.set(name, fn);
      }
      return fn;
    },
    spring: (name) => {
      const s = tokens.spring[name];
      if (!s) throw new Error(`Unknown spring token "${name}"`);
      return { damping: s.damping, stiffness: s.stiffness, mass: s.mass };
    },
    frames: (seconds, fps) => Math.round(seconds * fps),
  };
};

const DEFAULT_MOTION = build(MOTION_TOKENS);
const MotionContext = createContext<Motion>(DEFAULT_MOTION);

export const MotionProvider: React.FC<{
  overrides?: Parameters<typeof createMotionTokens>[0];
  children: React.ReactNode;
}> = ({ overrides, children }) => {
  const value = useMemo(() => (overrides ? build(createMotionTokens(overrides)) : DEFAULT_MOTION), [overrides]);
  return <MotionContext.Provider value={value}>{children}</MotionContext.Provider>;
};

export const useMotion = (): Motion => useContext(MotionContext);
