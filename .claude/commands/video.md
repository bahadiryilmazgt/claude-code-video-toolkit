---
description: Video projects - list, resume, or create new
---

# Video

Unified command for video projects — the single entry point of the toolkit. Scans for existing
projects and offers to resume or create new. For a new video the user only describes what they
want; the engine (Remotion, HTML/Canvas, moviepy, ffmpeg), template, format and tool chain are
chosen by `tools/engine_select.py`, not asked.

**Before writing any animation, read the `motion-design` skill** (`.claude/skills/motion-design/SKILL.md`).

## Entry Point Logic

On invocation, scan for projects and adapt:

### Step 0: Check Setup (first-time only)

If `.env` does not exist or no cloud GPU provider is configured (no `MODAL_*_ENDPOINT_URL` or `RUNPOD_*_ENDPOINT_ID` values set):

```
Tip: Run /setup to configure AI voiceovers, image generation, and music.
It takes ~5 minutes and most features are free. You can skip this and
create videos with just Node.js — run /setup anytime later.
```

This is a one-line hint, not a blocker. Proceed to Step 1 immediately.

### Step 1: Scan Projects

```
1. Glob projects/*/project.json
2. For each project found:
   - Read project.json
   - Check filesystem for actual assets (public/demos/*, public/audio/*)
   - Reconcile status vs reality
   - Calculate health (ready/blocked/stale/complete)
3. Sort by last updated (most recent first)
```

### Step 2: Present Options

**No projects found:**
```
No video projects found. Let's create one!

Describe the video in a sentence or two (what, for whom, where it will run, how long) —
or name a template if you already know it.
```
→ Proceed to New Project Flow (Phase 0 picks the engine and template from the description)

**One project found:**
```
Found: **my-release-video** (sprint-review)
  Phase: assets
  Progress: 2 of 5 demos recorded
  Last worked: 2 days ago

  → Resume this project
  → Start a new project
```

**Multiple projects found:**
```
Found 3 video projects:

  1. **my-release-video** (sprint-review)
     Phase: assets - 2/5 demos recorded
     Last worked: 2 days ago

  2. **product-launch** (product-demo)
     Phase: audio - voiceover needed
     Last worked: 5 days ago

  3. **tutorial-v1** (sprint-review)
     ✅ Complete
     Rendered: 2 weeks ago

Which project? (or 'new' for a new project)
```

---

## Resume Flow

When resuming a project:

### Step 1: Read State

`uv run tools/project.py status {name}` prints phase, engine, format, renders (with QA
results), approval state and the next steps; `uv run tools/project.py list` lists every project.

```
1. Read project.json
2. Read VOICEOVER-SCRIPT.md for context
3. Glob public/demos/* and public/audio/*
4. Compare to project.json expectations
```

### Step 2: Reconcile Filesystem

For each scene with `visual.asset`:
- If `status: "asset-needed"` but file exists → update to `"asset-present"`
- If `status: "ready"` but file missing → update to `"asset-missing"`, flag issue

For audio:
- Check if `public/audio/voiceover.mp3` exists
- Update `audio.voiceover.status` accordingly

### Step 3: Present Current State

```
Resuming: my-release-video (sprint-review)

## Scenes

| # | Scene | Type | Status |
|---|-------|------|--------|
| 1 | Title | title | ✅ Ready |
| 2 | Overview | overview | ✅ Ready |
| 3 | Dark Mode Demo | demo | ✅ Recorded |
| 4 | Login Flow | demo | ⬜ Needs recording |
| 5 | Stats | stats | ✅ Ready (slide) |
| 6 | Credits | credits | ✅ Ready (slide) |

## Audio

- Voiceover: ⬜ Not yet generated (script ready)
- Music: Optional

## Next Actions

1. **Record login flow demo** (Scene 4)
   Run `/record-demo` or provide external video

2. **Generate voiceover** (after demos complete)
   Run `/generate-voiceover`

Ready to record the login flow?
```

