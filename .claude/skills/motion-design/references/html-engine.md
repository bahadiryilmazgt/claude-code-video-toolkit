# The seek(t) HTML engine

`lib/html-engine/motion.js` (browser runtime) + `tools/html_render.mjs` (Playwright + ffmpeg).
Start from `templates/html-motion/film.html`.

## Contract

```html
<div id="stage"></div>
<script src="/__toolkit/html-engine/motion.js"></script>
<script>
(async () => {
  const M = Motion;
  const [brand, beatmap] = await Promise.all([M.optional('brand.json'), M.optional('beatmap.json')]);
  M.film({
    width: 1080, height: 1920, fps: 30, duration: 8,
    cuts: [4.0],               // hard cuts: subframes never blend across them
    audio: 'audio/mix.m4a',    // muxed by the renderer when it exists (silent + warning when not)
    beats: beatmap || { bpm: 120, offset: 0 },
    poster: 7.5,               // thumbnail frame (seconds); default 0
    loop: false, holds: [], flashes: [],   // QA hints: declared loop, intentional holds/flashes
    async setup(stage, { beats }) { /* build DOM/canvas once, load images */ },
    render(t, stage, { beats, fps, frame }) { /* draw the frame at t seconds */ },
  });
})().catch((e) => { window.READY_ERROR = String(e.stack || e); });
</script>
```

- `render(t)` is a **pure function of time**. No timers, rAF loops, `Date`, `Math.random`, CSS
  animations or transitions, no state carried between frames. The renderer pauses any CSS
  animation it finds and reports it in the manifest.
- Randomness: `M.mulberry32(seed)` / `M.hash(n, seed)` / `M.noise1(x)`. Physics: closed form
  (`M.spring(t, preset)`, exact drag `v/k·(1−e^(−k·t))`); a value with many targets is
  `M.springTrack` (one spring per change, continuous in position and velocity).
- Per-frame noise (grain, flicker) is keyed to `frame`, not `t`, so the subframes of one frame agree.
- Optional files go through `M.optional(url)`: a missing file resolves to `null` without a 404 page error.
- Motion tokens (easing beziers, springs, formats/safe areas) are injected from
  `lib/motion/tokens.json`, the file Remotion reads: both engines move alike.
- Helpers: `ease.*` (`entrance`, `move`, `exit` = token curves, plus `outQuint`, `outExpo`,
  `outBack`, `smooth`…), `progress(t, a, b, ease)`, `track(t, keys)`, `camera(t, keys)` (log
  zoom), `punch(t, hits, amount, decay, attack)`, `stagger`, `words(text, t, {mode: 'mask'|'rise'|'blur', hero, stagger})`,
  `floodRadius(k, x, y, w, h)`, `beatGrid` (`beatTime`, `barTime`, `nearest`, `snap`, `phase`,
  `beatsIn`, `pulse(t, decay, attack)`).

## Commands (toolkit root)

| Command | What |
|---|---|
| `info film.html` | FILM metadata, beats, page errors, Chromium version |
| `serve film.html` | live preview with HUD: Space play/pause, ←/→ one frame, Shift+←/→ 1 s, Home, `?t=2.5` deep link; audio plays in sync |
| `probe film.html --at 0.5 1.8 3` / `--count 12` | exact stills + contact sheet: look before rendering |
| `beats film.html` | one still per beat: judge the rhythm |
| `frames film.html --from 0 --to 1` | PNG frames (frame-accurate) |
| `draft film.html` | 1 capture/frame, half size, CRF 23 veryfast: always before the final |
| `render film.html` | final: `--subframes 6 --shutter 0.5` motion blur, CRF 16 slow, BT.709 TV range, +faststart |

Common options: `--out`, `--workers N` (parallel Chromium pages; frames are byte-identical
across worker counts), `--scale`, `--webgl`, `--audio FILE|none`, `--cuts`, `--overwrite`,
`--keep` (keep captured frames), `--allow-page-errors`.

Outputs never overwrite (`film.v2.mp4`, …) unless `--overwrite`. Each render writes
`<out>.render.json`: settings, frame count verified against the expected count, timings,
Chromium version and flags, toolkit commit, page errors, warnings, and QA hints (cuts, holds,
flashes, loop) that `render_qa.py` reads automatically. Exit codes: 2 page errors, 3 frame
count mismatch.

## Motion blur

- Subframes are spread over `shutter × frame interval` (0.5 = 180° film shutter; 1.0 smears)
  and blended (ffmpeg `tmix`). 6–8 for fast moves; 4 shows ghosting.
- **Adaptive**: if a frame's first and last subframes are pixel-identical the frame is static
  and the rest are skipped (big saving on films with holds).
- **Never blur across a hard cut**: list cuts in `FILM.cuts`; subframes are clamped to the
  frame's side of the cut.
- Blur only what moves fast; text meant to be read stays sharp. Supersampling
  (`deviceScaleFactor 2`) is cheaper than tmix for razor-sharp static type.

## Determinism

Chromium runs with `--run-all-compositor-stages-before-draw --disable-threaded-animation
--disable-threaded-scrolling --disable-checker-imaging --font-render-hinting=none
--force-color-profile=srgb`. Every capture: `seek(t)` → 2 × `requestAnimationFrame` → screenshot.
Fonts (`document.fonts.ready`) and images (`decode()`) are awaited before `window.ready`.

## WebGL

`--webgl` launches SwiftShader/ANGLE flags (headless WebGL otherwise renders black). Slow but
deterministic. Use only when canvas 2D cannot do it.

## Third-party animation libraries

Only libraries that can be **seeked**:
- GSAP: `tl.pause(); tl.totalTime(t + 0.001, true); tl.totalTime(t, true)` (GSAP skips a redraw
  for the same time).
- WAAPI/CSS: `document.getAnimations().forEach(a => { a.pause(); a.currentTime = t * 1000 })`.
- Lottie: `anim.goToAndStop(t * 1000)`; anime.js: `autoplay: false` then `anim.seek(t * 1000)`;
  Theatre.js: `sheet.sequence.position = t`.
- Never real-time-only runtimes (Spline, Unicorn Studio, live framer-motion): frames drift.
- Video inside a film: pre-extract frames with ffmpeg (or all-intra re-encode, `-g 1`) rather
  than waiting on `seeked`.

## Long films

The renderer already splits frames across `--workers` pages. For very long pieces render
sections with `frames --from --to` or separate `--out` files per section and concatenate; re-render
only the seconds that changed.

## Gotchas
- An easing solved by bisection can return ~1e-9 at x = 0; the toolkit's curves return exact
  0/1 at the ends — keep that if you write your own (`if (e > 0)` guards fire early otherwise).
- `visibility: inherit` (not `visible`) on children of hidden parents; set `z-index` on every layer.
- Measure text with canvas `measureText` (not DOM rects) when a camera scale is applied.
- A logo revealed from a line: squash the real mark (scaleY 0.014 → 1) under a solid line for the
  first 12 %; never crossfade a drawn shape into the PNG (grey ghost).
- Poster: `FILM.poster` picks the frame written as `<out>.poster.png`; social platforms that
  ignore covers show frame 0, so design frame 0 too or overlay the poster on frame 0 with ffmpeg.
