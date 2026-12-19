/**
 * Hook: kicker label, masked word-by-word headline with a hero word, a drawn rule.
 * First motion at 0.1 s, headline complete well inside the 1.5 s hook window.
 */
import React from 'react';
import { Breathe, Entrance, Exit, WordReveal } from '../../../../lib/components';
import { useTheme } from '../../../../lib/theme';
import { palette } from '../config/theme';
import type { HookScene as HookConfig } from '../config/types';
import { AccentRule, Kicker } from '../components/Accent';
import { useScene } from '../components/film-context';
import { Safe, useUnit } from '../components/Safe';

export const HookScene: React.FC<{ scene: HookConfig }> = ({ scene }) => {
  const theme = useTheme();
  const p = palette(theme);
  const u = useUnit();
  const { durationInFrames, isLast } = useScene();
  const words = scene.headline.split(/\s+/).filter(Boolean).length;
  const content = (
    <Safe gap={36 * u}>
      {scene.kicker && (
        <Entrance delaySec={0.1} rise={18 * u} spring="smooth">
          <Kicker text={scene.kicker} color={p.accent} size={theme.typography.label.size * u} spacing={(theme.typography.label.letterSpacing ?? 4) * u} font={p.font} />
        </Entrance>
      )}
      <Breathe phaseSec={0.4}>
        <WordReveal
          text={scene.headline}
          startSec={0.22}
          mode="mask"
          align="left"
          hero={scene.hero}
          heroColor={p.hero}
          heroGlow
          style={{ fontFamily: p.font, fontSize: theme.typography.h1.size * 1.3 * u, fontWeight: 800, lineHeight: 1.02, letterSpacing: -3 * u, color: p.ink }}
        />
      </Breathe>
      <AccentRule startSec={0.3 + words * 0.08} width={220 * u} color={p.primary} thickness={8 * u} />
    </Safe>
  );
  return isLast ? content : <Exit at={durationInFrames}>{content}</Exit>;
};
