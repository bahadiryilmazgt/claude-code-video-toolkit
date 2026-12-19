# Motion patterns — with the toolkit's libraries

Import paths are from a project's `src/<folder>/` file (`templates/<t>/src/scenes/X.tsx` and
`projects/<p>/src/scenes/X.tsx` sit at the same depth). From `src/` itself use `../../../lib/…`.

```tsx
import { Entrance, Exit, Stagger, Breathe, WordReveal, Counter, KenBurns, LayerStack,
         MeshGradient, ColorGrade, ParallaxCamera, ParallaxLayer, Spark } from '../../../../lib/components';
import { useMotion, springAt, track, cameraTrack, punch, beatGrid, fromBeatMap, safeAreaFor,
         makeSpringResponse, mulberry32 } from '../../../../lib/motion';
import { colorFlood, whipPan, lightLeak, zoomBlur } from '../../../../lib/transitions';
```

HTML films use the same ideas through `window.Motion` (see `html-engine.md`).

## 1. Premium entrance (the workhorse)

```tsx
<Entrance delaySec={0.2} spring="smooth" rise={40} fromScale={0.94} blur={6}>
  <Card />
</Entrance>
```
Opacity + rise + scale (+ optional de-blur) on one token spring. For a controlled slide on a
bezier instead of a spring:
```tsx
const m = useMotion();
const x = interpolate(frame, [0, m.frames(0.8, fps)], [60, 0], {
  easing: m.easing('out'), extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
```

## 2. Stagger

```tsx
<Stagger startSec={0.45} stepSec={m.tokens.stagger.item} entrance={{ slide: 60, rise: 0, spring: 'smooth' }}
         style={{ display: 'flex', flexDirection: 'column', gap: 36 }}>
  {items.map((it) => <Row key={it} label={it} />)}
</Stagger>
```
Words 0.10 s, list items 0.14 s, big blocks 0.20 s. **Gaps in px**, never em: em resolves
against the parent's font size (often 16 px) and collapses next to big type.

## 3. Kinetic type

```tsx
<WordReveal text={'Every frame\nearns its place'} mode="mask" hero="earns" startSec={0.25}
            style={{ fontSize: 140, fontWeight: 800, lineHeight: 1.02, letterSpacing: -3 }} />
```
- `mask`: words rise out of an overflow-hidden slot with a small rotation (premium headline).
- `rise`: spring up + fade (default). `blur`: de-blur + fade (editorial captions).
- `hero` word gets the hero colour + glow (one per frame). `\n` sets the line break: control
  the rag instead of leaving a one-word orphan.
- `exitSec` reverses the stagger, faster than the entrance.

## 4. Numbers

```tsx
<Counter to={87} suffix="%" startSec={0.35} durationSec={1.4} easing="out" />
```
Tabular figures (no jitter). Drive anything that belongs to the number (a bar, a ring) with the
**same** interpolate so they land together. Integer counters tick sparsely at the end of an
ease-out: `render_qa` reports that as *stepped motion* / *instant change*, not a defect.

## 5. Background, grade, texture: the five-layer stack

```tsx
<LayerStack background={<MeshGradient dotGrid={0} />} assets={<KenBurns src="images/hero.jpg" />}
            grade={{ tint: theme.colors.primary }} texture={{ grain: 0.05, vignette: 0.22 }}>
  {graphics}
</LayerStack>
```
Put the stack **outside** a `TransitionSeries` and keep scenes transparent: the background runs
on global time (never restarts at a cut) and grain/grade cover transitions too. This is how
`templates/motion-graphics` is built.

## 6. Stills: Ken Burns

Every still moves: slow scale 1 → 1.08 + a small pan on `inOut`, over the whole shot. Never two
stills in a row panning the same direction.

## 7. Idle micro motion

`<Breathe>` (scale ±1.5 %, period 4.6 s; float ±3 px) on anything on screen longer than ~2 s, a
slow `MeshGradient` drift, grain. A held scene is still *alive*; only the final hold may freeze.

## 8. Camera and depth

```tsx
<ParallaxCamera keys={[{ f: 0, zoom: 1, x: 0, y: 0 }, { f: 90, zoom: 1.12, x: -40, y: 0, ease: 'inOut' }]}>
  <ParallaxLayer depth={0.3}><Sky /></ParallaxLayer>
  <ParallaxLayer depth={1}><Subject /></ParallaxLayer>
  <ParallaxLayer depth={1.3}><Foreground /></ParallaxLayer>
</ParallaxCamera>
```
`cameraTrack` interpolates **zoom in log space** (constant perceived speed). Never zoom in and
out back to back. Beat punches: `punch(frame, beatFrames, 0.012, 6)` per beat, ~0.03 per bar
after the drop; punches have a 1.5-frame ease-out attack (a zero attack jumps in one frame and
reads as a glitch).

