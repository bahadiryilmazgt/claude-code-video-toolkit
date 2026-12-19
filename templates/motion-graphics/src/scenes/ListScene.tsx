/**
 * List: title, then items entering one after another (token stagger), each with an
 * index chip that pops on its own spring.
 */
import React from 'react';
import { Entrance, Exit, Stagger } from '../../../../lib/components';
import { useMotion } from '../../../../lib/motion';
import { useTheme } from '../../../../lib/theme';
import { palette } from '../config/theme';
import type { ListScene as ListConfig } from '../config/types';
import { AccentRule } from '../components/Accent';
import { useScene } from '../components/film-context';
import { Safe, useUnit } from '../components/Safe';

export const ListScene: React.FC<{ scene: ListConfig }> = ({ scene }) => {
  const theme = useTheme();
  const m = useMotion();
  const p = palette(theme);
  const u = useUnit();
  const { durationInFrames, isLast } = useScene();
  const content = (
    <Safe gap={44 * u}>
      <Entrance delaySec={0.1} rise={24 * u} spring="heavy">
        <div style={{ fontFamily: p.font, fontSize: theme.typography.h2.size * 1.25 * u, fontWeight: 800, letterSpacing: -1.5 * u, color: p.ink }}>
          {scene.title}
        </div>
      </Entrance>
      <AccentRule startSec={0.25} width={160 * u} color={p.accent} thickness={6 * u} />
      <Stagger
        startSec={0.45}
        stepSec={m.tokens.stagger.item * 1.6}
        entrance={{ rise: 0, slide: 60 * u, spring: 'smooth', blur: 6 }}
        style={{ display: 'flex', flexDirection: 'column', gap: 36 * u }}
      >
        {scene.items.map((item, i) => (
          <div key={item} style={{ display: 'flex', alignItems: 'center', gap: 28 * u }}>
            <div
              style={{
                width: 84 * u,
                height: 84 * u,
                borderRadius: theme.borderRadius.md * u,
                background: i === 0 ? p.primary : 'transparent',
                border: `${3 * u}px solid ${i === 0 ? p.primary : p.line}`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontFamily: p.mono,
                fontSize: 30 * u,
                fontWeight: 700,
                color: i === 0 ? '#fff' : p.muted,
              }}
            >
              {String(i + 1).padStart(2, '0')}
            </div>
            <div style={{ fontFamily: p.font, fontSize: theme.typography.h3.size * 1.2 * u, fontWeight: 700, color: p.ink }}>{item}</div>
          </div>
        ))}
      </Stagger>
    </Safe>
  );
  return isLast ? content : <Exit at={durationInFrames}>{content}</Exit>;
};
