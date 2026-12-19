# Source attribution

The motion-design integration adapts code and rules from two MIT-licensed repositories. Nothing
from them is needed at runtime: the toolkit carries its own adapted copies (checked by
`tests/integration/test_e_fresh/run_test_e.py` on a fresh clone). Files that adapt source code
say so in their header and point here.

## Licences

Both sources are MIT. MIT requires the copyright and permission notice to be kept with
substantial portions of the software; the notices are reproduced below.

### claude-remotion-skill

- Repository: https://github.com/bahadiryilmazgt/claude-remotion-skill (a fork of
  `haidrrrry/claude-remotion-skill`)
- Licence: MIT, `Copyright (c) 2025 haidrrrry`

### claude-motion-design

- Repository: https://github.com/bahadiryilmazgt/claude-motion-design
- Licence: MIT, `Copyright (c) 2026 Howseen AI (Raphaël Aubry)`

```
MIT License

Copyright (c) 2025 haidrrrry                                (claude-remotion-skill)
Copyright (c) 2026 Howseen AI (Raphaël Aubry)               (claude-motion-design)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Third-party tools the adapted code calls but does not bundle: Rhubarb Lip Sync (MIT, downloaded
by the user, used by `tools/lipsync.py`), edge-tts (LGPL-3.0, optional extra `edge`), Playwright
(Apache-2.0), FFmpeg (LGPL/GPL build of the host system), numpy (BSD-3-Clause).

## Commits inspected

Every branch of both repositories was read; nothing was written to either.

| Repository | Branch | Commit | What is on it |
|---|---|---|---|
| claude-remotion-skill | `main` | `3041fc95954ff1eec85c7d9d1372ecb8fc7e7d70` | `remotion-motion-graphics` skill (SKILL.md, references/motion-patterns.md, references/design-rules.md, assets/theme.ts), examples (FocusCat, SkillPromo, CodeEdit, SelfFix), gen-sfx/gen-track scripts |
| claude-remotion-skill | `claude/festive-goldberg-ypx3id` | `8f73c6f` | merged into `main` as PR #1 |
| claude-remotion-skill | `claude/bold-pascal-xna8hf` | `6f21ca3d5182d8d92738a7d0fa9fe9e38703615d` | `kids-animation-pilot` (3-minute Turkish episode "Bulutun Peşinde!": character bible, production pipeline, lip sync, procedural audio, QC scripts, `final_episode.mp4`, Baloo 2 font) |
| claude-remotion-skill | `claude/gallant-pasteur-hr34lm` | `aa81409731aaae9e42381315ce6b6841733036e1` | FirstReplyWins (Remotion), `gen-firstreply-audio.mjs`, `first-reply-wins.mp4` |
| claude-remotion-skill | `claude/nice-ptolemy-0ue17r` | `050dddd57e84c60afde3e2fcb27b09be2d48b28f` | CplReel (Remotion, Turkish VO), `gen-cpl-audio.mjs`, `gen-vo-tr.py`, `cpl-reel-tr.mp4` |
| claude-motion-design | `main` | `3d90d349ef3fdde9b7e89de4df4a2159c9e8697f` | `motion-design` skill (SKILL.md, render_template.py, audio_template.py, analyze_song.py, remake/*, mcp21_client.py, mixkit_sfx_search.py, svgl_logos.py), howseen-launch example |
| claude-motion-design | `claude/amazing-lamport-4zo96t` | `e7b08ff9bddc8ef2f1ec49ba21fac046374158df` | CPL reel (HTML film, `render.mjs`, `vo.py`, `audio.py`, `cpl-reel-final.mp4`) |
| claude-motion-design | `claude/dazzling-mayer-bnizpx` | `02a40f0cb16e7419271f7ccfa20ffd6f64b407f7` | First Reply Wins (HTML film, BRIEF.md, `render.js`, `audio.py`) |
| claude-motion-design | `claude/magical-feynman-bje5ey` | `fc3e3741b3020618a78f28e9717f63fb23c2abcd` | CLAUDE.md with the house ElevenLabs rules, `scripts/tts_elevenlabs.py` |

## What was adapted, and where it lives now

| Toolkit file | Adapted from |
|---|---|
| `.claude/skills/motion-design/SKILL.md` | A: `remotion-motion-graphics/SKILL.md`; B: `skill/motion-design/SKILL.md` (merged, conflicts resolved) |
| `.claude/skills/motion-design/references/motion-patterns.md` | A: `references/motion-patterns.md`; B: SKILL.md motion rules |
| `.claude/skills/motion-design/references/design-rules.md` | A: `references/design-rules.md`; B: SKILL.md design and critique rules |
| `.claude/skills/motion-design/references/html-engine.md` | B: SKILL.md §9 (determinism, seek(t)), `render_template.py`, `remake/core.js` |
| `.claude/skills/motion-design/references/audio-sync.md` | B: SKILL.md audio rules, `audio_template.py`, `analyze_song.py`; B (`magical-feynman`): CLAUDE.md ElevenLabs rules |
| `.claude/skills/motion-design/references/qa-and-critique.md` | B: SKILL.md §8-9 QA, `remake/remake_qa.py`; A: `kids-animation-pilot/scripts/qc_final.py`, `check-stills.sh` |
| `.claude/skills/motion-design/references/character-animation.md` | A (`bold-pascal`): `production_pipeline.md`, `character_bible.md`, `src/animation/*`, `scripts/lipsync.py` |
| `lib/motion/tokens.json`, `tokens.ts`, `easing.ts` | A: `assets/theme.ts`, pilot `animation/easing.ts`; B: `remake/core.js` easing set |
| `lib/motion/spring.ts` | B: closed-form `step(tau, f, z)` of the film engines; A: spring presets |
| `lib/motion/keyframes.ts`, `noise.ts`, `secondary.ts`, `lipsync.ts` | A: pilot `animation/keyframes.ts`, `noise.ts`, `secondary.ts`, `TalkingAnimation.ts`; B: `kf()`, `rand()` in `remake/core.js` |
| `lib/motion/beat.ts` | B: beat map rules; A: `B(beats)` helper of the FirstReplyWins theme |
| `lib/components/{Entrance,WordReveal,Counter,Spark,KenBurns,ColorGrade,MeshGradient,LayerStack,Parallax}.tsx` | A: motion-patterns §4-§14 and the examples' `Layers.tsx` / `Motion.tsx`; B: masked word rise, drifting-blob background, log-space camera |
| `lib/transitions/presentations/color-flood.tsx` | B: flood rule (SKILL.md §2) |
| `lib/transitions/presentations/whip-pan.tsx` | A: motion-patterns §14 |
| `lib/html-engine/motion.js` | B: `remake/core.js` and the film engines of the example films; A: theme tokens |
| `tools/html_render.mjs` | B: `render_template.py`, cpl-reel `render.mjs`, first-reply-wins `render.js` |
| `tools/render_qa.py` | B: `render_template.py` pop/loop checks, SKILL.md QA rules, `remake_qa.py`; A: `qc_final.py` |
| `tools/beat_map.py` | B: `analyze_song.py` |
| `tools/audio_mix.py` | B: `audio_template.py`; A: pilot `build_audio.py` |
| `tools/sfx_synth.py` | A: `examples/scripts/gen-sfx.mjs`, `gen-track.mjs`, pilot procedural sound design; B: synthesised-SFX recipe |
| `tools/lipsync.py` | A: pilot `scripts/lipsync.py` |
| `tools/edge_voice.py` | A: pilot `scripts/voices.py`; B: cpl-reel `vo.py` |
| `tools/voiceover.py` (`--stored-settings`, brand `model`) | B (`magical-feynman`): CLAUDE.md ElevenLabs rules, `scripts/tts_elevenlabs.py` |
| `brands/house-tr/` | A: `assets/theme.ts` neutral palette; A/B: the house voice rules |
| `templates/motion-graphics/` | A: SKILL.md scene recipes and examples; B: beat-snapped cuts |
| `templates/html-motion/` | B: the example films (film.html + audio + render) |

`tools/engine_select.py`, `tools/project.py`, the two benchmark runners and the regression and
fresh-clone runners are new code written for this integration.

## Not copied (kept in the source repositories)

Historical productions and their media are user projects, not toolkit code, and were not copied
into this repository: FirstReplyWins and CplReel (both repositories), `kids-animation-pilot`
(including `final_episode.mp4`, the model sheets, storyboard and the Baloo 2 font), the
howseen-launch example, and every rendered MP4/GIF. See `MIGRATION_CHECKLIST.md` for what still
needs a separate backup.
