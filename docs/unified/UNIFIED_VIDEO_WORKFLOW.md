# Unified video workflow

One entry point (`/video`), four render engines, one project layout, one QA gate. This page is
the reference; `.claude/commands/video.md` is what Claude follows, and
`.claude/skills/motion-design/SKILL.md` holds the motion rules every engine obeys.

## 1. Describe, don't pick tools

The user describes the video. `tools/engine_select.py` turns the description into a plan: engine,
template, delivery format, duration, and the tool chain with readiness (free, paid, or missing).

```bash
uv run tools/engine_select.py "15 s Instagram reel announcing our launch, beat-synced" --json
```

| Engine | Chosen for | Template / tool |
|---|---|---|
| **Remotion** | typography, product and corporate films, explainers, data viz, 2D characters, React layout, long narrated pieces | `motion-graphics` (any aspect, beat-snapped cuts), `product-demo`, `sprint-review(-v2)`, `ai-engineering-review` |
| **HTML/Canvas** (seek(t) + Playwright) | music- and beat-driven pieces, particles, generative and WebGL work, seamless loops | `html-motion`, `tools/html_render.mjs` |
| **moviepy** | existing footage and AI clips, captioned shorts | `concept-explainer-short` |
| **ffmpeg** | cut-downs, trims, re-encodes, social formats | `tools/cutdown.py` |

AI generators (LTX-2, FLUX.2, Ideogram, SoulX, SadTalker, ACE-Step, ElevenLabs, Qwen3-TTS) feed
assets into any engine. The paid ones are marked as paid and never run without the user's approval.

Signals the selector weighs include: platform (Reels, Shorts, TikTok, YouTube, LinkedIn, ...),
music or beat sync, particles, loops, footage, narration, characters, data, and length. A
music-synced *typography* reel stays in Remotion; a beat-synced particle loop goes to HTML.

## 2. Create or resume a project

```bash
uv run tools/project.py new my-reel --brief "..." --brand default [--approval]   # never overwrites
uv run tools/project.py status my-reel                                          # resume
uv run tools/project.py list
```

`new` resolves the plan, copies the template, applies the brand (colours, fonts, motion
overrides) and the format, and writes the project documents:

```
projects/my-reel/
├── project.json        engine, template, format, brief, renders (with QA), approval, sessions, phase
├── BRIEF.md            goal, audience, platform, visual direction, why this engine, success criteria
├── SCRIPT.md           narration per scene
├── STORYBOARD.md       time, visual, motion, on-screen text, audio cue per shot
├── TIMELINE.md         audio-anchored start times (from measured audio, never estimates)
├── REPRODUCE.md        every command to rebuild the film from a fresh clone
├── mix.json            music + SFX cue sheet (tools/audio_mix.py)
├── build.sh            the whole film in one command (motion-graphics, html-motion)
├── public/audio/{vo,music,sfx}/      (Remotion)   or   audio/   (HTML)
└── out/{probe,previews,final,qa}/    versioned: <name>-preview-v1.mp4, <name>-v2.mp4 ...
```

Remotion projects must sit one folder below the toolkit root (they import `../../lib`);
`project.py` refuses any other location. HTML projects can live anywhere.

The template decides the engine and format when no brief does: `--template html-motion` means
the HTML engine, and `motion-graphics` / `html-motion` default to 9:16 Reels.

## 3. The 18 steps (substantial productions)

| # | Step | Tool |
|---|---|---|
| 1 | Understand the brief | `BRIEF.md` |
| 2 | Visual direction | brand + `references/design-rules.md` |
| 3 | Audience and platform | `--platform`, `tokens.json` formats (size, fps, safe areas, max length) |
| 4 | Engine | `engine_select.py` |
| 5 | Script and storyboard | `SCRIPT.md`, `STORYBOARD.md` (word budget 2.5 words/s) |
| 6 | Scene timeline | `TIMELINE.md`, anchored to measured audio and the beat map |
| 7 | Design system | `lib/motion/tokens.json` + brand `motion` overrides |
| 8 | Audio plan | voice (edge-tts free / ElevenLabs paid), music (`sfx_synth.py track`, ACE-Step), `beat_map.py`, `mix.json` |
| 9 | Build | Remotion scenes / `film.html` |
| 10 | Representative frames | `npx remotion still … --frame=N`; `html_render.mjs probe --count 12` |
| 11 | Inspect them | read the PNGs; score the critique rubric |
| 12 | Fix | re-probe what changed |
| 13 | Low-res preview | `./build.sh` (motion-graphics: music → beat map → muted render → mix + mux → QA → record); `html_render.mjs draft` |
| 14 | Verify motion, timing, audio | `render_qa.py <preview> --audio-ref <mix>`, contact sheet + evidence strips |
| 15 | Approval gate (only if requested) | `project.py approve <name> <preview>`; until then `next-output … final` refuses |
| 16 | Final render | `./build.sh final`; HTML `html_render.mjs render` (subframe motion blur) |
| 17 | Final QA | `render_qa.py --format <fmt>` (0 errors), visual critique, `qc.py --render … --fix` if loudness is off |
| 18 | Deliver | `project.py record <name> <final> --kind final --qa <report.json>`; give the video, `REPRODUCE.md` and the QA report |

