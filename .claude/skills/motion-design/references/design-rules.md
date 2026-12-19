# Design rules — colour, type, pacing, sound, anti-generic, checklist

## Colour
One base (dark or light) + **one hero colour** + one accent + neutrals, 60/30/10. The hero colour
sits on at most one element per frame and is the only thing that glows
(`0 0 60px hero/40%, 0 0 120px hero/20%`). Brand colours come from `brands/<name>/brand.json`;
Remotion picks the text colour by measured contrast (`palette()` in the motion-graphics theme),
because brands disagree on what `textDark`/`textLight` mean.

Proven palettes when no brand is given:
- Dark tech: base `#0A0A0F`, hero `#7C3AED`, accent `#22D3EE`, ink `#F4F4F5` (the toolkit default, `brands/house-tr`)
- Warm editorial: base `#FAF7F2`, hero `#D97757`, ink `#1F1E1B`
- Warm premium: base `#1A120B`, hero `#E8A33D`, accent `#F4E9DA`
- Clean light: base `#F7F5F2`, ink `#1A1A1A` + one saturated accent

Banned: rainbow gradients, glowing chrome, more than one glowing element, a centred title on a
generic gradient, colours sampled from nowhere. Grade photos with a continuous per-pixel formula
(hue thresholds blotch JPEG blocks).

## Type
- Hero: a display face (brand font; else Clash Display / Cabinet Grotesk / General Sans / Satoshi
  from Fontshare, or a Google variable font), weight 600–800, tracking −0.03 em, leading ~1.05.
- Size at 1080 wide: 9:16 hero 110–150 px, body 40–56 px; 16:9 at 1920: hero 100–160 px.
  Check readability at 360 px wide (the phone test in the critique sheets).
- One highlighted word per headline (hero colour, underline, or a pill 5 frames after it lands).
- Numbers: tabular figures, animated counters.
- Load fonts locally (`@font-face` + `staticFile`, or `public/fonts/`) so renders never depend
  on the network. Default system fonts are a fingerprint of generated video.

## Scene architecture
```
0.0–1.5 s  HOOK     boldest visual + claim; first motion within 0.5 s (token pacing.firstMotionWithin)
1.5–3.0 s  CONTEXT  one line, one visual, still moving
body       3–4 beats: HIT -> hold -> build -> HIT; a new element every <= 3 s
payoff     the result / number / demo: biggest animation of the film
CTA        one action, calm, glow on the CTA word; the final hold
```
- At least 3 holds per video (stillness of the subject, micro motion alive).
- 5 s logo sting: mark in (0–0.8 s) → wordmark (0.6–1.8 s) → tagline (2–3.5 s) → breathe → exit (last 0.5 s).
- Formats: write scenes against a layout (safe area + unit relative to the short side) and render
  9:16, 16:9, 1:1, 4:5 from the same timeline; reframe, never crop type.
- Director's brief before code for anything substantial: duration, master format, deliverables,
  one-line promise, audience, channel, **a named reference style** ("Linear launch", "Apple
  bumper", never "premium modern"), states with timestamps, layer list, sound plan.

## Anti-generic rules
- One accent colour; one focus moves at a time; one visual system start to end — transform
  rather than cut where you can.
- Springs ζ ≥ 0.72, tiny overshoot, never cartoon bounce (mascots excepted).
- No emoji icons, no lorem ipsum, no gratuitous 3D flips, no ambient particles in a brand film.
- **Silent one-sentence test**: someone watching muted can summarise it in one sentence.
- Fight the fingerprint: always the brand font; on 9:16 talking heads keep speaker bottom, one
  graphic top, captions — nothing else.

## Truth
- `facts.md` (or the brief) holds every number with its source and date; no source, no number.
- Illustrative content says so on screen ("Example data", "Illustration").
- Real product only: capture the real UI or rebuild it from its source (`synthetic-ui-demo`
  skill); never invent screens or features.
- Captions and post copy stay true ("made in 10 minutes" only if it was).

## Sound
- Pick the music first when possible; cuts on beats (`framesPerBeat = fps·60/BPM`), the drop on
  the key visual moment (flood, logo, reveal).
- Entrance hits: the SFX peak lands on the visual hit (place by peak with `audio_mix.py`; a
  whoosh starts ~0.2 s earlier by itself). Riser ends on the cut, impact on it.
- Music under VO ducked ~9 dB; master −14 LUFS integrated, −1 dBTP.
- Minimal premium sound: a handful of soft hits; remove anything loud or out of place.

## Render settings
- Masters: h264 CRF 16, BT.709 tagged, `+faststart`, AAC 256k.
- Remotion: `Config.setColorSpace('bt709')` + `setPixelFormat('yuv420p')` (the motion-graphics
  template does this); `--image-format png` for heavy transparency/blur stacks.
- Review suspicious motion at 0.25× speed.

## Pre-delivery checklist
- [ ] No linear easing except constant-velocity motion; every interpolate clamped
- [ ] Entrances 2–3 properties, staggered; exits animated and faster
- [ ] Five-layer stack; one hero colour per frame; brand font on heroes; px gaps around big type
- [ ] ≥ 3 holds, nothing frozen except the final hold; a new element every ≤ 3 s; hook ≤ 1.5 s
- [ ] Every still has Ken Burns; fast moves have motion blur; text never blurred
- [ ] Text inside the format's safe area; readable at 360 px wide
- [ ] Numbers sourced or labelled; captions true
- [ ] Cuts on beats, drop on the key moment, SFX on hits, −14 LUFS / −1 dBTP
- [ ] Probed, drafted, `render_qa.py` 0 errors, contact sheet and evidence frames inspected,
      issues fixed and re-rendered, final recorded in project.json
