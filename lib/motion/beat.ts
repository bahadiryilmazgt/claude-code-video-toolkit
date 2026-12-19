/**
 * Beat grid helpers: place cuts, entrances and punches on the music.
 *
 * Use `beatGrid({ bpm, offset })` for a fixed tempo, or `fromBeatMap(json)` with
 * the output of `tools/beat_map.py` (measured beats, downbeats and the real drop —
 * never trust an auto grid for the drop; beat_map.py finds it by band energy).
 *
 *   framesPerBeat = fps * 60 / BPM
 *
 * Adapted from claude-motion-design (beat map rules) and claude-remotion-skill
 * (`B(beats)` beat->frame helper in the FirstReplyWins theme).
 */

export interface BeatMap {
  bpm: number;
  beatPeriod: number;
  /** seconds */
  beats: number[];
  /** seconds */
  downbeats?: number[];
  beatsPerBar?: number;
  drop?: { time: number; bar?: number; confidence?: number } | null;
  /**
   * tools/beat_map.py --drop-at: the song plays from `songStart` at film 0, or, when the
   * drop is earlier in the song than in the film, enters `musicDelay` seconds into the film.
   */
  alignment?: { songStart: number; musicDelay?: number; dropInFilm?: number } | null;
}

export interface BeatGrid {
  bpm: number;
  /** seconds per beat */
  period: number;
  beatsPerBar: number;
  /** time (s) of beat n (film time) */
  beatTime: (n: number) => number;
  /** frame of beat n, rounded so every cut lands on a whole frame */
  beatFrame: (n: number, fps: number) => number;
  /** frame of bar n (bar 0 = first downbeat) */
  barFrame: (n: number, fps: number) => number;
  /** nearest beat index to time t */
  nearestBeat: (t: number) => number;
  /** snap t to the nearest beat if within `tolerance` seconds (reveals <= 0.15 s, small entrances <= 0.10 s) */
  snap: (t: number, tolerance?: number) => number;
  /** 0..1 position inside the current beat */
  phase: (t: number) => number;
  /** beat times inside [t0, t1) */
  beatsIn: (t0: number, t1: number) => number[];
}

export function beatGrid(opts: { bpm: number; offset?: number; beatsPerBar?: number }): BeatGrid {
  const period = 60 / opts.bpm;
  const offset = opts.offset ?? 0;
  const beatsPerBar = opts.beatsPerBar ?? 4;
  const beatTime = (n: number) => offset + n * period;
  const nearestBeat = (t: number) => Math.round((t - offset) / period);
  return {
    bpm: opts.bpm,
    period,
    beatsPerBar,
    beatTime,
    beatFrame: (n, fps) => Math.round(beatTime(n) * fps),
    barFrame: (n, fps) => Math.round(beatTime(n * beatsPerBar) * fps),
    nearestBeat,
    snap: (t, tolerance = 0.15) => {
      const b = beatTime(nearestBeat(t));
      return Math.abs(b - t) <= tolerance ? b : t;
    },
    phase: (t) => {
      const x = (t - offset) / period;
      return x - Math.floor(x);
    },
    beatsIn: (t0, t1) => {
      const out: number[] = [];
      for (let n = Math.ceil((t0 - offset) / period); beatTime(n) < t1; n++) out.push(beatTime(n));
      return out;
    },
  };
}

/**
 * Grid from a measured beat map. Beat times are shifted into FILM time using
 * `alignment.songStart` (the song plays from that point when the film starts) and
 * `alignment.musicDelay` (the music enters that late).
 */
export function fromBeatMap(map: BeatMap): BeatGrid & { beats: number[]; drop: number | null } {
  const shift = (map.alignment?.songStart ?? 0) - (map.alignment?.musicDelay ?? 0);
  const beats = map.beats.map((b) => b - shift);
  const first = beats.find((b) => b >= 0) ?? beats[0] ?? 0;
  const n0 = Math.round(first / map.beatPeriod);
  const grid = beatGrid({ bpm: map.bpm, offset: first - n0 * map.beatPeriod, beatsPerBar: map.beatsPerBar ?? 4 });
  return { ...grid, beats, drop: map.drop ? map.drop.time - shift : null };
}
