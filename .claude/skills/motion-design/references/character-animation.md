# 2D character animation

Adapted from claude-remotion-skill's `kids-animation-pilot` production pipeline (a 3-minute
Remotion episode with a lip-synced vector character). Works in Remotion (React SVG) or in the
HTML engine (canvas/SVG) — the helpers are pure functions of the frame.

## Pipeline

1. **Character bible** — silhouette, proportions (head/body ratio), palette (3–5 colours +
   outline), expressions sheet, mouth chart A–H/X, walk/idle cycle notes. Draw the character as
   layered SVG parts (head, eyes, brows, mouth, torso, arms) so each can rotate around its own pivot.
2. **Script with timing** — every line gets an id; actions are events on a central timeline:
   `EV = { wave: 48, jump: 120, … }` (frames). Everything references `EV`, never literal frames.
3. **Voices** — free: `uv run tools/edge_voice.py --text "…" --voice tr-TR-EmelNeural --out vo/l01.mp3`
   (`--shift` for a child/creature voice). Paid voices only with approval (see audio-sync.md).
4. **Lip sync** — `uv run tools/lipsync.py --manifest lines.json --out src/generated/lipsync.json --fps 30`
   with `{"lines": [{"id": "l01", "file": "vo/l01.mp3", "text": "…"}]}`.
5. **Animate** — poses on the timeline, secondary motion, blinks, mouth.
6. **Camera** — parallax planes, log-space zoom.
7. **Sound** — VO placed at its line start, SFX by peak, music ducked under dialogue (`audio_mix.py`).
8. **Review loop** — stills at every `EV` key, contact sheet, render_qa (freeze checks catch dead holds).

## Building blocks (`lib/motion`, `lib/components`)

```tsx
import { poseTrack, stepTrack, cameraTrack, mouthAt, makeBlinker,
         makeSpringResponse, makeFollower, springAt, noise1 } from '../../../lib/motion';
import { ParallaxCamera, ParallaxLayer } from '../../../lib/components';
import lipsync from './generated/lipsync.json';

const pose = poseTrack([
  [0,        { armL: 0,   armR: 0,   lean: 0 }],
  [EV.wave,  { armL: -110, armR: 0,  lean: -4 }, 10, 'out'],   // [frame, pose, blendFrames = 6, ease?]
  [EV.wave + 40, { armL: 0, armR: 0, lean: 0 }, 0, 'inOut'],
], frame);

const blink = makeBlinker({ seed: 3, totalFrames, fps, forced: [EV.surprise] });   // 0..1 lid close
const speech = mouthAt(lipsync.l01, (frame - EV.l01) / fps);   // {speaking, shape:{open,width,round,teeth,tongue,bite}, env}
const ponytail = makeSpringResponse((f) => headX(f), { totalFrames, fps, freq: 1.6, damping: 0.35, gain: 0.9, max: 30 });
const pet = makeFollower((f) => heroPos(f), () => ({ freq: 1.2, damping: 0.6 }), { x: 0, y: 0 }, { totalFrames, fps });
```

- **poseTrack** blends whole poses (records of numbers) from each key over `blendFrames`, chaining
  from wherever the previous blend had got to; a pose holds until the next key.
  `stepTrack` / `stepAge` for discrete states (expression, prop) with the age since the change
  (drive a squash on change).
- **Secondary motion** (hair, ears, antennas, badges): `makeSpringResponse` reacts to the
  *acceleration* of a source; `makeFollower` chases a moving target with lag and overshoot.
  Both pre-simulate the whole timeline once and read from a cache, so they are deterministic
  and seekable out of order (Remotion renders frames in parallel).
- **Blinks**: natural 2.4–4.6 s intervals, fast close / slower open, plus forced blinks on
  expression changes. Never blink during a mouth-wide shout.
- **Mouth**: `mouthAt` blends visemes over 50 ms and leads the sound by half a frame (perceived
  sync is better). Envelope-only data opens the mouth with loudness (robot/screen mouths).
  Map `shape` to SVG: `open` → jaw/lip separation, `width` → mouth width, `round` → pucker,
  `teeth`/`tongue`/`bite` → layer opacity.
- **Idle life**: breathing (`1 + 0.012·sin`), a slow `noise1` sway, weight shifts every few
  seconds. A character that stops completely looks dead — render_qa flags it as a freeze.
- **Camera**: `ParallaxCamera` + `ParallaxLayer depth` (sky 0.3, hills 0.6, character 1,
  foreground 1.28). Zoom is interpolated in log space so it feels constant.

## Principles that matter most for characters
- Anticipation before every big action (a small opposite move 4–8 frames before).
- Squash on landing, stretch on take-off (preserve volume: `scaleX = 1 / scaleY`).
- Overlapping action: head leads, body follows 2–3 frames later, hair/ears last.
- Arcs, not straight lines, for limbs and jumps.
- Stagger parts: never move every part on the same frame.
- Hold strong poses long enough to read (≥ 8 frames), keep micro-motion during holds.
- Expressions change on the word that motivates them, with a forced blink.
- Kids' content: slower pacing (≤ 130 wpm), larger shapes, high contrast, no flashing
  (no more than 3 flashes per second anywhere; photosensitivity).
