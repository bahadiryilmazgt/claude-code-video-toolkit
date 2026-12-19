# QA and critique

Two different questions, two different tools:
- **Is the file technically sound?** `tools/render_qa.py` (automatic, heuristic) and
  `tools/qc.py` (pre-render: assets, timing, pacing, loudness).
- **Is it good?** Your eyes on extracted frames, scored against the critique rubric below.

Neither proves a video is perfect. render_qa finds the defects that have a signature in frame
differences and samples; it cannot see a typo, an ugly layout, a wrong colour or a cliché.

## 1. render_qa.py

```bash
uv run tools/render_qa.py out/final/film-v1.mp4 --format reels --audio-ref audio/mix.m4a
uv run tools/render_qa.py out/loop.mp4 --loop --cuts 2.0,4.5 --holds 8-9.5 --json
uv run tools/qc.py --project projects/<p> --render out/final/film-v1.mp4 --visual   # both, merged
```
Exit code 1 on any error. Writes `<video dir>/qa/<name>/report.json`, a contact sheet and a
3-frame evidence strip (red border) for every visual finding: **open the strips**.

Hints: `--cuts`, `--holds`, `--flashes`, `--hits` (beat punches, impact shakes), `--loop`. An `html_render` manifest
(`<video>.render.json`) supplies them automatically; for Remotion pass the cuts the timeline
reports (`buildTimeline().cuts`) when they are hard cuts.

| Check | Level | How it decides | Known limits |
|---|---|---|---|
| codec / pix_fmt / odd size / resolution / fps / duration ±1 frame / platform max length / colour tags / faststart / frame count | error–info | ffprobe vs `--format` (tokens.json) or explicit `--width/--height/--fps/--duration/--codec` | trusts container metadata |
| audio vs video length | warning | stream durations | — |
| black frames | error (between bright frames), warning (abrupt black), info (head, tail, dip, at a declared cut, frame 0) | mean luma < 12 and p95 < 24 at 144 px width | a very dark *designed* frame (night sky) can read as black; declare it as a cut/hold |
| single- and two-frame flash | error unless declared | frame differs from both neighbours, which match each other | a deliberate one-frame strobe must be declared (`--flashes`) |
| animation pop | warning | one diff ≥ 3× its neighbours and ≥ 2.0 while nearby frames move; hard cuts are recognised by low correlation across the jump | a fast but legitimate snap can trip it; read the strip |
| jump on a declared hit | info | a pop within 1.5 frames of a declared hit (`--hits`, `FILM.hits`) | a real glitch landing exactly on a hit is downgraded too |
| instant change of still elements | info | both neighbours static, **or** the change is local (≤ 10% of the frame, < 20% overlap with what changes in the 2 frames around it), **or** in place (≥ 80% inside what changed in the previous 6 frames) | counter ticks, text swaps, hits; a moving element that jumps back into its own recent path reads as in-place and can be missed |
| stepped in-place change that looks like a flash | info | a two-frame "flash" that is local, in place and has ≥ 2 repeated frames nearby (a counter stepping 146→147→147→148) | a real two-frame glitch inside an already-changing region of a stepped counter would be downgraded |
| stepped motion | info | regular repeats (counter, ticker, low-fps source) | — |
| freeze | error (stops dead and restarts mid-motion), warning (stops dead into a hold, or a duplicated frame in fast motion), info (eased hold, final hold, declared hold) | "same picture" = mean diff < 0.08, or < 0.05% of pixels changed by > 6 levels with diff < 0.24 (film grain alone gives ~0.08); speed in/out = min of 2 frames each side; deceleration/acceleration tests | a slow, nearly static drift can look frozen at 144 px |
| loop seam | error | last→first diff vs median step (position) and motion into vs out of the seam (velocity) | only with `--loop` |
| clipping | error / warning | ≥ 3 consecutive samples at full scale; flat-topped waveform windows after a lossy encoder | a square-wave synth reads as flat tops (warning) |
| silence | warning | < −60 dB for ≥ `--silence-seconds` mid-video | intentional silence beats are flagged; judge them |
| loudness / true peak | warning / error | `qc.measure_loudness` (ffmpeg loudnorm) vs −14 LUFS / −1 dBTP | below 3 s the integrated measure is unreliable (info) |
| A/V offset | error > 1 frame | cross-correlation with `--audio-ref` | needs the reference mix |
| visual hits vs audio onsets | warning > 1.5 frames | median offset between visual peaks and onsets (≥ 4 matched) | heuristic; busy footage gives weak pairs |
| missing assets / page errors | error | html_render manifest | HTML engine only (Remotion fails the render instead) |

Verified on deliberately broken fixtures (`tests/integration/test_c_qa/`): every planted defect
found, every clean control clean (including a big stepped counter under grain, which the first
version flagged 1 error + 3 warnings). Treat warnings as "look at this", not "this is broken".

Limits worth knowing: changes below 6 grey levels per frame count as "no change", so a very slow
fade reads as a hold (info), not a freeze; visual checks run at 144 px width, so one-pixel
glitches are invisible to them; the checks have signatures, not taste — a perfectly smooth,
ugly film passes. Always look at the contact sheet and the evidence strips.

## 2. Visual critique (mandatory for professional work)

```bash
# contact sheet: 12 frames
ffmpeg -v error -i out.mp4 -vf "select='not(mod(n\,15))',scale=270:-2,tile=6x2:padding=6" -frames:v 1 -fps_mode passthrough sheet.png
# exact frames around a moment (Remotion)
npx remotion still MotionGraphics out/f.png --frame=87 --scale=0.5
# exact instants (HTML)
node tools/html_render.mjs probe film.html --at 1.8 3.95 4.0 4.05
# motion: 4 consecutive frames side by side
ffmpeg -v error -i out.mp4 -vf "select='between(n\,118\,121)',scale=360:-2,tile=4x1" -frames:v 1 -fps_mode passthrough motion.png
```
Then **Read the PNGs** and score 1–10 on:
1. Hierarchy — one focal point per frame, the hero colour on one thing.
2. Typography — size for the platform (Reels headline ≥ 7 % of height), no orphans/widows, tracking.
3. Motion — entrances move 2–3 properties, exits faster, no linear UI moves, holds alive.
4. Rhythm — cuts and hits on beats/SFX peaks; nothing important in the first 0.3 s of a cut.
5. Composition — safe areas respected (platform UI), balance, edges, nothing cropped by accident.
6. Colour — contrast ≥ 4.5:1 for body text, grade consistent across scenes.
7. Polish — grain/vignette subtle, no banding, no aliasing on thin lines, no ghosting.
8. Truth — no invented stats, logos, testimonials or UI.

Any score < 8 → fix and render again. Name the defect concretely ("CTA url overlaps the
Reels caption zone at y > 1500"), fix the cause, re-render only what changed (stills/probe
first), and repeat until every score is ≥ 8 and render_qa has no errors.

## 3. Common defects and causes

| Symptom | Usual cause |
|---|---|
| one-frame flash at a transition | the exiting scene's layer visible for one frame after the cover; hide it at the midpoint |
| pop at the end of a transition | a layer removed while still visible (a cover that ends large); ease the exit to 0 |
| freeze warning on a spring settle | a heavy spring that overshoots and stops: use a smoother preset or end on micro-motion |
| strobing every beat | global brightness pulses; pulse one element with an eased attack instead |
| ghosting in motion blur | too few subframes for the speed (raise to 8) or blur across a cut (declare `cuts`) |
| flat or late hits | SFX placed by file start instead of measured peak |
| quiet upload | mix not mastered; run `audio_mix.py` master or `qc.py --render … --fix` |
