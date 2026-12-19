/**
 * Film-level context for scenes: where each scene sits on the global timeline and
 * the beat grid, so beat-locked accents line up with the music even though
 * useCurrentFrame() is scene-local inside a TransitionSeries.
 */
import React, { createContext, useContext } from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import type { BeatGrid } from '../../../../lib/motion';

export interface SceneTiming {
  index: number;
  /** global frame where this scene's sequence starts */
  startFrame: number;
  durationInFrames: number;
  isLast: boolean;
}

const SceneContext = createContext<SceneTiming>({ index: 0, startFrame: 0, durationInFrames: 1, isLast: true });
const BeatContext = createContext<BeatGrid | null>(null);

export const SceneProvider: React.FC<{ value: SceneTiming; children: React.ReactNode }> = ({ value, children }) => (
  <SceneContext.Provider value={value}>{children}</SceneContext.Provider>
);
export const BeatProvider: React.FC<{ value: BeatGrid | null; children: React.ReactNode }> = ({ value, children }) => (
  <BeatContext.Provider value={value}>{children}</BeatContext.Provider>
);

export const useScene = () => useContext(SceneContext);
export const useBeat = () => useContext(BeatContext);

/** Global film time in seconds (scene start + local frame). */
export const useFilmTime = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { startFrame } = useScene();
  return (startFrame + frame) / fps;
};

/**
 * Pulse on every beat: an ease-out `attack` (seconds) up to 1, then an exponential
 * `decay` (seconds). 0 without a beat grid or before the first beat. Use for scale
 * punches and glow pulses, never for layout. A zero attack would jump in one frame.
 */
export const useBeatPulse = (decay = 0.12, attack = 0.04) => {
  const t = useFilmTime();
  const beat = useBeat();
  if (!beat) return 0;
  const n = beat.nearestBeat(t);
  const tb = beat.beatTime(n) <= t ? beat.beatTime(n) : beat.beatTime(n - 1);
  if (tb < 0) return 0;
  const x = t - tb;
  return x < attack ? 1 - (1 - x / attack) ** 2 : Math.exp(-(x - attack) / decay);
};
