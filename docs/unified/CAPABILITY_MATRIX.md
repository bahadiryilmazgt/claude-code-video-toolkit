# Capability matrix

Three systems were compared: the toolkit (**T**, this repository at `da3f474`, before the
integration), **A** = claude-remotion-skill (all branches) and **B** = claude-motion-design (all
branches). Commit hashes are in `SOURCE_ATTRIBUTION.md`.

**Before** classifies the capability as the toolkit had it before the integration:

- *Available*: T already had it.
- *Missing*: only A and/or B had it.
- *Partial*: T had part of it.
- *Duplicate*: T and a source both had it, with no clear winner.
- *Superior elsewhere*: a source did it better.
- *Incompatible*, *Unnecessary*, *Needs adaptation*: as named.

**Now** is the state on branch `claude/great-carson-3thimt`:

- *Integrated + tested*: a functional test exercised it (A–E = the tests in `TEST_RESULTS.md`).
- *Integrated, not separately tested*: present, but only covered by the type-check and by
  documentation review.
- *Kept (T)*: the toolkit's version stays.
- *Excluded*: left out on purpose, with the reason.
- *Future*: not migrated yet.

## Motion intelligence and design system

| Capability | Where it was | Before | Now | Lives in | Evidence |
|---|---|---|---|---|---|
| Motion rules: multi-property entrances, exits faster than entrances, ζ ≥ 0.72 springs, token stagger, one hero colour, live holds, secondary motion | A SKILL.md, B SKILL.md | Partial (T `remotion` skill: API only) | Integrated + tested | `.claude/skills/motion-design/SKILL.md`, `references/motion-patterns.md` | A, B (applied); E (discovered) |
| Design rules: hierarchy, typography, safe areas, colour, critique rubric | A design-rules.md, B SKILL.md | Missing | Integrated + tested | `references/design-rules.md`, `qa-and-critique.md` | E (discovered); used for the visual reviews of A/B |
| Conflicting rules between the two skills (spring stiffness, linear motion, stagger) | A vs B | — | Resolved in one skill | `SKILL.md` | review |
| Central tokens: easing, springs, durations, stagger, grade/grain, formats + safe areas, max lengths | A theme.ts (Remotion only), B constants in each film | Partial (T `lib/theme`: colours/fonts) | Integrated + tested | `lib/motion/tokens.json` (one file, read by Remotion, the HTML runtime and render_qa) | A (Remotion), B (HTML), C (render_qa formats) |
| Brand-specific motion overrides | — | Missing | Integrated + tested | `brand.json` `motion` block → `brand-motion.json` (deep merge) | A (overrides applied, type-checked) |
| Easing curves (cubic-bezier tokens, linear only for constant velocity) | A, B | Partial | Integrated + tested | `lib/motion/easing.ts`, `motion.js` | A, B |
| Closed-form springs (frame-rate independent, seekable) | B `step(tau,f,z)` | Superior elsewhere (T used Remotion `spring()` per use) | Integrated + tested | `lib/motion/spring.ts`, `motion.js` | B (deterministic seeks) |
| Keyframe tracks, deterministic noise, secondary motion (breathing, overshoot) | A pilot `animation/*`, B `kf()`/`rand()` | Missing | Integrated, not separately tested | `lib/motion/keyframes.ts`, `noise.ts`, `secondary.ts` | D (type-check) |
| Beat grid, beat→frame, beat-snapped cuts | B rules, A `B(beats)` | Missing | Integrated + tested | `lib/motion/beat.ts`, `templates/motion-graphics/src/timeline.ts` | A (cuts on beats, pinned length) |

## Reusable Remotion components and transitions

