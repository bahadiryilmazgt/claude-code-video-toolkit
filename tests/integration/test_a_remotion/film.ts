/**
 * TEST A film: 5.0 s, 540x960 (draft916), 120 BPM. Copied over the motion-graphics
 * template's src/config/film.ts by run_test_a.py.
 *
 *   hook  0.00-1.70  masked word-by-word headline, hero word, kicker, accent rule
 *   stat  ~1.27-3.17 colorFlood transition whose midpoint snaps to the 1.5 s beat (the drop);
 *                    counter + progress bar on the same custom curve, blurred caption
 *   list  ~2.87-5.00 whipPan transition snapped to the 3.0 s beat; staggered items
 *
 * The music is a 9 s bed whose drop is at 4.0 s in the song; beat_map --drop-at 1.5 aligns it
 * (songStart 2.5 s) and the film reads its beat grid from that map.
 *
 * snapCutsToBeats moves the two cuts onto the beats at 1.5 s and 3.0 s; durationSeconds pins
 * the film at exactly 5.0 s (150 frames) whatever the snapping did.
 */
import type { FilmConfig } from './types';
import type { BeatMap } from '../../../../lib/motion';
// tools/beat_map.py output for the music, aligned with --drop-at 1.5 (run_test_a.py writes it)
import beatmap from '../../public/audio/music/beatmap.json';

export const film: FilmConfig = {
  format: 'draft916',
  fps: 30,
  scenes: [
    {
      type: 'hook',
      durationSeconds: 1.7,
      kicker: 'TEST A',
      headline: 'Motion\nwith intent',
      hero: 'intent',
    },
    {
      type: 'stat',
      durationSeconds: 2.0,
      label: 'FRAMES CHECKED',
      value: 150,
      caption: 'Every one of them',
      progress: 1,
      transition: { type: 'colorFlood', durationSeconds: 0.5, from: { x: 0.5, y: 0.9 } },
    },
    {
      type: 'list',
      durationSeconds: 64 / 30,
      title: 'Built in',
      items: ['Springs', 'Beat cuts', 'Auto QA'],
      transition: { type: 'whipPan', durationSeconds: 0.3, direction: 'left' },
    },
  ],
  audio: { music: 'audio/mix.m4a', musicVolume: 1 },
  // the measured grid, shifted into film time by the drop alignment (song starts 2.5 s in)
  beat: { map: beatmap as unknown as BeatMap },
  snapCutsToBeats: true,
  // pin the length: snapping to the MEASURED grid (120.1 BPM) may move a cut by a frame,
  // and the last scene absorbs it instead of the film changing length
  durationSeconds: 5,
};
