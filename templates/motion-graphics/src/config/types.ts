/**
 * Types for the motion-graphics template.
 *
 * Theme types come from lib/theme (colour, type, spacing); motion tokens from
 * lib/motion (easing, springs, durations, formats). This file only adds the film
 * and scene shapes.
 */
export type {
  Theme,
  ThemeColors,
  ThemeFonts,
  ThemeSpacing,
  ThemeBorderRadius,
  ThemeTypography,
} from '../../../../lib/theme';

import type { BeatMap } from '../../../../lib/motion';

/** Transition INTO a scene. Lengths are seconds so they hold at any fps. */
export type TransitionSpec =
  | { type: 'none' }
  | { type: 'fade'; durationSeconds?: number }
  | { type: 'slide'; durationSeconds?: number; direction?: 'from-left' | 'from-right' | 'from-top' | 'from-bottom' }
  | { type: 'colorFlood'; durationSeconds?: number; color?: string; from?: { x: number; y: number } }
  | { type: 'whipPan'; durationSeconds?: number; direction?: 'left' | 'right' | 'up' | 'down' };

interface SceneBase {
  /** Scene length in seconds (on screen, including the transition into it) */
  durationSeconds: number;
  transition?: TransitionSpec;
}

/** Kinetic headline: kicker label, masked word reveal, hero word */
export interface HookScene extends SceneBase {
  type: 'hook';
  kicker?: string;
  headline: string;
  /** word (or index) that gets the hero colour + glow */
  hero?: string | number;
}

/** Big animated number with a label, a caption and a progress bar on the same curve */
export interface StatScene extends SceneBase {
  type: 'stat';
  label: string;
  value: number;
  from?: number;
  prefix?: string;
  suffix?: string;
  decimals?: number;
  caption?: string;
  /** 0..1 fill of the bar at the end of the count. Default 1 */
  progress?: number;
}

/** Title + staggered list */
export interface ListScene extends SceneBase {
  type: 'list';
  title: string;
  items: string[];
}

/** Closing call to action */
export interface CtaScene extends SceneBase {
  type: 'cta';
  headline: string;
  action: string;
  url?: string;
}

export type SceneConfig = HookScene | StatScene | ListScene | CtaScene;

export interface FilmConfig {
  /** Format preset from lib/motion/tokens.json (reels, shorts, tiktok, landscape, square, portrait45 …) */
  format: string;
  /** Override fps (default: the format's) */
  fps?: number;
  scenes: SceneConfig[];
  audio?: {
    /** File under public/, e.g. 'audio/mix.m4a' (tools/audio_mix.py output). Skipped if missing. */
    music?: string;
    musicVolume?: number;
    voiceover?: string;
  };
  /**
   * Beat source for beat-locked accents: a fixed tempo, or the JSON written by
   * `uv run tools/beat_map.py song.mp3 --drop-at <s> --out src/config/beatmap.json`.
   */
  beat?: { bpm: number; offset?: number; beatsPerBar?: number } | { map: BeatMap } | null;
  /** Move every transition midpoint onto the nearest beat (needs `beat`) */
  snapCutsToBeats?: boolean;
  /**
   * Total length in seconds. When set, the last scene ends exactly here, so moving cuts
   * onto beats redistributes time between scenes instead of changing the film's length
   * (platform limits, a music bed of fixed length). Omit to derive the length from the scenes.
   */
  durationSeconds?: number;
}
