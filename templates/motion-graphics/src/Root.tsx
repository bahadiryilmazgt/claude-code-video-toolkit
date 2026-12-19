import React from 'react';
import { Composition } from 'remotion';
import { getFormat } from '../../../lib/motion';
import { MotionGraphics } from './MotionGraphics';
import { film } from './config/film';
import { motionTokens } from './config/theme';
import { beatFromConfig, buildTimeline } from './timeline';

/**
 * Two compositions from one film config: the configured format (9:16 by default)
 * and a 16:9 version. Scenes lay out from the safe area and a unit relative to the
 * short side, so both read correctly without separate layouts.
 */
export const RemotionRoot: React.FC = () => {
  const main = getFormat(film.format, motionTokens);
  const wide = getFormat('landscape', motionTokens);
  const fps = film.fps ?? main.fps;
  const frames = buildTimeline(film, fps, beatFromConfig(film)).totalFrames;
  return (
    <>
      <Composition id="MotionGraphics" component={MotionGraphics} durationInFrames={frames} fps={fps} width={main.width} height={main.height} defaultProps={{ film, fps }} />
      <Composition id="MotionGraphicsLandscape" component={MotionGraphics} durationInFrames={frames} fps={fps} width={wide.width} height={wide.height} defaultProps={{ film, fps }} />
    </>
  );
};
