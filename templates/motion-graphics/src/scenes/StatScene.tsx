/**
 * Stat: label, a big counter and a progress bar driven by the SAME curve, so the
 * number and the bar arrive together; caption blurs in once the count settles.
 */
import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { Counter, Entrance, Exit, WordReveal } from '../../../../lib/components';
import { useMotion } from '../../../../lib/motion';
import { useTheme } from '../../../../lib/theme';
import { palette } from '../config/theme';
import type { StatScene as StatConfig } from '../config/types';
import { Kicker } from '../components/Accent';
import { useScene } from '../components/film-context';
import { Safe, useUnit } from '../components/Safe';

const COUNT_START = 0.35;
const COUNT_SECONDS = 1.4;

export const StatScene: React.FC<{ scene: StatConfig }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const m = useMotion();
  const theme = useTheme();
  const p = palette(theme);
  const u = useUnit();
  const { durationInFrames, isLast } = useScene();
  const k = interpolate(frame, [COUNT_START * fps, (COUNT_START + COUNT_SECONDS) * fps], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: m.easing('out'),
  });
  const barWidth = 760 * u;
  const fill = (scene.progress ?? 1) * k;
  const content = (
    <Safe gap={28 * u}>
      <Entrance delaySec={0.1} rise={18 * u}>
        <Kicker text={scene.label} color={p.muted} size={theme.typography.label.size * u} spacing={(theme.typography.label.letterSpacing ?? 4) * u} font={p.font} />
      </Entrance>
      <Entrance delaySec={0.2} fromScale={0.9} spring="heavy" blur={10}>
        <div style={{ fontFamily: p.font, fontSize: 300 * u, fontWeight: 800, lineHeight: 0.95, letterSpacing: -8 * u, color: p.ink }}>
          <Counter
            to={scene.value}
            from={scene.from ?? 0}
            startSec={COUNT_START}
            durationSec={COUNT_SECONDS}
            easing="out"
            decimals={scene.decimals ?? 0}
            prefix={scene.prefix}
          />
          {scene.suffix && <span style={{ color: p.accent }}>{scene.suffix}</span>}
        </div>
      </Entrance>
      <Entrance delaySec={0.3} slide={-30 * u} rise={0}>
        <div style={{ width: barWidth, height: 14 * u, borderRadius: 14 * u, background: p.line, overflow: 'hidden' }}>
          <div
            style={{
              width: barWidth * fill,
              height: '100%',
              borderRadius: 14 * u,
              background: `linear-gradient(90deg, ${p.primary}, ${p.accent})`,
              boxShadow: `0 0 ${24 * u}px ${p.primary}`,
            }}
          />
        </div>
      </Entrance>
      {scene.caption && (
        <WordReveal
          text={scene.caption}
          startSec={COUNT_START + COUNT_SECONDS * 0.7}
          mode="blur"
          style={{ fontFamily: p.font, fontSize: theme.typography.body.size * u, fontWeight: 500, color: p.muted, maxWidth: 820 * u }}
        />
      )}
    </Safe>
  );
  return isLast ? content : <Exit at={durationInFrames}>{content}</Exit>;
};