### Step 4: Update project.json

After reconciliation:
- Update any changed statuses
- Add session entry: `{ date: "YYYY-MM-DD", summary: "Resumed project" }`
- Update `updated` timestamp

### Step 5: Regenerate CLAUDE.md

Update the project's CLAUDE.md with current state (see CLAUDE.md Generation below).

---

## New Project Flow

When creating a new project:

### Phase 0: Brief → engine selection

If the user described the video (in any language), plan it instead of asking about tools:

```bash
uv run tools/engine_select.py "<the user's description>" --json
# optional hints: --platform reels|shorts|tiktok|landscape|square|portrait45 --duration 20
#                 --music-sync --footage --character --data-viz --engine <override>
```

It returns the engine, template, delivery format (size, fps, safe area, max length), duration,
the audio/render/QA plan, the reasons, and whether each tool and credential is ready. Show the
user a short summary (one line each: engine + why, template, format, duration, audio plan) and
continue unless they object. Ask only what the brief cannot tell: the brand, and whether they
want to approve a preview before the final render.

| Engine | Picked for | Template |
|--------|-----------|----------|
| `remotion` | typography, product/corporate, explainers, data viz, characters, anything with React layout | `motion-graphics` (any aspect), `product-demo` / `sprint-review` (16:9, config-driven) |
| `html` | music/beat-driven, particles, generative, canvas/WebGL, seamless loops | `html-motion` |
| `moviepy` | existing footage + AI clips, captioned shorts from stills | `concept-explainer-short` |
| `ffmpeg` | trims, cut-downs, re-encodes of existing video | none (`tools/cutdown.py`, ffmpeg skill) |

Skip Phase 0 when the user names a template.

### Phase 1: Setup

**Template Selection** (only when the user wants to choose, or Phase 0 was skipped):
```
Which template would you like to use?

| Template | Best For | Scene Types |
|----------|----------|-------------|
| Sprint Review | Internal demos, release videos | title, overview, demo, split-demo, summary, credits |
| Product Demo | Marketing, launches, features | title, problem, solution, demo, feature, stats, cta |
| Concept Explainer Short | Vertical 9:16 TikTok/Reels/Shorts explainers | hook, concept cards (Ideogram), b-roll (LTX), recap, cta |
| Motion Graphics | Reels/Shorts/landscape promos, kinetic type, stats, launches (Remotion, any aspect) | hook, stat, list, cta (+ your own), beat-snapped transitions |
| HTML Motion | Music-synced, particle/canvas/WebGL films, loops (seek(t) HTML + Playwright) | free-form timeline driven by a beat map |
```

> **Motion Graphics and HTML Motion** are created with `tools/project.py new` (Phase 4) and
> produced with the motion pipeline below ("Production Pipeline — motion films").

> **Concept Explainer Short is Python-based** (moviepy, no Remotion/npm). Its
> flow differs after scene planning: author `scenes.json` → generate visuals
> (ideogram4/ltx2 from toolkit root) → `gen_vo.py` → `gen_captions.py` →
> `build.py`. See `templates/concept-explainer-short/README.md`. Skip the
> npm-install and brand.ts steps below; preview = open `out/short.mp4`.

**Brand Selection:**

List available brands from `brands/` directory:
```
1. Read each brands/*/brand.json
2. Extract name and primary color
3. Present list with "Create new brand" option
```

```
Which brand?

  1. default - #3B82F6 (blue)
  2. digital-samba - #FF6B00 (orange)
  3. Create new brand → /brand
```

**Project Name:**
```
What should we call this project?
(This becomes the folder name, e.g., "v21-release" → projects/v21-release/)
```

### Phase 2: Content Gathering

```
What content should this video cover? You can:
- Paste release notes or bullet points
- Provide a URL (release notes, changelog, JIRA, GitHub)
- Describe what you want to show
- Any combination of the above
```

**If URL provided:**
- WebFetch the content
- Parse and summarize
- Ask clarifying questions

