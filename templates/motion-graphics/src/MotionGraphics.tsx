/**
 * MotionGraphics — the composition.
 *
 *   ThemeProvider (brand colours/type) + MotionProvider (tokens + brand overrides)
 *   LayerStack: 1 MeshGradient background (global time, so it never restarts at a cut)
 *               3 TransitionSeries of transparent scenes
 *               4 ColorGrade   5 FilmGrain + Vignette
 *   Audio: film.audio.music (tools/audio_mix.py output), skipped while missing.
 */
import React from 'react';
import { AbsoluteFill, Audio, getStaticFiles, staticFile } from 'remotion';
import { TransitionSeries, linearTiming, type TransitionPresentation } from '@remotion/transitions';
import { fade } from '@remotion/transitions/fade';
import { slide } from '@remotion/transitions/slide';
import { LayerStack } from '../../../lib/components';
import { MotionProvider } from '../../../lib/motion';
import { ThemeProvider } from '../../../lib/theme';
import { colorFlood, whipPan } from '../../../lib/transitions';
import { film as defaultFilm } from './config/film';
import { motionTokens, palette, theme } from './config/theme';
import type { FilmConfig, SceneConfig, TransitionSpec } from './config/types';
import { BeatProvider, SceneProvider } from './components/film-context';
import { CtaScene } from './scenes/CtaScene';
import { HookScene } from './scenes/HookScene';
import { ListScene } from './scenes/ListScene';
import { StatScene } from './scenes/StatScene';
import { beatFromConfig, buildTimeline } from './timeline';

const SceneSwitch: React.FC<{ scene: SceneConfig }> = ({ scene }) => {
  switch (scene.type) {
    case 'hook':
      return <HookScene scene={scene} />;
    case 'stat':
      return <StatScene scene={scene} />;
    case 'list':
      return <ListScene scene={scene} />;
    case 'cta':
      return <CtaScene scene={scene} />;
  }
};

type AnyPresentation = TransitionPresentation<Record<string, unknown>>;

const presentationFor = (t: TransitionSpec, flood: string): AnyPresentation => {
  switch (t.type) {
    case 'colorFlood':
      return colorFlood({ color: t.color ?? flood, from: t.from }) as unknown as AnyPresentation;
    case 'whipPan':
      return whipPan({ direction: t.direction ?? 'left' }) as unknown as AnyPresentation;
    case 'slide':
      return slide({ direction: t.direction ?? 'from-right' }) as unknown as AnyPresentation;
    default:
      return fade() as unknown as AnyPresentation;
  }
};

const hasFile = (name?: string) => !!name && getStaticFiles().some((f) => f.name === name);

export const MotionGraphics: React.FC<{ film?: FilmConfig; fps?: number }> = ({ film = defaultFilm, fps = 30 }) => {
  const beat = beatFromConfig(film);
  const tl = buildTimeline(film, fps, beat);
  const p = palette(theme);
  const music = film.audio?.music;
  const vo = film.audio?.voiceover;
  return (
    <ThemeProvider theme={theme}>
      <MotionProvider overrides={motionTokens}>
        <BeatProvider value={beat}>
          <AbsoluteFill style={{ background: p.bg }}>
            <LayerStack>
              <TransitionSeries>
                {film.scenes.map((scene, i) => {
                  const t = tl.scenes[i];
                  const items = [];
                  if (i > 0 && t.transitionFrames > 0 && scene.transition) {
                    items.push(
                      <TransitionSeries.Transition
                        key={`t${i}`}
                        presentation={presentationFor(scene.transition, p.primary)}
                        timing={linearTiming({ durationInFrames: t.transitionFrames })}
                      />,
                    );
                  }
                  items.push(
                    <TransitionSeries.Sequence key={`s${i}`} durationInFrames={t.durationInFrames}>
                      <SceneProvider value={{ index: i, startFrame: t.startFrame, durationInFrames: t.durationInFrames, isLast: i === film.scenes.length - 1 }}>
                        <SceneSwitch scene={scene} />
                      </SceneProvider>
                    </TransitionSeries.Sequence>,
                  );
                  return items;
                })}
              </TransitionSeries>
            </LayerStack>
            {hasFile(music) && <Audio src={staticFile(music!)} volume={film.audio?.musicVolume ?? 1} />}
            {hasFile(vo) && <Audio src={staticFile(vo!)} />}
          </AbsoluteFill>
        </BeatProvider>
      </MotionProvider>
    </ThemeProvider>
  );
};
