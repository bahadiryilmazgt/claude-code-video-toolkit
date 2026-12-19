# motion-graphics

Remotion template for short, motion-first videos. Built on the toolkit's shared motion
system:

- `lib/motion` — tokens (easing, springs, durations, stagger, formats + safe areas), closed-form
  springs, keyframe tracks, beat grids
- `lib/components` — `LayerStack` (background, assets, graphics, grade, grain + vignette),
  `WordReveal`, `Counter`, `Entrance` / `Exit` / `Stagger` / `Breathe`, `Spark`, `KenBurns`,
  `MeshGradient`, `ColorGrade`, `Parallax`
- `lib/transitions` — `colorFlood`, `whipPan` plus the existing glitch / light-leak / zoom-blur set

```bash
uv run tools/project.py new my-reel --template motion-graphics --brand house-tr
cd projects/my-reel && npm install && npm run studio
./build.sh          # music -> beat map -> silent render -> mix + mux -> render_qa (half size)
./build.sh final    # the full-size, versioned final
```

or let the brief choose the engine and template:

```bash
uv run tools/project.py new my-reel --brief "15 s Instagram reel, kinetic typography, beat-synced"
```

See `CLAUDE.md` for the file map, and `docs/unified/UNIFIED_VIDEO_WORKFLOW.md` for the whole
pipeline.
