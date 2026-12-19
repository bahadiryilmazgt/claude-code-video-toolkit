/**
 * LayerStack — the five-layer scene stack in the right order, so nobody puts the
 * grain under the grade again:
 *
 *   1 background   MeshGradient (or your own) — never a flat solid
 *   2 assets       footage (OffthreadVideo), stills (KenBurns)
 *   3 graphics     type, UI, shapes, counters
 *   4 grade        ColorGrade
 *   5 texture      FilmGrain + Vignette (topmost)
 *
 * Every slot is optional; pass `grade={false}` / `texture={false}` to drop them.
 *
 * Adapted from claude-remotion-skill (rule 5, "Five-layer stack in every scene").
 */
import React from 'react';
import { AbsoluteFill } from 'remotion';
import { ColorGrade, ColorGradeProps } from './ColorGrade';
import { FilmGrain } from './FilmGrain';
import { MeshGradient } from './MeshGradient';
import { Vignette } from './Vignette';
import { useMotion } from '../motion/MotionProvider';

export interface LayerStackProps {
  /** Layer 1. Default <MeshGradient /> */
  background?: React.ReactNode;
  /** Layer 2 */
  assets?: React.ReactNode;
  /** Layer 3 (children also go here) */
  children?: React.ReactNode;
  /** Layer 4: false to disable, or ColorGrade props */
  grade?: false | ColorGradeProps;
  /** Layer 5: false to disable */
  texture?: false | { grain?: number; vignette?: number; blendMode?: string };
}

export const LayerStack: React.FC<LayerStackProps> = ({ background, assets, children, grade = {}, texture = {} }) => {
  const m = useMotion();
  return (
    <AbsoluteFill>
      <AbsoluteFill>{background ?? <MeshGradient />}</AbsoluteFill>
      {assets && <AbsoluteFill>{assets}</AbsoluteFill>}
      <AbsoluteFill>{children}</AbsoluteFill>
      {grade !== false && <ColorGrade {...grade} />}
      {texture !== false && (
        <>
          <FilmGrain opacity={texture.grain ?? m.tokens.grade.grainOpacity} blendMode={texture.blendMode ?? 'overlay'} />
          <Vignette intensity={texture.vignette ?? m.tokens.grade.vignette} centerSize={56} />
        </>
      )}
    </AbsoluteFill>
  );
};