| Capability | Where it was | Before | Now | Lives in | Evidence |
|---|---|---|---|---|---|
| Animated background | T `AnimatedBackground`, A mesh, B drifting blobs | Duplicate | Kept (T) + new token-driven `MeshGradient` | `lib/components/MeshGradient.tsx` | A; D (T's version pixel-identical) |
| Colour grade | A | Missing | Integrated + tested | `ColorGrade.tsx` | A |
| Film grain, vignette | T `FilmGrain`, `Vignette`; A copies | Duplicate | Kept (T); A's copies not imported | `lib/components` | A, D |
| Five-layer stack (background → assets → graphics → grade → grain + vignette) | A rule 5 | Missing | Integrated + tested | `LayerStack.tsx` | A |
| Ken Burns | A §8; T only in moviepy (`concept-explainer-short`) | Partial | Integrated, not separately tested | `KenBurns.tsx` | D (type-check) |
| Word-by-word masked text reveal | A `WordReveal`, B masked rise | Missing | Integrated + tested | `WordReveal.tsx` | A |
| Animated counter | A §9; T stats cards inside product-demo | Partial | Integrated + tested | `Counter.tsx` | A; C (counter false-positive control) |
| Staggered lists, premium entrances, exits, idle breathing | A `Entrance`, `SceneExit` | Partial (T `SlideTransition`) | Integrated + tested | `Entrance.tsx` (`Entrance`, `Exit`, `Stagger`, `Breathe`) | A |
| Parallax layers / multi-plane camera | A §13, pilot camera; B log-space camera | Missing | Integrated, not separately tested | `Parallax.tsx` | D (type-check) |
| Micro-interactions (spark / burst) | A §10 | Missing | Integrated, not separately tested | `Spark.tsx` | D (type-check) |
| Colour flood transition | B flood rule | Missing | Integrated + tested | `lib/transitions` `colorFlood` | A |
| Whip pan transition | A §14 | Missing | Integrated + tested | `lib/transitions` `whipPan` | A |
| Existing transitions (glitch, light leak, zoom blur, RGB split, …) | T | Available | Kept (T) | `lib/transitions` | D (render-baseline identical) |
| Shared-element transitions / morphs | A §15 pattern, B films | Missing | Integrated as a documented pattern (no component) | `motion-patterns.md` §15 | review |
| Scene compositions (hook, stat, list, CTA) for any aspect | A examples | Missing | Integrated + tested | `templates/motion-graphics` | A, D, E |

## Rendering

| Capability | Where it was | Before | Now | Lives in | Evidence |
|---|---|---|---|---|---|
| Remotion rendering | T | Available | Kept (T) | templates | D (stills pixel-identical), A, E |
| seek(t) HTML/Canvas runtime: pure function of time, closed-form springs, log-space camera, masked words, particles with exact drag, colour flood, frame-keyed grain | B film engines + `remake/core.js` | Missing | Integrated + tested | `lib/html-engine/motion.js` | B |
| Playwright renderer: draft / probe / frames / beats / final | B `render_template.py`, cpl-reel `render.mjs` | Missing (Needs adaptation: B in Python, ported to Node, reusing the toolkit's Playwright) | Integrated + tested | `tools/html_render.mjs` | B, D, E |
| Subframe motion blur, shutter angle, hard-cut protection, static-frame skip | B | Missing | Integrated + tested | `html_render.mjs --subframes --shutter --cuts` | B (blur measured: edge 1→8 px horizontal, 1→2.5 px vertical) |
| Frame-accurate deterministic seeking, byte-identical across workers | B §9c | Missing | Integrated + tested | `html_render.mjs` | B (4/4 out-of-order seeks; 1 vs 4 workers byte-identical) |
| Colour management (BT.709 tags, TV range, yuv420p, faststart) | B | Partial (T: Remotion defaults) | Integrated + tested | `html_render.mjs`, motion-graphics template | A, B (render_qa spec checks) |
| Render manifest (settings, cuts, captures, timings, page errors, QA hints) | B | Missing | Integrated + tested | `<video>.render.json` | B |
| moviepy engine | T | Available | Kept (T) | `templates/concept-explainer-short` | not changed |
| ffmpeg cut-downs | T | Available | Kept (T) | `tools/cutdown.py` | D (--help) |
| AI video generation (LTX-2, SadTalker, SoulX, FLUX, Ideogram, …) | T | Available | Kept (T) | `tools/*` | D (--help; no paid calls) |
| Remotion AAC delivered 42.7 ms late | discovered in Test A | — | Fixed in the workflow: muted render + stream-copy mux | `audio_mix.py --mux`, `templates/motion-graphics/build.sh` | A, E (A/V 0 ms) |

## Audio, rhythm and voice

| Capability | Where it was | Before | Now | Lives in | Evidence |
|---|---|---|---|---|---|
| BPM, beats, downbeats, drop detection | B `analyze_song.py` | Missing | Integrated + tested | `tools/beat_map.py` | A, B (vs ground truth: BPM error 0.12, beat recall 1.0, drop error 0 ms) |
| Drop alignment (song drop on a film time) | B | Missing | Integrated + tested | `beat_map.py --drop-at`, `audio_mix.py alignDrop` | A, B |
| SFX placed by measured peak (risers by their end) | B `audio_template.py` | Missing | Integrated + tested | `tools/audio_mix.py` | B (10 cues, 0 ms by cross-correlation) |
| Procedural SFX kit and placeholder music | A gen-sfx/gen-track (Node), pilot `build_audio.py`, B recipe | Missing | Integrated + tested | `tools/sfx_synth.py` | A, B, C, E |
| Mixing, ducking, mastering to −14 LUFS / −1 dBTP | B; T `qc.py` measured + fixed loudness only | Partial | Integrated + tested | `audio_mix.py` (4× oversampled limiter, verified on the encoded file) | A (−14.1), B (−14.2), E |
| Loudness check / fix of renders | T `qc.py` | Available | Kept (T) + merged into `qc.py --visual` | `tools/qc.py` | D (same findings as before) |
| Lip sync (Rhubarb visemes) | A pilot `lipsync.py`, `TalkingAnimation.ts` | Missing | Integrated + tested | `tools/lipsync.py`, `lib/motion/lipsync.ts` | synthetic line → visemes + envelope; D (type-check) |
| Free draft TTS (edge-tts) | A pilot `voices.py`, B `vo.py` | Missing | Integrated + tested | `tools/edge_voice.py` (`uv sync --extra edge`) | Turkish line, 2.54 s; D (--help) |
| ElevenLabs house rules (eleven_v4, the voice's stored settings, mp3_44100_128) | B `magical-feynman` CLAUDE.md + `tts_elevenlabs.py` | Partial (T `voiceover.py` always sent settings) | Integrated + tested offline | `voiceover.py --stored-settings`, `brands/house-tr/voice.json` | D (fake client: no `voice_settings` sent) — no paid call made |
| Speech intelligibility check of the final mix (faster-whisper) | A pilot `check_mix_intelligibility.py`, `check_voices.py` | Partial (T whisper captions) | Future | source branch `claude/bold-pascal-xna8hf` | — |
| SRT subtitle export from the timeline | A pilot `export-srt.ts` | Partial (T burned word captions) | Future | source branch `claude/bold-pascal-xna8hf` | — |
| Timeline → audio cue export | A pilot `export-cues.ts` | Needs adaptation | Replaced: `mix.json` cue sheet + render manifest cuts | `audio_mix.py` | A, B |

## Quality assurance and review

| Capability | Where it was | Before | Now | Lives in | Evidence |
|---|---|---|---|---|---|
| Black frames, single/two-frame flash, pop/discontinuity, freeze, duplicate frames, loop seam (position + velocity) | B `render_template.py`, SKILL §8-9 | Missing | Integrated + tested | `tools/render_qa.py` | C (9/9 defects, 9/9 clean) |
| Intentional cuts/flashes/holds treated as info | B | Missing | Integrated + tested | `--cuts/--flashes/--holds`, manifest `qaHints` | B (cut at the drop), C |
| Stepped counters and grain not flagged | new | — | Integrated + tested | `render_qa.py` (changed area, in-place, local tests) | A, C |
| Audio clipping, silence, loudness, true peak | B, T `qc.py` | Partial | Integrated + tested | `render_qa.py` | C (clipping fixture), A, B |
| A/V sync (cross-correlation against the mix), visual hits vs onsets | A `qc_final.py`, B | Missing | Integrated + tested | `render_qa.py --audio-ref` | A, B, E (0 ms) |
| Spec: resolution, fps, duration, frame count, codec, pix_fmt, colour tags, faststart, platform max length | A `qc_final.py`, B | Partial | Integrated + tested | `render_qa.py --format` | A, B, E |
| Missing assets | T `qc.py` (Remotion configs); B page errors | Partial | Integrated + tested | `qc.py` (Remotion), html_render manifest (HTML) | D (qc parity), B (no page errors) |
| Probe stills, contact sheets, evidence strips | A `check-stills.sh`, `make_previews.py`; B probes | Partial | Integrated + tested | `html_render.mjs probe`, `render_qa.py` contact sheet + evidence | A, B, E |
| Mandatory review loop (render → frames → inspect → fix → render) | A, B | Missing | Integrated | `CLAUDE.md`, `/video`, `motion-design/SKILL.md` | E (discovered); followed in A and B |

## Workflow, projects, discovery

| Capability | Where it was | Before | Now | Lives in | Evidence |
|---|---|---|---|---|---|
| One entry point | T `/video` | Available | Extended: brief → engine → template → pipeline | `.claude/commands/video.md` | E |
| Automatic engine selection from a description | — | Missing | Integrated + tested | `tools/engine_select.py` | E; 8 briefs during development |
| 18-step pipeline, short path, approval gate | B launch workflow, A pipeline doc | Missing | Integrated + tested | `/video`, `project.py approve`, `next-output` | E (gate refuses), development tests |
| Project folder: brief, script, storyboard, timeline, reproduce, versioned outputs, QA records, resume | T `project.json` (phase, scenes) | Partial | Integrated + tested | `tools/project.py` | A, B, E |
| End-to-end build script per template | B per-film render scripts | Missing for Remotion | Integrated + tested | `templates/html-motion/build.sh`, `templates/motion-graphics/build.sh` | E |
| Skill packaging (`.skill` zip, `build-skill.sh`) | A | Unnecessary | Excluded: the toolkit discovers `.claude/skills/` directly | — | — |

## Left out on purpose

| Capability | Where it was | Before | Now | Why |
|---|---|---|---|---|
| Frame-locked remake of a reference video (`remake/*`: analyse, stub, render compare, split screen) | B | Missing | Future (sources kept) | A specialised workflow around one reference film. The generic parts are covered: cut detection (`render_qa`), probe/compare stills (`html_render probe`). |
| 21st.dev MCP client (`mcp21_client.py`) | B | Incompatible | Excluded | Third-party keyed API for UI components; not video production. |
| Mixkit SFX search (`mixkit_sfx_search.py`) | B | Unnecessary | Excluded | Scrapes a third-party site, and asset licences need checking one by one. `sfx_synth.py` and ElevenLabs SFX cover the need. |
| SVG logo fetcher (`svgl_logos.py`), per-film `fetch_assets.py` | B | Unnecessary | Excluded | One-off asset downloads for specific films; trademark logos need case-by-case rights. |
| Character rigs Ada, Bip, Cloud (pilot `src/characters`, `environment`, `effects`) | A | Needs adaptation | Excluded | Episode-specific characters (IP of a historical project). The generic machinery (easing, keyframes, noise, secondary motion, lip sync, multi-plane camera) was generalised into `lib/motion` and `lib/components`. |
| Demo films of the source skill (FocusCat, SkillPromo, CodeEdit, SelfFix) | A `main` | Unnecessary | Excluded | Showcase content; their patterns are in `motion-patterns.md`. |
| Historical productions (FirstReplyWins, CplReel, kids-animation-pilot, CPL reel HTML, First Reply Wins HTML, howseen-launch) | A, B branches | — | Not copied | User projects, not toolkit code. Copying them into this repository needs explicit authorisation; see `MIGRATION_CHECKLIST.md`. |
