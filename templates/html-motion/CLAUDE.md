# HTML Motion Template

A deterministic **seek(t)** HTML/Canvas film rendered by Playwright (`tools/html_render.mjs`),
with subframe motion blur. Pick it over Remotion when the piece is music-driven, particle- or
canvas-heavy, generative, a seamless loop, or needs WebGL — anything where you want to draw
pixels per frame rather than lay out React components.

Read `.claude/skills/motion-design/SKILL.md` (and `references/html-engine.md`) first.

## The one rule

`render(t)` is a **pure function of time**. No `setTimeout`, `requestAnimationFrame` loops,
`Date`, `Math.random`, CSS animations or transitions. Randomness comes from
`Motion.mulberry32(seed)` / `Motion.hash(n)`; physics are closed-form (`Motion.spring`,
exact drag solutions). Per-frame noise (grain) is keyed to `frame`, not `t`, so motion-blur
subframes agree. The renderer pauses any CSS animation it finds and reports it.

## Files

| File | What |
|------|------|
| `film.html` | the film: `Motion.film({ width, height, fps, duration, cuts, audio, beats, poster, setup, render })` |
| `mix.json` | audio cue sheet for `tools/audio_mix.py` (music aligned on its drop, SFX by peak) |
| `build.sh` | music -> beat map -> mix -> draft -> final -> QA, in one go |
| `brand.json` | optional, colours/fonts (`tools/project.py new --brand` copies it here) |
| `beatmap.json` | optional, `tools/beat_map.py` output; without it the film uses a fixed 120 BPM grid |

## Commands (toolkit root)

```bash
node tools/html_render.mjs serve  projects/<p>/film.html          # live preview (Space, arrows, ?t=)
node tools/html_render.mjs probe  projects/<p>/film.html --count 12 # contact sheet of exact instants
node tools/html_render.mjs draft  projects/<p>/film.html           # half-res, no blur, fast
node tools/html_render.mjs render projects/<p>/film.html           # 6 subframes, 180° shutter
uv run tools/render_qa.py projects/<p>/out/film.mp4 --audio-ref projects/<p>/audio/mix.m4a
projects/<p>/build.sh                                               # everything above
```

Outputs are versioned (`film.v2.mp4` …) unless `--overwrite`; each render writes
`<out>.render.json` (settings, timings, Chromium version, toolkit commit, QA hints) and a
poster PNG at `FILM.poster` seconds.

## Music sync

- Cuts and hits go on beats: `beats.beatTime(n)`, `beats.snap(t)`, `beats.pulse(t)`.
- The drop comes from `beatmap.json` (`alignment.dropInFilm`), measured by band energy —
  never assume an auto grid's bar 1 is the drop.
- Declare hard cuts in `cuts: [...]` so subframes never blend across them.
- Declare deliberate one-frame jumps (beat punches, impact shakes) in `hits: [...]`: render_qa
  reports them as hits instead of animation pops (a draft has no motion blur to soften them).
- `mix.json` places each SFX by its measured peak (`hit`), risers by their end.
