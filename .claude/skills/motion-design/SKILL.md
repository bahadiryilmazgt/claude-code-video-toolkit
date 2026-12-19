---
name: motion-design
description: Professional motion design for every engine in the toolkit (Remotion, seek(t) HTML/Canvas, moviepy) — motion rules, the shared design tokens, beat-synced timing, SFX placement, motion blur and the mandatory render → inspect → fix loop with tools/render_qa.py. Use EVERY time you build or edit an animated video, intro/outro, logo sting, Reel/Short/TikTok, promo or launch film, kinetic typography, data/counter animation, music-synced or beat-synced edit, 2D character animation, a loop, or when a video "looks generic/amateur/AI-made". Read it before writing animation code in any engine.
---

# Motion design (unified)

Code quality is not the bottleneck: **motion craft is**. Untrained generation gives linear
easing, opacity-only fades, everything entering at once, flat backgrounds, no texture, no
sound — the "generic AI video" look. This skill and the shared libraries exist to prevent it.

It merges two source skills (claude-remotion-skill's `remotion-motion-graphics` and
claude-motion-design's `motion-design`; attribution in `docs/unified/SOURCE_ATTRIBUTION.md`)
into the toolkit's own libraries, so nothing here depends on those repositories.

## 0. Pick the engine (do not ask the user to choose tools)

```bash
uv run tools/engine_select.py "15 sn Instagram reels, müziğe senkron ürün reklamı" --check
uv run tools/project.py new my-reel --brief "<the user's words>" [--brand <name>] [--approval]
```

| Engine | Template | Best for |
|---|---|---|
| **remotion** | `motion-graphics` (9:16 + 16:9), `product-demo`, `sprint-review-v2` | typography, UI, data, branded explainers, anything component- or config-driven, long form |
| **html** (seek(t) + Playwright) | `html-motion` | music-driven loops, canvas/particles/generative, WebGL, subframe motion blur, exact frame-locked remakes |
| **moviepy** | `concept-explainer-short` | narrated stills/b-roll shorts, text over AI clips |
| **ffmpeg** | — (`cutdown.py`, `redub.py`) | editing existing footage, reframing, captions |

AI generators (ltx2, flux2, ideogram4, soulx) are asset sources for any engine, never an engine.

## 1. Non-negotiable rules (every engine)

1. **Easing.** Entrances decelerate (`out`), exits accelerate (`in`), moves ease both ends
   (`inOut`). **Linear only for physically constant velocity** (marquee, gear, conveyor, timer
   that represents clock time). Every Remotion `interpolate` is clamped on both sides.
2. **Springs.** Premium motion keeps damping ratio **ζ ≥ 0.72** (tokens `snappy`, `ui`, `smooth`,
   `container`, `heavy`). `playful` (ζ ≈ 0.5) is for mascots and toy-like accents only.
   Never a cartoon bounce on type or UI.
3. **Entrances move 2–3 properties** (opacity + translate + scale/blur). A lone fade is not an entrance.
4. **Stagger** groups (token `stagger.word` 0.10 s, `item` 0.14 s, `block` 0.20 s). One *focus*
   moves at a time; a staggered group counts as one focus.
5. **Exits exist and are faster** than entrances (`duration.exit` 0.35 s vs `entrance` 0.65 s).
   The next shot enters already moving in the exit's direction.
6. **Five-layer stack:** background (never a flat solid) → assets → graphics/type → colour grade →
   grain + vignette (`<LayerStack>` in Remotion; separate canvases in HTML).
7. **Holds are a design tool** — fast move → stillness → next move — but **no frozen frame except
   the final hold**: a held subject keeps micro motion alive (`<Breathe>`, drift, grain).
8. **One hero colour per frame**, glow only on the hero element. One accent colour per film.
9. **Time in seconds, tokens for everything**: easing, springs, durations, stagger, distances and
   safe areas come from `lib/motion/tokens.json` (+ brand `motion` overrides). Never inline a
   hex or a bezier in a scene; never a magic frame number.
10. **Determinism**: no `Math.random`, `Date`, timers or CSS animations in a render. Seeded
    `mulberry32` / `hash`; closed-form physics; per-frame noise keyed to the frame.
11. **Safe areas** from the format token (Reels/Shorts/TikTok UI covers the bottom and right).
    Text never touches the frame edge; nothing critical under platform chrome.
12. **Truth on screen**: every number has a source (or is labelled "Example data"/"Illustration");
    no invented product features; captions and post copy describe what really happened.
13. **Sound is half the video**: never deliver silent unless asked. Cuts on beats, the music drop
    on the key visual moment, SFX placed by their measured peak, master −14 LUFS / −1 dBTP.
14. **No emoji as icons** (they ignore the palette); draw glyphs in SVG/CSS with theme colours.
    Brand font on every hero; never a default system font for hero text.
15. **Render, look, fix, re-render.** Never deliver an uninspected render (section 3).

Particles and 3D flips are allowed only when motivated (a burst on a hit, a reveal), never as
ambient decoration in a premium/brand film.

## 2. The toolkit map

| Need | Remotion (`lib/…`) | HTML (`window.Motion`) | Tool |
|---|---|---|---|
| tokens / brand overrides | `MotionProvider`, `useMotion`, `createMotionTokens` | `Motion.TOKENS` (injected) | `lib/motion/tokens.json` |
| easing, springs | `EASE`, `ease`, `springAt`, `springTrack`, `settleTime` | `ease.*`, `spring`, `springTrack` | |
| keyframes, camera, punches | `track`, `poseTrack`, `cameraTrack` (log zoom), `punch` | `track`, `camera`, `punch` | |
| beats | `beatGrid`, `fromBeatMap` | `beatGrid` / `FILM.beats`, `beats.pulse` | `tools/beat_map.py` |
| entrances, exits, idle | `Entrance`, `Exit`, `Stagger`, `Breathe` | `stagger`, `spring` | |
| type | `WordReveal` (rise/mask/blur, hero word, `\n` breaks), `Counter` | `words()` | |
| backgrounds, texture | `MeshGradient`, `ColorGrade`, `FilmGrain`, `Vignette`, `LayerStack` | canvases | |
| stills, depth | `KenBurns`, `ParallaxCamera` / `ParallaxLayer` | `camera` | |
| transitions | `colorFlood`, `whipPan`, glitch, lightLeak, zoomBlur, … | `floodRadius` | |
| characters | `mouthAt`, `VISEMES`, `makeBlinker`, `makeSpringResponse`, `makeFollower` | | `tools/lipsync.py` |
| sound | `<Audio>` of the mix | `FILM.audio` | `sfx_synth.py`, `audio_mix.py` |
| voice | | | `edge_voice.py` (free), `voiceover.py` (ElevenLabs/Qwen3/60db) |
| render | `npx remotion render` | | `tools/html_render.mjs` (probe/draft/render) |
| QA | | | `tools/render_qa.py`, `tools/qc.py --visual` |
| project state | | | `tools/project.py` |

## 3. The review loop (mandatory for anything delivered)

1. **Probe** before the full render: Remotion `npx remotion still … --frame N` at the hook, every
   transition and the payoff; HTML `node tools/html_render.mjs probe film.html --count 12`
   (or `beats`: one frame per beat). **Open the images and look.**
2. **Draft** (half-res, no blur): judge rhythm and timing, not sharpness.
3. **QA**: `uv run tools/render_qa.py out/draft.mp4 [--audio-ref mix.m4a] [--loop] [--cuts …]`.
   Open `qa/<name>/contact_sheet.png` and every `evidence_f*.png`. Findings are heuristics:
   confirm each one on the frames before fixing or dismissing it.
4. **Critique** (harsh motion director, not proud author): score 1–10 hook in 2 s · readability at
   phone width · motion quality · variety (new element every 2–4 s) · composition · brand/data
   accuracy · sound sync. Write the 3 worst problems with timestamps; fix; re-score until every
   score is ≥ 8. For big pieces, run the critique as a separate read-only sub-agent (judge ≠ builder).
5. **Final** render → QA again (0 errors) → record it: `uv run tools/project.py record <p> <file> --kind final --qa <report.json>`.

If the user asked for a preview approval gate, stop after step 4 with the draft and its
contact sheet; render the final only after `project.py approve`.

## 4. Short path for simple tasks

A 5-second sting, one caption fix, a re-time: skip the storyboard and the critique sub-agent,
but never skip a probe of the changed frames and a `render_qa.py` pass on the output.

## Reference files (read the one you need)

- `references/motion-patterns.md` — patterns with the lib components (Remotion + HTML), transitions, camera, counters, Ken Burns, captions over footage
- `references/design-rules.md` — palettes, typography, scene architecture, pacing, anti-generic rules, pre-delivery checklist
- `references/html-engine.md` — seek(t) films: determinism, renderer modes, subframes/shutter/cuts, WebGL, seeking third-party libs, preview HUD, poster frame
- `references/audio-sync.md` — beat maps and drops, SFX by peak, mixing and mastering, voice options (free/paid) and the house ElevenLabs rules, lip sync
- `references/qa-and-critique.md` — what each render_qa check means, its limits, ffmpeg critique sheets
- `references/character-animation.md` — 2D character rigs: central timeline, pose tracks, visemes, blinks, follow-through, camera
- `docs/unified/UNIFIED_VIDEO_WORKFLOW.md` — the 18-step production pipeline and project layout