**Always ask:**
- "What's the main message or announcement?"
- "Who's the audience?" (internal team, customers, developers)
- "Any specific features to highlight?"
- "Anything to skip or de-emphasize?"

### Phase 3: Scene Planning

**Step 1: Propose scene breakdown**

Based on content, propose scenes:
```
Based on your input, here's a suggested scene breakdown:

  1. Title (5s) - "Version 2.1 Release"
     [SLIDE: Title with logo]

  2. Overview (15s) - Key highlights
     [SLIDE: 3 bullet points]

  3. Demo: Dark Mode (20s)
     [DEMO: Settings → toggle → show UI change]
     "One of our most requested features..."

  4. Stats (10s)
     [SLIDE: 3 features, 5 fixes]

  5. Credits (5s)
     [SLIDE: Team credits]

  Estimated total: ~55 seconds

Want to adjust any scenes?
```

**Step 2: Iterate**

Help refine:
- Add/remove scenes
- Reorder
- Adjust timing
- Change visual type

**Step 3: Confirm each scene**

| Aspect | Options |
|--------|---------|
| Type | title, overview, demo, split-demo, stats, credits, problem, solution, feature, cta |
| Visual | slide, playwright, external, screenshot |
| Narration | Draft voiceover text |
| Duration | Estimated seconds |

### Phase 4: Project Creation

**Motion Graphics / HTML Motion (and any template, for the scaffold):**

```bash
uv run tools/project.py new {name} --brief "<description>" --brand {brand} \
    [--template motion-graphics|html-motion] [--format reels] [--duration 15] \
    [--audience "..."] [--direction "..."] [--voiceover] [--approval]
```

It refuses an existing folder (projects are never overwritten), copies the template, applies the
brand (Remotion: generates `src/config/brand.ts` + `brand-motion.json` from the brand's `motion`
block; HTML: copies `brand.json`), sets the format, and writes `project.json`, `BRIEF.md`,
`SCRIPT.md`, `STORYBOARD.md`, `TIMELINE.md` and `REPRODUCE.md` plus `out/{probe,previews,final,qa}`.
`--approval` makes the final render wait for an approved preview. Then `npm install` in the
project (Remotion templates) and continue with the motion pipeline.

**Config-driven templates (sprint-review, product-demo, concept-explainer-short)** keep the
steps below:

1. **Copy template:**
   ```bash
   cp -r templates/{template}/ projects/{name}/
   ```

2. **Generate project.json:**
   Use schema from `lib/project/types.ts`:
   ```json
   {
     "name": "{name}",
     "template": "{template}",
     "brand": "{brand}",
     "created": "{ISO timestamp}",
     "updated": "{ISO timestamp}",
     "phase": "planning",
     "scenes": [...],
     "audio": {
       "voiceover": { "file": "audio/voiceover.mp3", "status": "needed" }
     },
     "estimates": { "totalDurationSeconds": N },
     "sessions": [{ "date": "YYYY-MM-DD", "summary": "Project created" }]
   }
   ```

3. **Generate brand.ts:**
   Read `brands/{brand}/brand.json` → generate `src/config/brand.ts`

4. **Write VOICEOVER-SCRIPT.md:**
   Full script with narration and asset markers

5. **Copy brand assets:**
   Logo from `brands/{brand}/assets/` to `public/images/`

6. **Generate CLAUDE.md:**
   Auto-generated project status (see below)

7. **Install dependencies:**
   ```bash
   cd projects/{name} && npm install
   ```
   (Skip for concept-explainer-short — Python template, no npm.)

### Phase 5: Asset Guidance

After creation, actively guide asset creation:

```
Project created at: projects/v21-release/

You have 2 assets to create:

  ⬜ Scene 3: Dark mode demo (20s)
     → Record with /record-demo or provide external video

  ⬜ Scene 4: Stats dashboard screenshot
     → Capture with Playwright or provide image

Which would you like to start with?
```

