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
| `mix.json` | music + SFX cue sheet for `tools/audio_mix.py` (film seconds, on the cuts) |
| `build.sh` | music -> beat map -> silent render -> mix + mux -> render_qa -> project record |

Scene durations are seconds. A transition overlaps the two scenes around it, so
`total = sum(scenes) - sum(transitions)`. With `snapCutsToBeats: true` every transition
midpoint moves onto the nearest beat (`src/timeline.ts`).

`film.durationSeconds` pins the total length: snapping cuts to a *measured* tempo (120.1 BPM
instead of 120) can move the end by a frame, and the last scene absorbs it instead.

A `\n` in a headline forces the line break: set the rag yourself rather than leaving an orphan.

## Commands

```bash
./build.sh                # the whole film, half size: out/previews/<name>-preview-vN.mp4 + QA
./build.sh final          # full size: out/final/<name>-vN.mp4 + QA (refused while approval is open)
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

**Deliver with the mix muxed on, not with Remotion's own audio.** Remotion 4.0.529 writes its AAC
track 2048 samples (42.7 ms, more than a frame at 30 fps) late: the encoder's priming is not
trimmed. Measured with the same WAV/M4A as input; `render_qa --audio-ref` reports it as an A/V
offset. `build.sh` therefore renders `--muted` and runs
`audio_mix.py mix.json --out public/audio/mix.m4a --mux silent.mp4 --mux-out final.mp4`, which
stream-copies the AAC mix (a second AAC pass would also lift the true peak past -1 dBTP).
`npm run render` is still fine for a look in a player.

The default `mix.json` matches the default film: cuts at 3.0 / 6.0 / 9.0 s, end 11.8 s. Change
scenes and the cuts move: move the cues with them.

## Review loop (mandatory for anything delivered)

Render a draft -> `uv run tools/render_qa.py out/preview.mp4` -> open the contact sheet and
evidence frames -> fix -> render again. QA findings are heuristics: inspect the frames
before believing or dismissing them.