**Short path** for simple tasks (one still, a trim, a cut-down, a quick text card): skip the
documents, render, run `render_qa.py`, look at the result, deliver. Ask the user only when the
brief is genuinely ambiguous or a paid step is needed.

## 4. The review loop (mandatory)

**probe stills → Read them → fix → low-res draft → `render_qa.py` → fix → final → `render_qa.py`.**

`render_qa.py` is a gate, not proof. It finds defects that leave a signature:

- unintended black frames, one- and two-frame flashes, animation pops, dead freezes, stutter,
  loop seams (position and velocity)
- clipping, silence, loudness and true peak, A/V offset against the mix
- spec: size, fps, duration, frame count, codec, pixel format, colour tags, faststart,
  platform maximum length

Intentional cuts, flashes, holds and beat hits are declared (`--cuts/--flashes/--holds/--hits`,
or read from the HTML render manifest) and reported as info. Taste is out of its reach: always
open the contact sheet and the evidence strips.

## 5. Audio and sync

- **Measure the drop, don't assume it.** `beat_map.py --drop-at T` aligns the song so its drop
  lands at film time T. The detector needs about a bar of lead-in before the drop.
- **SFX by their measured peak**, risers by their end (`"align": "end"`).
- **Master** to −14 LUFS / −1 dBTP with a 4× oversampled limiter. The encoded file is measured
  and corrected.
- **Remotion delivery is muted + muxed.** Remotion's own AAC lands 42.7 ms late, so `build.sh`
  renders `--muted` and `audio_mix.py --mux` stream-copies the mix on: A/V offset 0 ms. The HTML
  renderer copies an AAC mix directly.
- **Beat-snapped cuts** in `motion-graphics`: `snapCutsToBeats` moves every transition midpoint
  onto a beat. `film.durationSeconds` pins the total length.

## 6. Paid steps and approval

Everything in the core pipeline is free and offline: Remotion, Playwright, ffmpeg, numpy, the
procedural SFX and music, edge-tts drafts and the QA.

The paid steps are:

- ElevenLabs (voice, SFX, music)
- Ideogram
- the cloud GPU tools on RunPod or Modal

They are optional and always need the user's approval before spending credits. The house voice
(`brands/house-tr/voice.json`) records the house rules: eleven_v4, the voice's stored settings,
mp3_44100_128. Those rules apply only when a paid run has been approved.

## 7. Tests that hold this together

| Test | Runner | What it proves |
|---|---|---|
| A | `tests/integration/test_a_remotion/run_test_a.py` | a 5 s 9:16 Remotion film end to end (tokens, brand overrides, stagger, counter, flood, whip, beat-snapped cuts, mix + mux, QA 0/0) |
| B | `tests/integration/test_b_html/run_test_b.py` | a 5 s beat-synced HTML film: beat map vs ground truth, SFX placement, deterministic seeks and workers, measured motion blur, landings on the beat |
| C | `tests/integration/test_c_qa/run_test_c.py` | render_qa finds every planted defect and stays quiet on clean controls |
| D | `tests/integration/test_d_regression/run_test_d.py` | nothing that worked before broke (lint, --help, type-check, render-baseline, pixel-identical stills, qc/sync_timing parity, voiceover) |
| E | `tests/integration/test_e_fresh/run_test_e.py` | a fresh clone of the branch works with only `uv sync` + `npm install`, without the source repositories |

Results and timings: `TEST_RESULTS.md`.
