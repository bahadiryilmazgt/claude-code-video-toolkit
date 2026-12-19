# Test results

Measured on 2026-12-19 in the cloud development container.

**Machine:** 4 vCPU, Linux 6.18, Node 22.23.5, Python 3.12.3 (uv 0.11.32), numpy 2.4.6,
ffmpeg 6.1.1, Remotion 4.0.529, Playwright Chromium 158.0.8127.88.

**Runs:** all five runners on branch `claude/great-carson-3thimt`. Tests A–D ran on the working
tree of the final code. Test E ran on a fresh clone of the pushed branch. Times are wall-clock
seconds.

Runner outputs (`results.json`, contact sheets, MP4s) are written to
`tests/integration/.out/` and test projects to `.test-projects/`. Both folders are gitignored,
so these numbers are recorded here.

| Test | Runner | Result | Checks | Time |
|---|---|---|---|---|
| A: Remotion motion graphics | `uv run tests/integration/test_a_remotion/run_test_a.py` | **PASS** | 20/20 | 44.6 s |
| B: music-synced HTML film | `uv run tests/integration/test_b_html/run_test_b.py` | **PASS** | 20/20 | 55.9 s |
| C: automated QA fixtures | `uv run tests/integration/test_c_qa/run_test_c.py` | **PASS** | 9/9 defects found, 9/9 clean controls clean | 34.7 s |
| D: regression against the pre-integration main | `uv run tests/integration/test_d_regression/run_test_d.py` | **PASS** | 33/33 | 460.2 s |
| E: fresh-clone reproduction | `python3 tests/integration/test_e_fresh/run_test_e.py --dir <empty dir>` | **PASS** | 25/25 | 96.0 s |

## Test A: 5 s vertical Remotion animation

**Project:** `project.py new` with the `motion-graphics` template, brand `house-tr`, format
`draft916` (540×960, 30 fps). Motion overrides are deep-merged into the brand.

**Scenes:**

- hook: masked word reveal with a hero word
- stat: counter to 150 with a progress bar, entered through a `colorFlood` transition from the
  bottom
- list: staggered entrances, entered through a `whipPan` transition

All of it sits over the five-layer stack (mesh background, grade, grain, vignette).

**Timing:** the cuts are snapped to the measured beat, and `film.durationSeconds: 5` pins the
length.

| Measured | Value |
|---|---|
| Beat map vs ground truth | 120.1 BPM (truth 120, error 0.1), beat recall 1.0 within 50 ms, mean beat error 8.5 ms, drop error 0 ms |
| Drop alignment | the song's drop at 4.0 s lands at film 1.5 s (songStart 2.5) |
| Mix | −22.21 LUFS → **−14.11 LUFS / −1.31 dBTP** |
| Type-check | template + `lib/motion` + `lib/components` + `lib/transitions`: 0 errors |
| Probe stills | 4/4 (frames 20, 46, 75, 120), inspected |
| Render | muted, 17.2 s; mix muxed with a stream copy, 1.9 s |
| render_qa | **0 errors, 0 warnings**; info: counter steps, stepped motion, hits vs onsets +45 ms (6 events) |
| Spec | 540×960, 30 fps, 5.0 s, 150 frames, h264 yuv420p BT.709 |
| A/V | **0 ms** against the mix |
| Project | final recorded, phase `complete` |

**Timings:** project 0.8 · music 0.2 · beat map 0.2 · mix 1.8 · tsc 2.1 · probes 18.4 ·
render 17.2 · mux 1.9 · QA 1.2 s.

**Found and fixed while building this test:**

1. Remotion's own AAC track lands 2048 samples (42.7 ms) late. Fixed by rendering muted and
   muxing the mix.
2. Snapping cuts to a measured 120.1 BPM made 149 frames instead of 150. Fixed with
   `film.durationSeconds`.
