/**
 * Scene timeline in frames, from the film config.
 *
 * In a TransitionSeries the transition into scene i overlaps scenes i-1 and i, so
 * total = sum(scene frames) - sum(transition frames). With `snapCutsToBeats` each
 * transition's midpoint (the perceived cut) moves to the nearest beat and the
 * scene lengths are re-derived around it, which keeps every cut on the music
 * without hand-tuning durations.
 */
import { beatGrid, fromBeatMap, type BeatGrid } from '../../../lib/motion';
import type { FilmConfig, TransitionSpec } from './config/types';

export interface TimelineScene {
  index: number;
  startFrame: number;
  durationInFrames: number;
  /** frames of the transition INTO this scene (0 for the first) */
  transitionFrames: number;
}

export interface Timeline {
  fps: number;
  scenes: TimelineScene[];
  totalFrames: number;
  /** perceived cut times in seconds (transition midpoints) */
  cuts: number[];
}

export const transitionSeconds = (t: TransitionSpec | undefined): number => {
  if (!t || t.type === 'none') return 0;
  const d = 'durationSeconds' in t && t.durationSeconds !== undefined ? t.durationSeconds : t.type === 'whipPan' ? 0.4 : 0.6;
  return d;
};

export const beatFromConfig = (film: FilmConfig): BeatGrid | null => {
  if (!film.beat) return null;
  if ('map' in film.beat) return fromBeatMap(film.beat.map);
  return beatGrid(film.beat);
};

export function buildTimeline(film: FilmConfig, fps: number, beat: BeatGrid | null): Timeline {
  const n = film.scenes.length;
  const tf = film.scenes.map((s, i) => (i === 0 ? 0 : Math.round(transitionSeconds(s.transition) * fps)));
  // nominal sequence starts: s_i = s_{i-1} + d_{i-1} - T_i
  const nominal: number[] = [];
  let acc = 0;
  for (let i = 0; i < n; i++) {
    if (i > 0) acc -= tf[i];
    nominal.push(acc);
    acc += Math.round(film.scenes[i].durationSeconds * fps);
  }
  const endNominal = acc;
  const starts = nominal.slice();
  if (film.snapCutsToBeats && beat) {
    for (let i = 1; i < n; i++) {
      const mid = (nominal[i] + tf[i] / 2) / fps;
      const snapped = beat.beatTime(beat.nearestBeat(mid));
      starts[i] = Math.max(starts[i - 1] + tf[i] + 1, Math.round(snapped * fps - tf[i] / 2));
    }
  }
  // film.durationSeconds pins the end: the last scene absorbs whatever snapping moved
  const pinned = film.durationSeconds ? Math.round(film.durationSeconds * fps) : null;
  if (pinned !== null && pinned <= starts[n - 1] + tf[n - 1]) {
    throw new Error(
      `film.durationSeconds (${film.durationSeconds}s) ends before the last scene's transition finishes ` +
        `(frame ${starts[n - 1] + tf[n - 1]}): lengthen it or shorten the scenes before it`,
    );
  }
  const scenes: TimelineScene[] = starts.map((s, i) => {
    const end =
      i < n - 1 ? starts[i + 1] + tf[i + 1] : pinned ?? s + Math.round(film.scenes[i].durationSeconds * fps);
    return { index: i, startFrame: s, durationInFrames: Math.max(1, end - s), transitionFrames: tf[i] };
  });
  const last = scenes[n - 1];
  const totalFrames =
    pinned ?? (film.snapCutsToBeats && beat ? last.startFrame + last.durationInFrames : endNominal);
  return {
    fps,
    scenes,
    totalFrames,
    cuts: scenes.slice(1).map((s) => +((s.startFrame + s.transitionFrames / 2) / fps).toFixed(3)),
  };
}
