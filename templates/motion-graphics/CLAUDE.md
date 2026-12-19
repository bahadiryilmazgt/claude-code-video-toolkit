# Motion Graphics Template

Token-driven Remotion motion graphics, **9:16 first** (Reels / Shorts / TikTok) with a 16:9
composition from the same config. Use it for social ads, kinetic typography, stat/explainer
shorts and anything where the motion *is* the content. Long, narrated, footage-heavy pieces
belong in `product-demo` / `sprint-review-v2`.

Read `.claude/skills/motion-design/SKILL.md` before changing scenes: it holds the motion
rules (easing, springs, stagger, one hero colour, five-layer stack, safe areas) this
template follows.

## Edit

| File | What |
|------|------|
| `src/config/film.ts` | format, scenes, transitions, audio, beat |
| `src/config/brand.ts` | colours, fonts, type scale (generated from `brands/<name>/brand.json`) |
| `src/config/brand-motion.json` | motion token overrides (same shape as `lib/motion/tokens.json`) |
| `src/scenes/*.tsx` | the four scene types: `hook`, `stat`, `list`, `cta` |

Scene durations are seconds. A transition overlaps the two scenes around it, so
`total = sum(scenes) - sum(transitions)`. With `snapCutsToBeats: true` every transition
midpoint moves onto the nearest beat (`src/timeline.ts`).

A `\n` in a headline forces the line break: set the rag yourself rather than leaving an orphan.

## Commands

```bash
npm run studio            # preview
npm run render            # 1080x1920 -> out/motion-graphics.mp4
npm run render:landscape  # 1920x1080
npm run render:preview    # half-res draft
npm run still             # one frame (frame 45) for a quick look
npm run typecheck
```

## Music and beats

```bash
# from the toolkit root
uv run tools/beat_map.py song.mp3 --drop-at 3.0 --out projects/<p>/src/config/beatmap.json --md BEATMAP.md
uv run tools/audio_mix.py projects/<p>/mix.json --out projects/<p>/public/audio/mix.m4a
```

Then in `film.ts`: `import beatmap from './beatmap.json'` and `beat: { map: beatmap }`.
`film.audio.music` is skipped while the file does not exist, so the film renders silent
until the mix is made.

## Review loop (mandatory for anything delivered)

Render a draft -> `uv run tools/render_qa.py out/preview.mp4` -> open the contact sheet and
evidence frames -> fix -> render again. QA findings are heuristics: inspect the frames
before believing or dismissing them.