## 9. Exits

`<Exit at={durationInFrames}>…</Exit>` on a scene wrapper: `in` curve, `duration.exit`, rises
42 px. Last scene: no exit; it holds for the poster/loop.

## 10. Transitions

```tsx
<TransitionSeries.Transition presentation={colorFlood({ color: theme.colors.primary, from: { x: 0.5, y: 0.85 } })}
                             timing={linearTiming({ durationInFrames: 18 })} />
<TransitionSeries.Transition presentation={whipPan({ direction: 'left' })} timing={linearTiming({ durationInFrames: 12 })} />
```
- **colorFlood**: the hero colour grows from the source object until it clears the farthest
  corner, rests a beat, contracts into the target. Put the drop on its cover frame.
  `linearTiming` is right here: the presentation applies its own easing.
- **whipPan**: content travels on `inOut` with a directional blur that follows the speed.
- Existing set: `glitch`, `rgbSplit`, `zoomBlur`, `lightLeak`, `clockWipe`, `pixelate`,
  `checkerboard`; official `fade`, `slide`, `wipe`, `flip` from `@remotion/transitions/*`.
- Cut seams: cut at peak velocity, keep direction and speed across the cut, the incoming shot
  already moving the same way.
- Beat-lock cuts: `templates/motion-graphics/src/timeline.ts` moves every transition midpoint
  onto the nearest beat (`snapCutsToBeats`).

## 11. Motion blur

- Remotion: `npm i @remotion/motion-blur@<same version>` → `<Trail layers={4} lagInFrames={0.4}>`
  or `<CameraMotionBlur>` on the 1–3 slam moves only. Never blur text meant to be read.
- HTML: real shutter blur from subframes (`html_render.mjs render --subframes 6 --shutter 0.5`).
  This is the main reason to pick the HTML engine for fast, particle-heavy pieces.

## 12. Audio in Remotion

```tsx
{getStaticFiles().some((f) => f.name === 'audio/mix.m4a') && <Audio src={staticFile('audio/mix.m4a')} />}
```
Mix outside Remotion with `tools/audio_mix.py` (drop alignment, SFX by peak, ducking, mastering)
and play one file. Place visual hits from the same cue sheet times, so sound and picture share
one source of truth.

**Deliver muted + muxed.** Remotion 4.0.529 writes its AAC track 2048 samples (42.7 ms, more
than a frame at 30 fps) late: the encoder's priming is not trimmed. Measured with the same mix as
WAV and as M4A input; `render_qa --audio-ref` reports it as an A/V offset error. For delivery,
render with `--muted` and put the mix on with
`audio_mix.py mix.json --out mix.m4a --mux silent.mp4 --mux-out final.mp4` (the AAC mix is
stream-copied: sample-aligned, and no second lossy pass lifts the true peak). The
`motion-graphics` template's `build.sh` does exactly this. The `<Audio>` above stays for Studio.

**Beat-snapped length.** Cuts snapped to a *measured* tempo (120.1 BPM, not 120) can move the
film's end by a frame. `film.durationSeconds` pins the total; the last scene absorbs the drift.

## 13. Captions over footage

`tools/captions.py` writes `<audio>.captions.json` (word timings aligned to the script) and
`<Captions>` renders it (karaoke highlight in the theme primary). Free voices from
`tools/edge_voice.py` write the same `captions.json` directly from the TTS word boundaries.
Rules: 1–3 words pop or 3–7 karaoke, ≥ 0.7 s on screen, ≤ 17 chars/s, a word lights on its
start frame (never before), inside the safe area.

## 14. Spark / logo burst

`<Spark size={300} delaySec={0.55} rays={14} color={accent} />`: staggered rays, bouncy
container (the one sanctioned `playful` spring), smooth rotation from −120°, glow on the hero
colour. Keep it behind type, never over it.

## 15. Shared elements and morphs

For every hand-off let one element carry the eye across the cut (the button becomes the page,
the bubble carries its words into the flood). Text that swaps inside a morphing shape gets its
own mask; crossfade only the fill, never scale a blurry copy of sharp text.