**Track progress:**
- Update project.json as assets complete
- Update phase when appropriate:
  - All scenes defined → `phase: "assets"`
  - All assets present → `phase: "audio"`
  - Voiceover generated → `phase: "editing"`

---

## Production Pipeline — motion films

The default for substantial work on `motion-graphics`, `html-motion` (and any Remotion film you
animate by hand). Details live in the `motion-design` skill; this is the order.

| # | Step | How |
|---|------|-----|
| 1 | Understand the brief | `BRIEF.md` (user's words, audience, platform, success criteria) |
| 2 | Visual direction | one sentence: mood, palette, type, motion character → `BRIEF.md` |
| 3 | Audience + platform | format from `lib/motion/tokens.json` (size, fps, safe area, max length) |
| 4 | Engine | Phase 0 (`engine_select.py`) — already in `project.json.engine` |
| 5 | Script + storyboard | `SCRIPT.md` (narration only), `STORYBOARD.md` (visual, motion, on-screen text, audio cue per beat) |
| 6 | Scene timeline | `TIMELINE.md`; Remotion `src/config/film.ts`, HTML `film.html` (cuts on beats) |
| 7 | Design system | brand → theme + motion tokens (`brand.json` `motion` block overrides easing/springs/stagger) |
| 8 | Audio plan | music (`music_gen.py` / own track / `sfx_synth.py track`) → `beat_map.py --drop-at` → SFX by peak → VO (`edge_voice.py` free, `voiceover.py` paid: ask first) → `audio_mix.py` master −14 LUFS |
| 9 | Build the animation | five-layer stack, token motion, `motion-design` rules |
| 10 | Representative frames | Remotion `npx remotion still … --frame=N`; HTML `html_render.mjs probe --count 12` → `out/probe/` |
| 11 | Inspect them | Read the PNGs; score the critique rubric (≥ 8 each) |
| 12 | Fix defects | then re-probe only what changed |
| 13 | Low-res preview | Remotion (motion-graphics) `./build.sh` (music → beat map → muted render → mix + mux → QA → record), other Remotion templates `npm run render:preview`; HTML `html_render.mjs draft` → `project.py next-output {name} preview` for the path |
| 14 | Verify motion, timing, audio | `uv run tools/render_qa.py <preview> --format <fmt> --audio-ref <mix>`; contact sheet + evidence strips; `project.py record {name} <file> --kind preview --qa <report.json>` |
| 15 | Approval gate | only if `approval.required`: show the preview and wait; `project.py approve {name} <file>` (until then `next-output … final` refuses) |
| 16 | Final render | Remotion: render `--muted`, then `audio_mix.py mix.json --out … --mux silent.mp4 --mux-out final.mp4` (Remotion's own AAC lands 42.7 ms late; motion-graphics: `./build.sh final`); HTML `html_render.mjs render --audio mix.m4a` (subframe motion blur, AAC copied) → `out/final/<name>-vN.mp4` (`project.py next-output {name} final`) |
| 17 | Final QA | `render_qa.py` (0 errors) + visual critique; `qc.py --render … --fix` if loudness is off |
| 18 | Deliver | `project.py record {name} <final> --kind final --qa …` (phase → complete); give the video, `REPRODUCE.md`, the QA report |

**Short path** (a sting, a single still, a quick social clip, a fix to an existing film):
brief → build → probe stills → draft → `render_qa` → final. Skip storyboard/timeline docs, no
approval gate unless asked. Never skip looking at frames or running `render_qa`.

**Never** overwrite renders (versioned `-vN` names; the renderers refuse too), never spend paid
credits (voice, music, image, GPU) without asking, and log each session with
`uv run tools/project.py log {name} "<summary>"`.

---

## CLAUDE.md Generation

Generate/update the project's CLAUDE.md after any state change:

```markdown
# Project: {name}

**Template:** {template} | **Brand:** {brand} | **Phase:** {phase}
**Last Updated:** {relative time, e.g., "2 days ago"}

## Current Status

{PHASE_DESCRIPTIONS[phase]}

## Scenes

| # | Scene | Type | Visual | Status |
|---|-------|------|--------|--------|
| 1 | Title | title | slide | ✅ Ready |
| 2 | Dark Mode Demo | demo | demos/dark-mode.mp4 | ✅ Recorded |
| 3 | Login Flow | demo | demos/login.mp4 | ⬜ Needs recording |

## Audio

- Voiceover: {status} {details}
- Music: {status}

## Next Actions

1. {Priority action based on phase and blockers}
2. {Secondary action}

## Quick Commands

```bash
cd projects/{name}
npm run studio    # Preview in browser
npm run render    # Final render
```

(For concept-explainer-short use instead: `uv run gen_vo.py`,
`uv run gen_captions.py`, `uv run build.py` — output: `out/short.mp4`.)

## Session History

{List from sessions array}

---
*Auto-generated from project.json. Do not edit manually.*
```

---

## Phase Transitions

Update `phase` automatically based on state:

| Condition | New Phase |
|-----------|-----------|
| Scenes defined, script written | `planning` → `assets` |
| All scene assets present | `assets` → `review` |
| Review approved | `review` → `audio` |
| Voiceover generated | `audio` → `editing` |
| User initiates render | `editing` → `rendering` |
| Render complete | `rendering` → `complete` |

Motion films: `project.py record` moves the phase (`editing` after a draft/preview, `complete`
after a final whose QA report has 0 errors, `rendering` otherwise); `project.py approve` records
the approval. With `approval.required`, `project.py next-output {name} final` refuses (exit 2)
until a preview is approved.

---

## Review Phase

**CRITICAL:** When all assets are present and phase is `review`, delegate to `/scene-review`.

### When Review is Triggered

When resuming a project where `phase: "review"` or transitioning from `assets` → `review`:

```
All demo assets are recorded! Time to review before generating voiceover.

Run `/scene-review` to walk through each scene in Remotion Studio.
```

**Do NOT** attempt to do review inline in `/video`. The `/scene-review` command:
- Starts Remotion Studio for visual verification
- Walks through scenes one by one
- Lets user see exactly what will render
- Tracks review status per scene

### After Review Complete

When `/scene-review` marks review as complete:
1. Phase transitions to `audio`
2. `/video` will show: "Review complete. Run `/generate-voiceover`"

---

## Integration with Other Commands

### /scene-review

When phase is `review`:
- `/video` prompts user to run `/scene-review`
- `/scene-review` handles the actual review flow
- After completion, `/scene-review` updates phase to `audio`

### /record-demo

After recording completes:
1. Move file to project's `public/demos/`
2. Update scene's `status: "asset-present"`
3. Update scene's `visual.asset` path
4. Add session entry
5. Regenerate CLAUDE.md

### /generate-voiceover

After generation:
1. Move file to project's `public/audio/`
2. Update `audio.voiceover.status: "present"`
3. Transition phase if appropriate
4. Add session entry
5. Regenerate CLAUDE.md

---

## Key Principles

1. **Scan first** - Always know what exists before asking what to do
2. **Reconcile reality** - Filesystem is truth, project.json is intent
3. **Track sessions** - Help Claude understand context across sessions
4. **Auto-generate CLAUDE.md** - Always-current human+Claude readable status
5. **Guide next action** - Never leave user wondering what's next
6. **Stay flexible** - Handle partial states, missing files, manual edits

---

## Evolution

This command evolves through use. If something's awkward or missing:

**Local improvements:**
1. Say "improve this" → Claude captures in `_internal/BACKLOG.md`
2. Edit `.claude/commands/video.md` → Update `_internal/CHANGELOG.md`
3. Share upstream → `gh pr create`

**Remote contributions:**
- Issues: `github.com/digitalsamba/claude-code-video-toolkit/issues`
- PRs welcome for new features, bug fixes, documentation

History: `/new-sprint-video` → `/new-video` → `/video` (unified with resume support)
