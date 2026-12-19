# Audio and sync

Everything here is free and offline unless marked **paid**.

## 1. Music and the beat map

```bash
uv run tools/beat_map.py song.mp3 --fps 30 --drop-at 4.0 --out beatmap.json --md BEATMAP.md
```
- Tempo: log-band spectral flux → autocorrelation with a 120 BPM prior → Ellis DP beat tracker,
  then a low-band **phase check** (half-beat shift) and a half-time **octave check**
  (kicks between beats ⇒ double the tempo).
- **Drop**: the biggest band-energy jump *into* the loud section (2 bars before vs 1 after,
  every beat a candidate, ≥ 1 bar of context), refined to the sharpest 1-beat low-band jump
  within ±1 bar, then to 20 ms. Downbeats are phased from the drop. **Never trust an auto grid's
  bar 1 as the drop.**
- `--drop-at T` aligns: `songStart = drop_in_song − T`; if negative, the music enters
  `musicDelay` seconds into the film. `alignment` is written into the JSON and both
  `fromBeatMap()` (Remotion) and `beatGrid()` (HTML) shift beats into film time.
- Warnings: `tempoConfidence < 0.2` (weak pulse: ambient beds), drop confidence < 0.25, no drop.
  Measured on synthetic ground truth: beat recall 1.0 and drop error ≤ 3 ms on 75–174 BPM
  tracks; an ambient bed with one kick per bar gets the wrong tempo (flagged by the warning).
- No track? `uv run tools/sfx_synth.py track --bpm 120 --duration 8 --drop-at 4 --style drive --out music.wav`
  (deterministic, with a `.beats.json` ground truth). Or `tools/music_gen.py` (ACE-Step).
- Tempo character: 60–80 BPM regal, 90–110 smooth, 115–123 confident, > 125 hype.
- The drop detector needs about a bar of loud-section context *before* the drop as well
  (≈ 0.9 bar of lead-in): a song whose drop sits in its first second is reported as "no drop".
  To land a drop early in the *film*, keep the song's own lead-in and align it instead
  (`--drop-at 1.5` on a song that drops at 4.0 starts the song 2.5 s in). `sfx_synth track
  --drop-at` below `--drop-bar` bars makes a pickup bar instead of failing.

## 2. SFX

```bash
uv run tools/sfx_synth.py list
uv run tools/sfx_synth.py kit --out public/audio/sfx       # whoosh, pop, tick, click, thump, impact, riser, shimmer, …
```
**Place every SFX by its measured peak** (argmax |s|), not by its file start: a whoosh peaks
~0.2 s in, a riser at its end. Keystrokes follow the typing rhythm; counters get a soft tick.

## 3. The mix (`tools/audio_mix.py`)

```json
{
  "duration": 8.0, "fps": 30,
  "music": { "file": "audio/music.wav", "gainDb": -3, "alignDrop": { "filmTime": 4.0, "beatmap": "beatmap.json" } },
  "voiceover": [ { "file": "audio/vo/01.mp3", "at": 0.4 } ],
  "duck": { "amountDb": -9, "attack": 0.08, "release": 0.35 },
  "sfx": [ { "synth": "riser", "hit": 4.0, "align": "end", "duration": 1.6 },
           { "synth": "impact", "hit": 4.0 }, { "file": "sfx/pop.wav", "frame": 135 } ],
  "master": { "lufs": -14, "truePeak": -1.0 }
}
```
```bash
uv run tools/audio_mix.py mix.json --out audio/mix.m4a [--stems stems/] [--mux video.mp4 --mux-out final.mp4]
```
Paths are relative to the cue sheet. Master = gain + 4× oversampled true-peak limiter, then the
**encoded** file is measured and corrected (lossy encoding raises true peak): measured
−14.1 to −14.3 LUFS / −1.0 to −1.1 dBTP across wav, m4a and mp3. A report (`<out>.mix.json`)
lists every cue with its measured peak offset.

Pitfalls: never decode with `-ac 1` for peak checks (ffmpeg's downmix inflates peaks); ffmpeg's
mono→stereo upmix drops 3 dB (`audio_mix` duplicates mono instead).

## 4. Voice

| Option | Cost | Use |
|---|---|---|
| `tools/edge_voice.py` (edge-tts, `uv sync --extra edge`) | free, no key; unofficial endpoint, no SLA | drafts, kids/character voices, Turkish `tr-TR-EmelNeural` / `tr-TR-AhmetNeural`; writes `captions.json` + `words.json` from word boundaries; `--shift` pitch/formant shift (rubberband) for characters |
| `tools/qwen3_tts.py` / `voiceover.py --provider qwen3` | self-hosted GPU (RunPod/Modal billing) | clone voices without per-character fees |
| `tools/voiceover.py` (ElevenLabs) | **paid** credits | final narration |
| `tools/voiceover.py --provider 60db` | **paid** | alternative cloud TTS |

**Ask before spending paid credits** (voice, music, images, GPU). Test a paid voice with one
short sentence and one voice before generating a whole script.

### House ElevenLabs rules (brand `house-tr`)
- Voice **Atakan** (`e9a1KJ0kRpwPORrz92UT`), model **`eleven_v4`**, output `mp3_44100_128`.
- **No `voice_settings`**: the voice's stored settings are used (`"voiceSettings": "stored"` in
  `brands/house-tr/voice.json`, or `--stored-settings`). Do not go back to
  `eleven_multilingual_v2` with stability 0.85: it produced flat, robotic Turkish.
- Expressive delivery comes from the v4 model and audio tags in the text, not from sliders.
- Free-tier ElevenLabs output needs attribution and is not licensed for commercial use; a
  `402 paid_plan_required` is a plan limit, not a bug: tell the user, do not retry.
- Dry run first: `uv run tools/voiceover.py --brand house-tr --scene-dir … --dry-run --json`.

## 5. Sync rules
- Audio-anchored timelines: generate VO first, read its real durations, anchor visuals to them
  (`TIMELINE.md` is the source of truth; see CLAUDE.md "Audio-Anchored Timelines").
- Visual hits land on the SFX peak; transitions: riser into the cut, impact on it.
- Reveals may shift ≤ 0.15 s (small entrances ≤ 0.10 s) to snap onto a beat (`beats.snap`).
- Captions light a word on its start frame, never before.
- Remotion delivers its own AAC 42.7 ms late (see motion-patterns §12): render `--muted` and
  `--mux` the mix; `html_render.mjs --audio` already stream-copies an AAC mix.
- After mux, `render_qa.py --audio-ref mix.m4a` cross-correlates the delivered audio against the
  mix (offset in ms) and compares visual hits with audio onsets.

## 6. Lip sync (characters)

```bash
uv run tools/lipsync.py --manifest lines.json --out src/generated/lipsync.json --fps 30
```
Rhubarb Lip Sync 1.13 (MIT) is downloaded once to `tools/.bin/` (gitignored); `--rhubarb PATH`
to use your own, `--envelope-only` without it. Output per line: duration, viewer cues
`[start, end, viseme]` (A–H, X) and a per-frame loudness envelope. Pass the line text
(`text` in the manifest) for much better recognition. In Remotion: `mouthAt(line, t)` →
`VISEMES` mouth shapes (see `character-animation.md`).
