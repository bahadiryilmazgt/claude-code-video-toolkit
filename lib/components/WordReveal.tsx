/**
 * WordReveal — word-by-word kinetic typography.
 *
 * Modes:
 *  - 'rise'  each word springs up + fades (default)
 *  - 'mask'  each word rises out of an overflow-hidden slot with a small rotation
 *            (the "masked text rise": translateY 110% -> 0 inside the mask)
 *  - 'blur'  fade + rise + de-blur (soft editorial look)
 *
 * A newline in `text` forces a line break (control the rag instead of leaving an orphan).
 *
 * One `hero` word can take the theme's primary colour (+ glow): the one-hero-colour
 * rule says only one element per frame wears it. Gaps between words are PX, not em
 * (em resolves against the parent's font size and collapses next to big type).
 *
 * Adapted from claude-remotion-skill (`WordReveal`) and claude-motion-design
 * (masked word rise with 55 ms stagger and 6° rotation).
 */
import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { useMotion } from '../motion/MotionProvider';
import { useTheme } from '../theme';

export type WordRevealMode = 'rise' | 'mask' | 'blur';

export interface WordRevealProps {
  text: string;
  /** Start in seconds. Default 0 */
  startSec?: number;
  /** Seconds between words. Default tokens.stagger.word */
  perWordSec?: number;
  mode?: WordRevealMode;
  /** Spring token. Default 'snappy' ('heavy' suits hero type) */
  spring?: string;
  /** Word (exact match, punctuation stripped) or index to highlight */
  hero?: string | number;
  /** Highlight colour. Default theme primary */
  heroColor?: string;
  /** Add a glow to the hero word. Default true */
  heroGlow?: boolean;
  /** Gap between words in px. Default 0.26 × fontSize when fontSize is a number, else 16 */
  gap?: number;
  /** Seconds (local) at which the words leave (reverse stagger, faster). Optional */
  exitSec?: number;
  align?: 'left' | 'center' | 'right';
  style?: React.CSSProperties;
}

const strip = (w: string) => w.replace(/[.,!?;:"'“”‘’()]/g, '');

export const WordReveal: React.FC<WordRevealProps> = ({
  text,
  startSec = 0,
  perWordSec,
  mode = 'rise',
  spring: springName = 'snappy',
  hero,
  heroColor,
  heroGlow = true,
  gap,
  exitSec,
  align = 'center',
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const theme = useTheme();
  const words = text.split(/[^\S\n]+|(?=\n)|(?<=\n)/).filter((w) => w && w !== ' ');
  const breaks = new Set<number>();
  const list: string[] = [];
  for (const w of words) {
    if (w === '\n') breaks.add(list.length);
    else list.push(w);
  }
  const per = perWordSec ?? m.tokens.stagger.word;
  const fontSize = typeof style?.fontSize === 'number' ? style.fontSize : undefined;
  const g = gap ?? (fontSize ? Math.round(fontSize * 0.26) : 16);
  const hc = heroColor ?? theme.colors.primary;
  const exitLen = m.tokens.duration.exit * fps;

  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        columnGap: g,
        justifyContent: align === 'center' ? 'center' : align === 'right' ? 'flex-end' : 'flex-start',
        ...style,
      }}
    >
      {list.map((word, i) => {
        const lineBreak = breaks.has(i) && i > 0 ? <span key={`br${i}`} style={{ flexBasis: '100%', height: 0 }} /> : null;
        const p = spring({ frame: frame - (startSec + i * per) * fps, fps, config: m.spring(springName) });
        let out = 0;
        if (exitSec !== undefined) {
          const e0 = exitSec * fps - exitLen + (list.length - 1 - i) * (per * fps * 0.4);
          out = interpolate(frame, [e0, e0 + exitLen * 0.7], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
            easing: m.easing('in'),
          });
        }
        const isHero = hero !== undefined && (typeof hero === 'number' ? hero === i : strip(word) === strip(hero));
        const color = isHero ? hc : undefined;
        const glow = isHero && heroGlow ? `0 0 60px ${hc}66, 0 0 120px ${hc}33` : undefined;
        const q = Math.min(1, Math.max(0, p));

        if (mode === 'mask') {
          const y = (1 - p) * 110 + out * -110;
          const rot = (1 - q) * 6;
          return (
            <React.Fragment key={i}>
            {lineBreak}
            <span
              style={{ display: 'inline-block', overflow: 'hidden', paddingBottom: '0.12em', marginBottom: '-0.12em', verticalAlign: 'top' }}
            >
              <span
                style={{
                  display: 'inline-block',
                  transform: `translateY(${y}%) rotate(${rot}deg)`,
                  transformOrigin: '0% 100%',
                  color,
                  textShadow: glow,
                }}
              >
                {word}
              </span>
            </span>
            </React.Fragment>
          );
        }
        const blur = mode === 'blur' ? (1 - q) * 8 : 0;
        return (
          <React.Fragment key={i}>
          {lineBreak}
          <span
            style={{
              display: 'inline-block',
              opacity: q * (1 - out),
              transform: `translateY(${(1 - p) * m.tokens.distance.wordRise - out * m.tokens.distance.wordRise}px)`,
              filter: blur > 0.05 ? `blur(${blur}px)` : undefined,
              color,
              textShadow: glow,
            }}
          >
            {word}
          </span>
          </React.Fragment>
        );
      })}
    </div>
  );
};
