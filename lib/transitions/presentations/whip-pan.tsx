/**
 * Whip Pan Transition
 *
 * Both scenes travel together like a fast camera pan; directional motion blur
 * follows the instantaneous speed (strongest mid-whip, none at rest), so the cut
 * hides inside the blur. Uses the `inOut` token curve: slow out, fast middle,
 * slow in — the move must not start or end at full speed.
 *
 * Best for: energetic scene changes, list -> detail, beat-synced cuts.
 * Timing: 8–14 frames at 30 fps.
 *
 * Adapted from claude-remotion-skill (motion-patterns §14 "Whip pan").
 */
import type { TransitionPresentation, TransitionPresentationComponentProps } from '@remotion/transitions';
import React from 'react';
import { AbsoluteFill, useVideoConfig } from 'remotion';
import { EASE } from '../../motion/easing';

export type WhipPanProps = {
  /** Direction the camera moves. Default 'left' (content slides left) */
  direction?: 'left' | 'right' | 'up' | 'down';
  /** Peak blur in px. Default 24 */
  blur?: number;
};

const WhipPanPresentation: React.FC<TransitionPresentationComponentProps<WhipPanProps>> = ({
  children,
  presentationDirection,
  presentationProgress,
  passedProps,
}) => {
  const { width, height } = useVideoConfig();
  const { direction = 'left', blur = 24 } = passedProps;
  const p = EASE.inOut(presentationProgress);
  // numerical speed of the eased progress, normalised to its peak (~2.5 for inOut quint)
  const h = 0.002;
  const v = (EASE.inOut(Math.min(1, presentationProgress + h)) - EASE.inOut(Math.max(0, presentationProgress - h))) / (2 * h);
  const b = Math.min(1, v / 2.5) * blur;
  const horizontal = direction === 'left' || direction === 'right';
  const sign = direction === 'left' || direction === 'up' ? -1 : 1;
  const span = horizontal ? width : height;
  const offset = presentationDirection === 'exiting' ? sign * p * span : sign * (p - 1) * span;
  const transform = horizontal ? `translateX(${offset}px)` : `translateY(${offset}px)`;
  // Directional blur along the travel axis (SVG feGaussianBlur with one-axis deviation)
  const id = `whip-${React.useId().replace(/:/g, '')}`;
  const dev = horizontal ? `${b.toFixed(2)} 0` : `0 ${b.toFixed(2)}`;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <svg width="0" height="0" style={{ position: 'absolute' }}>
        <filter id={id} x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation={dev} />
        </filter>
      </svg>
      <AbsoluteFill style={{ transform, filter: b > 0.5 ? `url(#${id})` : undefined }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

export const whipPan = (props: WhipPanProps = {}): TransitionPresentation<WhipPanProps> => ({
  component: WhipPanPresentation,
  props,
});
