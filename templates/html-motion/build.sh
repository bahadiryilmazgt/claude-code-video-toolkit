#!/usr/bin/env bash
# Rebuild this film end to end: music -> beat map -> mix -> draft -> final -> QA.
# Every step is free and offline (numpy + ffmpeg + Chromium). Put your own track at
# audio/music.wav to skip the generated one. Extra args go to the final render, e.g.
#   ./build.sh --subframes 8 --shutter 0.5
# The toolkit root is found by walking up to tools/html_render.mjs (or TOOLKIT_ROOT=...).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${TOOLKIT_ROOT:-}"
if [ -z "$ROOT" ]; then
  d="$HERE"; while [ "$d" != "/" ] && [ ! -f "$d/tools/html_render.mjs" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
[ -f "$ROOT/tools/html_render.mjs" ] || { echo "toolkit root not found: set TOOLKIT_ROOT" >&2; exit 1; }
cd "$ROOT"
DROP="${DROP:-4.0}"

[ -f "$HERE/audio/music.wav" ] || uv run tools/sfx_synth.py track --bpm 120 --duration 8 --drop-at "$DROP" --style drive --out "$HERE/audio/music.wav"
uv run tools/beat_map.py "$HERE/audio/music.wav" --drop-at "$DROP" --out "$HERE/beatmap.json" --md "$HERE/BEATMAP.md"
uv run tools/audio_mix.py "$HERE/mix.json" --out "$HERE/audio/mix.m4a"
node tools/html_render.mjs draft "$HERE/film.html" --overwrite
node tools/html_render.mjs render "$HERE/film.html" "$@"
OUT="$(ls -t "$HERE"/out/film*.mp4 | grep -v -e '\.draft' | head -1)"
uv run tools/render_qa.py "$OUT" --audio-ref "$HERE/audio/mix.m4a"
