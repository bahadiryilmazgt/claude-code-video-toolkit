/**
 * lib/motion — the toolkit's motion design system.
 *
 * Pure (React-free) helpers you can also run under tsx, plus a React provider:
 *
 *   tokens     tokens.json: easing, springs, durations, stagger, formats/safe areas
 *   easing     cubicBezier, EASE token curves, classic curve library, progress()
 *   spring     closed-form springs in SECONDS (fps independent), springTrack()
 *   keyframes  track / poseTrack / stepTrack / cameraTrack (log-space zoom) / punch
 *   beat       beat grids from BPM or from tools/beat_map.py output
 *   secondary  pre-simulated follow-through springs (makeSpringResponse, makeFollower)
 *   noise      hash / noise1 / mulberry32 (never Math.random in a render)
 *   lipsync    viseme mouth shapes + blinks for 2D characters (tools/lipsync.py)
 *
 * Import from a project with the same relative path as lib/components:
 *   import { EASE, springAt, beatGrid } from '../../../../lib/motion';
 */
export * from './easing';
export * from './spring';
export * from './keyframes';
export * from './beat';
export * from './secondary';
export * from './noise';
export * from './lipsync';
export * from './tokens';
export { MotionProvider, useMotion } from './MotionProvider';
export type { Motion } from './MotionProvider';