3. Brand easing overrides failed to type-check. Fixed in `theme.ts`.
4. render_qa false positives on a counter under grain: one pop and one duplicate frame. Fixed
   with the changed-area, in-place and local tests.

## Test B: 5 s music-synchronised HTML/Canvas film

**Build:** procedural 120 BPM song (`sfx_synth track`), beat map with `--drop-at 2.0`, SFX cue
sheet, then the seek(t) film.

**Film:**

- words on the beats before the drop, a riser and an impact on the drop
- a colour flood covering a protected hard cut
- a particle burst
- a BPM counter
- a ball that bounces on every beat, with a thump on each landing
- a camera punch, frame-keyed grain and a vignette

| Measured | Value |
|---|---|
| Beat map vs ground truth | 120.12 BPM (error 0.12), beat recall 1.0, mean error 8.3 ms, drop error 0 ms; drop aligned to film 2.0 s |
| SFX placement (each cue's own waveform found in the SFX stem by cross-correlation) | 10 cues: ticks 0.5/1.0/1.5, riser end 2.0, impact 2.0, thumps 2.5–4.5, all **0.0 ms** off |
| Engine load | no page errors, beat map read (120.12 BPM, drop 2.0) |
| Deterministic seeking | 4 instants probed in two different orders, identical pixels **4/4** |
| Deterministic render | draft with 1 worker vs 4 workers, **byte-identical MP4** (11.0 s vs 5.4 s) |
| Final render | 6 subframes, 180° shutter, cut at 2.0 protected, 896 captures (1 static frame skipped), 29.7 s |
| Motion blur (20–80 % edge width of the moving ball, px, horizontal / vertical) | one instant 1.0 / 1.0, final **8.0 / 2.5**: wider only along the motion |
| Landings vs thumps | frame offsets [−1, 0, 0, 0, 0] (≤ 1 frame) |
| render_qa | **0 errors, 0 warnings** |
| Spec | 540×960, 30 fps, 5.0 s, 150 frames, h264 yuv420p BT.709 TV range, faststart |
| Loudness | **−14.2 LUFS / −1.0 dBTP**, AAC mix stream-copied |
| A/V | **0 ms** |

**Found and fixed while building this test:**

1. `html_render` re-encoded the AAC mix, which pushed the true peak to −0.94 dBTP. It now copies
   an AAC mix.
2. The argmax of the summed SFX stem is not a cue's peak when cues overlap (a thump riding the
   impact's tail read 11.85 ms late). The test now cross-correlates each cue's own waveform.
3. The first blur metrics were confused by grain. The test now measures edge widths.

## Test C: automated QA

`tests/integration/test_c_qa/make_fixtures.py` builds 18 fixtures with ffmpeg and numpy;
`run_test_c.py` runs `render_qa.py` on each.

| Fixture | Kind | Result |
|---|---|---|
| defect_black_frame: one unintended black frame | defect | error: unintended black frame |
| defect_flash: one white frame | defect | error: single-frame bright flash |
| defect_freeze: motion stops dead for 0.7 s | defect | error: unexpected freeze (+ pop warning) |
| defect_broken_loop: move claimed as a loop | defect | error: loop seam jumps (position and velocity) |
| defect_pop: box jumps 70 px for one frame | defect | error: single-frame flash |
| defect_position_jump: box teleports and stays | defect | warning: animation pop (discontinuity) |
| defect_clipping: 0.5 s hard-clipped audio | defect | error: clipping (flat-topped windows) |
| defect_clipping_stem: audio-only stem | defect | error: clipping (runs at full scale) |
| defect_av_offset: audio 200 ms late | defect | error: audio 201 ms late vs the reference |
| clean_loop, clean_cut_declared, clean_cut_undeclared, clean_fade_black, clean_eased_hold, clean_flash_declared, clean_static, clean_av_sync | clean | 0 errors, 0 warnings each |
| clean_counter_grain: stepped counter + fading caption + per-frame grain | clean | 0 errors, 0 warnings (the first render_qa gave 1 error + 3 warnings here; fixed) |

**9/9 defects detected, 9/9 clean controls without false positives.** Fixtures 21.5 s, QA
13.2 s.

## Test D: regression against the pre-integration main (`da3f474`)

**Setup:** BASE is checked out as a detached git worktree. Both sides share the same
node_modules and Python environment, so only the code differs.

| Check | Result |
|---|---|
| CI lint gate (`ruff --select F821,F811,F822,F823 scripts/ tools/`) | pass |
| Every `tools/*.py` and `scripts/*.py` compiles; `node --check` on engine and tool scripts | 41 tools; 3 files |
| `--help` parity | the 26 tools that answered at BASE still do. The 6 that do not are library modules without a CLI, plus `youtube_upload.py`, which needs optional Google libraries; the same at BASE. All 8 new tools answer. |
| TypeScript on 10 pre-existing Remotion projects | no new type error in any. Compared with lib/ module resolution fixed on both sides. Plain `tsc` already fails at BASE (product-demo 112, sprint-review 54, …): files under `lib/` cannot resolve `react`/`remotion` from there. Remotion's webpack resolves them at bundle time, so rendering is unaffected. |
| New `motion-graphics` template | `tsc` clean with its own tsconfig |
| render-baseline harness, BASE vs HEAD, threshold 0 | **identical** (6 frames) |
| Pixel parity of stills | product-demo, sprint-review, sprint-review-v2, ai-engineering-review at frames 20, 140 and 400: **12/12 identical, pixel for pixel** |
| `qc.py` and `sync_timing.py` on the four templates | same exit codes and the same findings as BASE |
| `voiceover.py` | per-scene dry run without an API call. With a fake client: explicit settings still send `voice_settings`; `--stored-settings` sends none |
| motion-graphics template preview + render_qa | 0 errors; only warning "no audio stream" (a template ships without its generated mix) |
| html-motion template draft + render_qa | 0 errors; only the two "no audio yet" warnings; the beat punches are declared hits (info) |

**Timings:** lint/compile 0.3 · help 9.4 · tsc 93.3 · render-baseline 56.6 · stills 227.7 ·
qc/sync 0.8 · voiceover 0.9 · motion-graphics preview 47.4 · html draft 23.9 s.

**Found and fixed while building this test:**

1. The html-motion draft reported its beat punches as 6 animation pops. Hits can now be
   declared (`--hits`, `FILM.hits`).
2. sprint-review-v2 stills could not load Google Fonts through this sandbox's TLS proxy. The
   test passes `--ignore-certificate-errors`.

## Test E: fresh-clone reproduction

`run_test_e.py` uses only the Python standard library. It clones the pushed branch into an
empty directory and runs everything from that clone with nothing but `uv sync` and
`npm install`. The source repositories are not present.

**Run:** clone of `claude/great-carson-3thimt` at `762bb9d` (equal to the remote head) into an
empty scratch directory. **PASS, 25/25 checks, 96.0 s.**

| Check | Result |
|---|---|
| Fresh clone equals the remote branch head | `762bb9d6c0f6` == `git ls-remote` |
| No runtime use of either source repository (no clone URL of it, no path into it) | 441 code files scanned; the repositories are named only in attribution text |
| No absolute path from the build machine in committed code | none |
| Neither source repository is present in the clone | not present |
| `uv sync` creates a new `.venv` from `uv.lock` | OK |
| Python tools import in the new environment | OK (numpy 2.4.6) |
| Skills: every `SKILL.md` has `name` + `description` frontmatter | 14 skills |
| `motion-design` skill is discoverable and covers every engine | OK; 6 reference files present |
| `/video` is the single entry point and runs the unified pipeline | OK |
| `CLAUDE.md` documents the unified workflow, both new templates and the review loop | OK |
| Registry is valid JSON and every registered path exists | 117 paths |
| `engine_select` on two briefs | typography reel → `remotion/motion-graphics/reels`; beat-synced particles → `html/html-motion/tiktok` |
| `project.py new` from a brief (Remotion) with BRIEF/SCRIPT/STORYBOARD/TIMELINE/REPRODUCE | OK |
| `npm install` in the project, then `tsc` on project + `lib/motion` + `lib/components` + `lib/transitions` | OK |
| `./build.sh`: music → beat map → muted render → mix + mux → render_qa → recorded preview | `out/previews/fresh-reel-preview-v1.mp4` |
| Remotion preview QA | 0 errors / 0 warnings; 540×960, 11.8 s, H.264, BT.709; −14.2 LUFS / −1.19 dBTP; A/V 0 ms |
| `project.py new --template html-motion --brand house-tr`: seek(t) film served with the toolkit engine | OK |
| HTML: music → beat map → mix → draft → render_qa → record | every step exit 0 |
| HTML draft QA | 0 errors / 0 warnings; 540×960, 8.0 s, H.264, BT.709; A/V 0 ms |
| Reopen: `project.py list` finds both projects | `fresh-loop`, `fresh-reel` |
| Reopen: `status` shows the recorded preview and the next steps | OK |
| Reopen: the next preview gets a new version | `fresh-reel-preview-v2.mp4` (nothing overwritten) |
| Approval gate | `next-output … final` refuses (exit 2) until a preview is approved |

**Timings:** clone 1.1 · uv sync 0.1 (warm uv cache) · project 0.6 · npm install 4.8 (warm npm
cache) · Remotion build.sh 56.1 · HTML pipeline 28.6 · total 96.0 s.

The two contact sheets from the clone were opened and inspected. They show the same frames as
the template runs in Test D: the counter goes 69 → 87 %, the list staggers in, the CTA spark
fires, and the HTML film shows its masked words, the colour flood and the particles.

**Found and fixed while building this test:**

1. `project.py list --json` printed the text table after the JSON, so the output could not be
   parsed. It now prints only JSON.
2. An A/V offset of exactly 0 ms was read as "not measured" (a falsy check). It is now
   compared with `None`.
3. The check for build-machine paths matched its own regular expression. The pattern is now
   built from parts.
4. The source-repository check flagged attribution prose in docstrings. It now looks only for
   a GitHub URL of either repository or a path into one.

## Other functional checks

| Check | Result |
|---|---|
| `tools/lipsync.py` on a synthetic 1.2 s line | Rhubarb visemes (B, X) + a 30 fps loudness envelope (36 frames), 1.0 s |
| `tools/edge_voice.py` (free Microsoft endpoint) | Turkish line with `tr-TR-EmelNeural`, 2.54 s MP3 |
| `motion-graphics/build.sh` run twice in one project | v1, then v2: nothing overwritten. QA 0/0, −14.2 LUFS, A/V 0 ms |
| Approval gate | `next-output … final` exits 2 until `approve`; `--force` overrides |

## What the tests do not prove

- **Taste.** `render_qa` finds defects with a signature, not bad design. Every contact sheet
  above was opened and inspected.
  - Both templates put their content in the upper half of the 9:16 frame; the lower half is
    sparse.
  - Small labels are small at preview size.
  - Frame 0 of the Remotion films is background only; the HTML films set a poster frame
    instead.
- **Paid services.** No paid API was called: ElevenLabs, Ideogram, cloud GPUs and ACE-Step
  cloud were not exercised. The house-voice rules were tested offline with a fake client.
- **Other platforms.** Everything ran on one Linux machine with warm uv and npm caches. Windows
  and macOS were not run; `build.sh` is written to work in bash 3.2 (macOS).
- **QA heuristics** have the limits listed in
  `.claude/skills/motion-design/references/qa-and-critique.md`:
  - changes below 6 grey levels per frame count as still;
  - checks run at 144 px width;
  - an element that jumps back into its own recent path can be read as an in-place change.
