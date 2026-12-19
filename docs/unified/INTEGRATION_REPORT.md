# Integration report

Two video production systems were merged into this toolkit:

- **claude-remotion-skill** (A): Remotion motion-graphics skill, theme, components, character
  pilot.
- **claude-motion-design** (B): seek(t) HTML films, music analysis, audio mix, render QA.

The toolkit stays the primary system. Its architecture, templates, tools, skills, commands and
brand profiles are unchanged except where this report says so.

Companion documents in this folder:

| File | Contents |
|---|---|
| `CAPABILITY_MATRIX.md` | every capability of the three systems: state before, decision, state now, test |
| `UNIFIED_VIDEO_WORKFLOW.md` | the single workflow: engines, project layout, 18 steps, review loop |
| `MIGRATION_CHECKLIST.md` | per-item status of both sources, backup steps, retire vs delete |
| `TEST_RESULTS.md` | Tests A–E with measured numbers |
| `SOURCE_ATTRIBUTION.md` | licences, source commits, file-by-file mapping |

## 1. Summary

- **One entry point.** `/video` takes a description ("a 15 s Reel announcing our launch,
  beat-synced"). `tools/engine_select.py` turns it into an engine, a template, a format and a tool
  chain. `tools/project.py` creates the project, keeps its state and versions every output.
- **Four engines, one project layout, one QA gate:** Remotion, seek(t) HTML/Canvas (Playwright),
  moviepy and ffmpeg.
- **One design system.** `lib/motion/tokens.json` is read by Remotion (`lib/motion`), the HTML
  runtime (`lib/html-engine/motion.js`) and `render_qa.py`. A brand overrides it with a `motion`
  block in `brand.json`. It holds the easing curves, spring presets, durations, stagger,
  grade/grain levels and delivery formats.
- **One motion skill.** `.claude/skills/motion-design/` merges the two source skills: motion
  rules, design rules, audio sync, the HTML engine, character animation, and QA and critique. It
  also sets the mandatory loop: probe stills → read them → fix → draft → `render_qa` → fix → final
  → `render_qa`.
- **Measured audio sync.**
  - `beat_map.py` finds BPM, beats, downbeats and the drop.
  - `audio_mix.py` aligns the music on its drop, places SFX by their measured peak, ducks and
    masters to −14 LUFS / −1 dBTP.
  - `sfx_synth.py` makes free placeholder music and an SFX kit.
- **Automated QA with declared intent.** `render_qa.py` checks:
  - pictures: black frames, flashes, pops, freezes, loop seams;
  - audio: clipping, loudness, A/V offset;
  - delivery: resolution, fps, duration, codec, colour.

  Intentional cuts, flashes, holds and beat hits are declared and reported as info.
- **Everything is tested.** Tests A–E all pass: two new engines, the QA fixtures, the regression
  against the old main, and a fresh clone (see `TEST_RESULTS.md`).

## 2. Rendering engines

| Engine | Use it for | Entry |
|---|---|---|
| Remotion | typography, product, corporate, explainers, data, 2D characters, React layout | `templates/motion-graphics` (any aspect, beat-snapped cuts, `build.sh`), `product-demo`, `sprint-review` |
| HTML/Canvas seek(t) | music- or beat-driven films, particles, generative work, WebGL, loops | `templates/html-motion`, `tools/html_render.mjs` |
| moviepy | existing footage plus AI clips, captioned shorts | `templates/concept-explainer-short` (unchanged) |
| ffmpeg | cut-downs, trims, re-encodes | `tools/cutdown.py` (unchanged) |

AI generation tools stay optional inputs to any engine: LTX-2, FLUX.2, Ideogram, SoulX, ACE-Step.

## 3. What came from where

**From A (claude-remotion-skill)**

- Motion principles and design rules: `references/motion-patterns.md`, `references/design-rules.md`.
- The theme, now design tokens with brand overrides.
- Components:
  - `WordReveal`, `Counter`, `Entrance`/`Stagger`
  - `LayerStack` (mesh → grade → grain + vignette), `MeshGradient`, `ColorGrade`
  - `KenBurns`, `Parallax`, `Spark`
- The `whipPan` transition.
- From the character pilot branch:
  - the method in `references/character-animation.md`;
  - animation helpers (easing, keyframes, noise, secondary motion);
  - Rhubarb lip sync (`tools/lipsync.py`, `lib/motion/lipsync.ts`);
  - edge-tts draft voices (`tools/edge_voice.py`).

**From B (claude-motion-design)**

- The deterministic seek(t) engine: closed-form springs, log-space camera, masked words,
  particles with exact drag, colour flood, frame-keyed grain.
- The Playwright renderer, ported to Node as `tools/html_render.mjs`, with:
  - subframe motion blur, shutter angle and hard-cut protection;
  - probe/draft/final modes;
  - workers, BT.709, versioned outputs and a manifest.
- Song analysis, now `beat_map.py`; the audio template, now `audio_mix.py`.
- The QA checks, now `render_qa.py`.
- The `colorFlood` transition.
- The house ElevenLabs rules (stored voice settings, model, format) in `brands/house-tr/voice.json`
  and `voiceover.py --stored-settings`.

**New in the toolkit to join them**

- `engine_select.py` and `project.py`, which give projects their state, approval gate and
  versioned outputs.
- The `motion-graphics` and `html-motion` templates, each with a `build.sh` that runs music → beat
  map → render → mix/mux → QA → record.
- Declared `hits` in QA.
- The muted-render-plus-mux path for Remotion: Remotion's own AAC track lands 42.7 ms late, the
  muxed mix is sample-aligned.

**Improved existing parts**

- `voiceover.py`: brand-stored voice settings.
- `qc.py`: `--visual` merges in `render_qa`.
- `lib/project/types.ts`: engine, format, renders, approval.
- Transitions index, components index, CLAUDE.md, `/video`, the registry and the `remotion`
  skill's pointer to `motion-design`.

**Duplication removed or avoided**

- Grain, vignette and animated background: the toolkit versions kept. A's copies were not
  imported, and the old `AnimatedBackground` still renders pixel-identically.
- One motion skill instead of two overlapping ones, and one `/video` command instead of separate
  per-engine commands.
- `sfx_synth` + `audio_mix` replace three source scripts (gen-sfx, gen-track, build_audio).
- `render_qa` replaces qc_final, check-stills and make_previews.

**Excluded on purpose** (reasons in `CAPABILITY_MATRIX.md`)

- Skill zip packaging.
- Third-party scrapers and keyed clients: 21st.dev, Mixkit, svgl.
- The source demo films.
- The pilot's character rigs, which are episode IP.

## 4. Changed files (against the pre-integration main `da3f474`)

The branch changes 99 files (≈ 15,200 lines added, 41 removed): 12 modified and 87 new, plus
`docs/unified/INTEGRATION_REPORT.md` and `TEST_RESULTS.md` in the final commit.

**Modified (12)**

```
.claude/commands/video.md          /video: describe → engine_select → project.py → 18-step pipeline
.claude/skills/remotion/SKILL.md   points to motion-design for how things move
.gitignore                         test outputs, test projects, node_modules links
CLAUDE.md                          Unified Production Workflow, new templates, motion tools
_internal/toolkit-registry.json    new tools, templates, components, transitions, skill
lib/components/index.ts            exports of the new components
lib/project/types.ts               engine, format, renders, approval
lib/transitions/index.ts           colorFlood, whipPan
pyproject.toml                     numpy declared; optional extra "edge"
tools/qc.py                        --visual (render_qa merged)
tools/voiceover.py                 --stored-settings (brand voice settings, house rules)
uv.lock                            lock for the above
```

**New (87)**

```
.claude/skills/motion-design/SKILL.md + references/ (6)
brands/house-tr/brand.json, voice.json
docs/unified/ (CAPABILITY_MATRIX, MIGRATION_CHECKLIST, SOURCE_ATTRIBUTION, UNIFIED_VIDEO_WORKFLOW)
lib/components/ ColorGrade, Counter, Entrance, KenBurns, LayerStack, MeshGradient, Parallax, Spark, WordReveal
lib/html-engine/motion.js
lib/motion/ MotionProvider, beat, easing, index, keyframes, lipsync, noise, secondary, spring, tokens.json, tokens.ts
lib/transitions/presentations/ color-flood.tsx, whip-pan.tsx
templates/html-motion/ (6 files: film.html, mix.json, build.sh, CLAUDE.md, README.md, audio/.gitkeep)
templates/motion-graphics/ (25 files: Remotion project, build.sh, mix.json, docs)
tests/integration/ test_a_remotion (4), test_b_html (3), test_c_qa (2), test_d_regression (1), test_e_fresh (1)
tools/ audio_mix.py, beat_map.py, edge_voice.py, engine_select.py, html_render.mjs, lipsync.py,
       project.py, render_qa.py, sfx_synth.py
```

## 5. Dependencies

- **Python:**
  - `numpy` is now declared; it was already installed through moviepy and matplotlib.
  - New optional extra `edge` (`edge-tts`) for free draft voices.
  - Nothing else was added. Rhubarb (lip sync) is an optional binary that the tool finds or
    reports.
- **Node:** no new package. The templates use the Remotion version the toolkit already pins.
  `html_render.mjs` uses the Playwright that ships with the environment, or a local install.
- **System:** ffmpeg and ffprobe, as before.
- **Paid services:** none called during the integration or the tests. ElevenLabs, Ideogram,
  ACE-Step cloud and the cloud GPUs stay optional. The core pipeline is free and offline:
  - Remotion or HTML render;
  - `sfx_synth` placeholder music and SFX;
  - `beat_map`, `audio_mix`, `render_qa`.

## 6. Install and use

```bash
git clone https://github.com/bahadiryilmazgt/claude-code-video-toolkit.git
cd claude-code-video-toolkit
git checkout claude/great-carson-3thimt    # until it is merged into main
uv sync                                    # Python tools (add --extra edge for free draft voices)
```

In Claude Code, run `/video` and describe the film. By hand:

```bash
uv run tools/engine_select.py "15 s Instagram reel for a launch, beat-synced" --json
uv run tools/project.py new my-reel --brief "15 s Instagram reel for a launch, beat-synced" --brand default
cd projects/my-reel && npm install && ./build.sh          # Remotion: preview, QA, recorded
./build.sh final                                           # full size
uv run tools/project.py status my-reel                     # resume later
```

An HTML film is the same with `--template html-motion` (or `--engine html`). Its `build.sh`
needs no `npm install`.

## 7. Tests

| Test | Result | Time |
|---|---|---|
| A: 5 s vertical Remotion film (typography, layers, stagger, counter, custom easing, colour flood + whip pan, tokens) | PASS 20/20 | 44.6 s |
| B: 5 s music-synced HTML film (procedural music, beat sync, deterministic seeks, motion blur, SFX sync) | PASS 20/20 | 55.9 s |
| C: QA fixtures (black, flash, freeze, broken loop, clipping, pop, A/V offset) + clean controls | PASS: 9/9 defects found, 9/9 clean | 34.7 s |
| D: regression against `da3f474` (lint, compile, help, tsc, render-baseline, 12 stills pixel-identical, qc, voiceover) | PASS 33/33 | 460.2 s |
| E: fresh clone (deps, skills, imports, render, audio, QA, encoding, create/reopen, approval gate) | PASS 25/25 | 96.0 s |

Every contact sheet was opened and inspected. Details, measurements and the bugs each test found
are in `TEST_RESULTS.md`.

## 8. Limitations

- **QA heuristics.** `render_qa` finds defects with a signature, not bad design. It has the
  limits listed in `references/qa-and-critique.md`:
  - changes below 6 grey levels count as still;
  - checks run at 144 px width;
  - an element that jumps back into its own path can be read as an in-place change.
- **Template layout.** Both new templates put their content in the upper half of the 9:16 frame,
  and their labels are small at preview size. A project should restyle them; the motion skill
  says so.
- **Type-checking of the old projects.** Plain `tsc` in the pre-existing Remotion projects
  already failed before the integration: files under `lib/` cannot resolve `react`/`remotion`.
  Rendering is unaffected. Test D compares with the resolution fixed on both sides and finds no
  new error. The existing tsconfigs were not changed.
- **Not migrated** (future work, sources kept):
  - motion-design `remake/*` (frame-locked remakes of a reference video);
  - SRT export and embedding;
  - the pilot's whisper-based intelligibility checks.
- **Not tested here:**
  - paid services (only an offline fake client);
  - Windows and macOS;
  - `KenBurns`, `Parallax`, `Spark` and the pilot animation helpers beyond the type-check.

## 9. Persistence and activation

- **Local:** done; the working tree is clean after the final commit.
- **Remote:** pushed to branch `claude/great-carson-3thimt` of
  `bahadiryilmazgt/claude-code-video-toolkit`. Test E cloned the pushed branch at `762bb9d` and
  passed. The final commit adds only these two documents.
- **Default branch:** not merged. `main` is unchanged (`da3f474`), which keeps the previous
  working version.
- **Activation:** merge the branch into `main` (a pull request), or check out the branch. Then:
  - Claude Code finds `CLAUDE.md`, `.claude/skills/motion-design/` and `/video` on its own.
  - Restart Claude Code once after the checkout so it loads the new skill and command.
  - Run `uv sync`.

## 10. Retiring the source systems

| Source | Status | Why |
|---|---|---|
| claude-remotion-skill | **YELLOW** | The workflow can be retired: its skill, rules, theme and components are integrated and tested, and its lip sync, draft voices, audio build and QA are replaced and tested. Still only in the repository: the historical projects FirstReplyWins, CplReel and kids-animation-pilot (≈ 86 MB, on three branches), and the pilot's SRT export and intelligibility checks. |
| claude-motion-design | **YELLOW** | The workflow can be retired: its skill, HTML engine, renderer, song analysis, audio template, QA and ElevenLabs house rules are integrated and tested. Still only in the repository: the CPL reel HTML (≈ 38 MB), First Reply Wins HTML and the howseen-launch example, and the `remake/*` pipeline. |

Archive the repositories on GitHub (read-only, keeps everything) rather than delete them. If
deletion is ever wanted, make a `git clone --mirror` of each first; the steps are in
`MIGRATION_CHECKLIST.md`. Nothing was deleted during the integration.

---

## Özet (Türkçe)

- Üç sistem tek bir araç setinde birleşti. Giriş noktası `/video`: kullanıcı ne istediğini
  anlatır, motor ve şablon otomatik seçilir.
- Dört motor var: Remotion, seek(t) HTML/Canvas, moviepy ve ffmpeg. Tek proje yapısı ve tek
  kalite kontrol kapısı (`render_qa.py`) kullanılır.
- Tasarım tokenları (`lib/motion/tokens.json`) tüm motorlarda ortaktır. Markalar bunları
  `brand.json` ile geçersiz kılabilir.
- Müzik analizi, düşüş (drop) hizalama, tepe noktasına göre SFX yerleşimi ve −14 LUFS mastering
  ölçülerek yapılır.
- A–E testlerinin hepsi geçti. Fresh clone testi push edilmiş dal üzerinde 25/25 geçti.
- Çalışma `claude/great-carson-3thimt` dalına push edildi; `main`'e birleştirilmedi.
- İki kaynak deponun durumu **SARI (YELLOW)**. İş akışları emekliye ayrılabilir, ancak tarihî
  projeler yalnızca kaynak depolarda duruyor. Depolar silinmemeli, arşivlenmeli; silinecekse
  önce `git clone --mirror` alınmalı.
