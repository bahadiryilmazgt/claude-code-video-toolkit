/**
 * The film: format, scenes, transitions, audio and beat. Edit this file; the
 * scenes read everything else from the theme and the motion tokens.
 *
 * Timing rules (docs: .claude/skills/motion-design/references/motion-patterns.md):
 *   - first motion within 0.5 s, the hook lands inside 1.5 s
 *   - a new element at least every ~3 s, and at least one held beat per video
 *   - a transition overlaps the two scenes: total = sum(scenes) - sum(transitions)
 */
import type { FilmConfig } from './types';

export const film: FilmConfig = {
  format: 'reels',
  scenes: [
    {
      type: 'hook',
      durationSeconds: 3.2,
      kicker: 'MOTION SYSTEM',
      headline: 'Every frame\nearns its\nplace',
      hero: 'earns',
    },
    {
      type: 'stat',
      durationSeconds: 3.4,
      label: 'RENDER TIME SAVED',
      value: 87,
      suffix: '%',
      caption: 'One token file drives every scene',
      progress: 0.87,
      transition: { type: 'colorFlood', durationSeconds: 0.6, from: { x: 0.5, y: 0.85 } },
    },
    {
      type: 'list',
      durationSeconds: 3.6,
      title: 'Built in',
      items: ['Spring physics', 'Beat-locked cuts', 'Automatic QA'],
      transition: { type: 'whipPan', durationSeconds: 0.4, direction: 'left' },
    },
    {
      type: 'cta',
      durationSeconds: 3.0,
      headline: 'Describe it.\nShip it.',
      action: 'Start a project',
      url: 'your-site.com',
      transition: { type: 'fade', durationSeconds: 0.4 },
    },
  ],
  audio: {
    // tools/audio_mix.py output; skipped while the file does not exist
    music: 'audio/mix.m4a',
    musicVolume: 1,
  },
  // Fixed tempo; for a real track use the beat_map.py JSON:
  //   import beatmap from './beatmap.json';  beat: { map: beatmap }
  beat: { bpm: 120, offset: 0 },
  snapCutsToBeats: true,
};
