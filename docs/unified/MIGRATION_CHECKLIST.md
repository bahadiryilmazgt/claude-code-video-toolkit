# Migration checklist: retiring claude-remotion-skill and claude-motion-design

Retiring a source **workflow** means no longer using it: new videos are made with this toolkit
through `/video`. That is a different thing from:

- deleting the source **repository** or one of its **branches**, which would lose history and the
  historical projects that live only there;
- deleting a **conversation** or a cloud **environment**, which has no effect on code. Nothing in
  the toolkit depends on any conversation or environment.

Nothing was deleted during the integration: no repository, branch, project, conversation or
environment.

Status per item:

- **Integrated + tested**: a functional test exercised it.
- **Integrated, not tested**: present, but no functional test exercised it.
- **Provided by T**: the toolkit already had it.
- **Replaced**: a verified equivalent took its place.
- **Excluded**: left out on purpose, with the reason.
- **Not migrated**: still only in the source.
- **Future work**: planned, not done.

Commit hashes are in `SOURCE_ATTRIBUTION.md`.

## claude-remotion-skill

| Item | Branch | Status | Where now / note |
|---|---|---|---|
| `remotion-motion-graphics` SKILL.md | main | Integrated + tested | `.claude/skills/motion-design/SKILL.md` (merged with B) |
| references/motion-patterns.md | main | Integrated + tested | `references/motion-patterns.md` |
| references/design-rules.md | main | Integrated + tested | `references/design-rules.md` |
| assets/theme.ts | main | Integrated + tested | `lib/motion/tokens.json`, `brands/house-tr/brand.json` |
| Reusable components (Layers, Motion, WordReveal, Counter, Spark, KenBurns, grade, grain, vignette, mesh) | main + examples | Integrated + tested (WordReveal, Counter, LayerStack, ColorGrade, MeshGradient, Entrance/Stagger); integrated, not tested (KenBurns, Parallax, Spark); provided by T (FilmGrain, Vignette) | `lib/components` |
| Whip pan, scene exits, idle breathing | main | Integrated + tested | `lib/transitions` `whipPan`, `Entrance.tsx` |
| gen-sfx.mjs, gen-track.mjs | main | Replaced (verified) | `tools/sfx_synth.py` (Tests A, B, C, E) |
| Demo films FocusCat, SkillPromo, CodeEdit, SelfFix + demo.mp4/gif | main | Excluded | showcase content; patterns kept in motion-patterns.md |
| `.skill` packaging, build-skill.sh | main | Excluded | the toolkit discovers `.claude/skills/` directly |
| **FirstReplyWins** (Remotion source, audio script, Montserrat fonts, first-reply-wins.mp4) | `claude/gallant-pasteur-hr34lm` | Not migrated (historical project) | needs a backup before the repo is deleted |
| **CplReel** (Remotion source, Turkish VO WAVs, gen-cpl-audio.mjs, gen-vo-tr.py, cpl-reel-tr.mp4) | `claude/nice-ptolemy-0ue17r` | Not migrated (historical project) | needs a backup |
| **kids-animation-pilot** (episode source, character bible, model sheets, storyboard, Baloo 2 font, final_episode.mp4 + SRT, audio) | `claude/bold-pascal-xna8hf` | Not migrated (historical project) | needs a backup (≈ 86 MB) |
| Pilot animation helpers (easing, keyframes, noise, secondary, TalkingAnimation) | `bold-pascal` | Integrated, not tested beyond type-check | `lib/motion/*` |
| Pilot character rigs (Ada, Bip, Cloud), environment, effects | `bold-pascal` | Excluded | episode-specific IP; the method is in `references/character-animation.md` |
| Pilot lipsync.py (Rhubarb) | `bold-pascal` | Integrated + tested (synthetic line → Rhubarb visemes + 30 fps envelope) | `tools/lipsync.py`, `lib/motion/lipsync.ts` |
| Pilot voices.py (edge-tts) | `bold-pascal` | Integrated + tested (tr-TR-EmelNeural, 2.54 s line; Microsoft's free online endpoint) | `tools/edge_voice.py` |
| Pilot build_audio.py (procedural score + SFX + mix) | `bold-pascal` | Replaced (verified) | `sfx_synth.py` + `audio_mix.py` |
| Pilot qc_final.py (format, duration, frames, A/V, loudness) | `bold-pascal` | Replaced (verified) | `tools/render_qa.py` |
| Pilot check-stills.sh, make_previews.py | `bold-pascal` | Replaced (verified) | `html_render.mjs probe`, `render_qa.py` contact sheet + evidence |
| Pilot finalize.sh (copy video, AAC from WAV, embedded SRT) | `bold-pascal` | Replaced for audio (`audio_mix.py --mux`); SRT embedding not migrated | future work |
| Pilot export-srt.ts | `bold-pascal` | Not migrated | future work (`tools/captions.py` covers burned word captions) |
| Pilot check_mix_intelligibility.py, check_voices.py (faster-whisper) | `bold-pascal` | Not migrated | future work (heavy optional dependency) |
| Pilot export-cues.ts | `bold-pascal` | Replaced | `mix.json` cue sheet + render manifest cuts |
| Production pipeline + character documentation | `bold-pascal` | Integrated | `references/character-animation.md`, `/video` pipeline |

## claude-motion-design

| Item | Branch | Status | Where now / note |
|---|---|---|---|
| `motion-design` SKILL.md (motion, design, audio, QA, determinism rules) | main | Integrated + tested | `.claude/skills/motion-design/` (SKILL.md + 6 references) |
| render_template.py (Playwright, subframe blur, shutter, cut protection, draft/final, BT.709) | main | Replaced (verified, Node port) | `tools/html_render.mjs` (Test B) |
| audio_template.py (SFX by peak, drop alignment, mastering) | main | Replaced (verified) | `tools/audio_mix.py` (Tests A, B, E) |
| analyze_song.py (BPM, beats, drop) | main | Replaced (verified) | `tools/beat_map.py` (vs ground truth) |
| Film engines / `remake/core.js` (springs, camera, masks, flood, particles, grain) | main + example branches | Integrated + tested | `lib/html-engine/motion.js` (Test B) |
| remake/* (frame-locked remake of a reference video) | main | Not migrated | future work; the source stays in the repo |
| remake_qa.py | main | Replaced (generic part) | `render_qa.py` |
| mcp21_client.py (21st.dev) | main | Excluded | keyed third-party API, not video production |
| mixkit_sfx_search.py | main | Excluded | scrapes a third-party site; asset licences need checking one by one |
| svgl_logos.py, fetch_assets.py | main + examples | Excluded | one-off asset downloads; logo rights case by case |
| howseen-launch example (film.html, render.py, audio.py, assets, preview.gif) | main | Not migrated (example film) | needs a backup only if the repo is deleted (≈ 4 MB) |
| **CPL reel** (HTML film, render.mjs, vo.py, audio.py, assets, cpl-reel-final.mp4, contact.png) | `claude/amazing-lamport-4zo96t` | Not migrated (historical project) | needs a backup (≈ 38 MB) |
| **First Reply Wins** (HTML film, BRIEF.md, render.js, audio.py) | `claude/dazzling-mayer-bnizpx` | Not migrated (historical project) | needs a backup |
| ElevenLabs configuration rules (eleven_v4, stored voice settings, mp3_44100_128, Atakan house voice) and `tts_elevenlabs.py` | `claude/magical-feynman-bje5ey` | Integrated + tested offline (no paid call) | `brands/house-tr/voice.json`, `voiceover.py --stored-settings`, `references/audio-sync.md` |
| User-specific customisations (house voice, Turkish VO, palette) | all | Integrated | `brands/house-tr/` |

## Before deleting either repository (if that is ever wanted)

1. Archive the repository on GitHub, which makes it read-only, instead of deleting it. Archiving
   keeps every branch, the history and the historical projects at no cost.
2. If it must be deleted, first make a full mirror and keep it somewhere durable:
   ```bash
   git clone --mirror https://github.com/bahadiryilmazgt/claude-remotion-skill.git
   git clone --mirror https://github.com/bahadiryilmazgt/claude-motion-design.git
   ```
   A mirror holds every branch: FirstReplyWins, CplReel, kids-animation-pilot, CPL reel, First
   Reply Wins, howseen-launch, the rendered MP4s, fonts, model sheets and VO WAVs.
3. Check the mirror: `git -C <mirror> branch -a` must list all the branches in
   `SOURCE_ATTRIBUTION.md`.
4. Only then delete, if at all.

Copying the historical projects into this toolkit (for example under `examples/`) needs the
owner's explicit authorisation: the repository may be shared, and the projects carry voice
recordings, brand material and ≈ 150 MB of media.

## Not affected by retiring the workflows

- Conversations that built those projects: deleting them loses only chat history, not code.
- Cloud environments: the toolkit needs none of their settings. `uv sync` and `npm install` on a
  fresh clone are enough (Test E).
