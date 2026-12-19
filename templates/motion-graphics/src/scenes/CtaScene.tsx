/**
 * CTA: headline rises in, a spark burst behind the action button, the button
 * punches on every beat (the only element allowed to move with the music here),
 * URL last. The final scene never exits: it holds for the poster frame / loop.
 */
import React from 'react';
import { Entrance, Exit, Spark, WordReveal } from '../../../../lib/components';
import { useTheme } from '../../../../lib/theme';
import { palette } from '../config/theme';
import type { CtaScene as CtaConfig } from '../config/types';
import { BeatPunch } from '../components/Accent';
import { useScene } from '../components/film-context';
import { Safe, useUnit } from '../components/Safe';

export const CtaScene: React.FC<{ scene: CtaConfig }> = ({ scene }) => {
  const theme = useTheme();
  const p = palette(theme);
  const u = useUnit();
  const { durationInFrames, isLast } = useScene();
  const content = (
    <Safe gap={120 * u} align="center">
      <WordReveal
        text={scene.headline}
        startSec={0.1}
        mode="rise"
        align="center"
        style={{ fontFamily: p.font, fontSize: theme.typography.h1.size * 1.2 * u, fontWeight: 800, lineHeight: 1.04, letterSpacing: -2 * u, color: p.ink, textAlign: 'center' }}
      />
      <div style={{ position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ position: 'absolute', opacity: 0.45 }}>
          <Spark size={300 * u} delaySec={0.55} rays={14} color={p.accent} />
        </div>
        <Entrance delaySec={0.6} fromScale={0.8} spring="ui" rise={0}>
          <BeatPunch amount={0.04}>
            <div
              style={{
                padding: `${30 * u}px ${64 * u}px`,
                borderRadius: 999,
                background: p.primary,
                boxShadow: `0 ${18 * u}px ${60 * u}px ${p.primary}88`,
                fontFamily: p.font,
                fontSize: theme.typography.h3.size * u,
                fontWeight: 800,
                color: '#fff',
                whiteSpace: 'nowrap',
              }}
            >
              {scene.action}
            </div>
          </BeatPunch>
        </Entrance>
      </div>
      {scene.url && (
        <Entrance delaySec={0.95} rise={16 * u}>
          <div style={{ fontFamily: p.mono, fontSize: theme.typography.label.size * 1.1 * u, color: p.muted, letterSpacing: 2 * u }}>{scene.url}</div>
        </Entrance>
      )}
    </Safe>
  );
  return isLast ? content : <Exit at={durationInFrames}>{content}</Exit>;
};
