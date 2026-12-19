#!/usr/bin/env bash
# Rebuild this film end to end, free and offline:
#   music -> beat map -> silent render -> mix + mux -> render_qa -> project.py record
#
#   ./build.sh            # preview: half size, out/previews/ (versioned)
#   ./build.sh final      # full size, out/final/ (versioned; refused while an --approval gate is open)
#   ./build.sh final --crf=16          # extra args go to `remotion render`
#
# Why muted + mux: Remotion writes its AAC track 2048 samples (42.7 ms) late (the encoder's priming
# is not trimmed), so sound would trail picture. The film renders muted and tools/audio_mix.py puts
# the mix on with a stream copy: sample-aligned, and the master's true peak is not re-encoded.
# Put your own song at public/audio/music/music.wav to skip the generated one (DROP = the film
# time its drop must land on; it must be on a cut — see mix.json).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${TOOLKIT_ROOT:-}"
if [ -z "$ROOT" ]; then
  d="$HERE"; while [ "$d" != "/" ] && [ ! -f "$d/tools/render_qa.py" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
[ -f "$ROOT/tools/render_qa.py" ] || { echo "toolkit root not found: set TOOLKIT_ROOT" >&2; exit 1; }
KIND="${1:-preview}"; [ $# -gt 0 ] && shift
case "$KIND" in preview|final) ;; *) echo "usage: ./build.sh [preview|final] [remotion render args]" >&2; exit 2;; esac
COMP="${COMP:-MotionGraphics}"
DROP="${DROP:-3.0}"
MUSIC="$HERE/public/audio/music/music.wav"
NAME="$(basename "$HERE")"; BASE="$(dirname "$HERE")"
cd "$ROOT"

[ -d "$HERE/node_modules" ] || (cd "$HERE" && npm install --no-audit --no-fund)
mkdir -p "$(dirname "$MUSIC")"
[ -f "$MUSIC" ] || uv run tools/sfx_synth.py track --bpm 120 --duration 18 --drop-at 6.0 --style drive --out "$MUSIC"   # covers the film from songStart
uv run tools/beat_map.py "$MUSIC" --drop-at "$DROP" --fps 30 --out "$(dirname "$MUSIC")/beatmap.json" --md "$HERE/BEATMAP.md"

if [ -f "$HERE/project.json" ]; then
  OUT="$(uv run tools/project.py --base "$BASE" next-output "$NAME" "$KIND")"   # never overwrites
else
  mkdir -p "$HERE/out"; OUT="$HERE/out/$KIND.mp4"
fi
SILENT="${OUT%.mp4}.silent.mp4"
ARGS=(--muted --log=error)
[ "$KIND" = preview ] && ARGS+=(--scale=0.5)
(cd "$HERE" && npx remotion render "$COMP" "$SILENT" "${ARGS[@]}" "$@")
uv run tools/audio_mix.py "$HERE/mix.json" --out "$HERE/public/audio/mix.m4a" --mux "$SILENT" --mux-out "$OUT"
rm -f "$SILENT"

QA="$(dirname "$OUT")/qa/$(basename "${OUT%.mp4}")"
FMT=()
if [ "$KIND" = final ] && [ -f "$HERE/project.json" ]; then
  F="$(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1])).get("format") or "")' "$HERE/project.json")"
  [ -n "$F" ] && FMT=(--format "$F")
fi
set +e
uv run tools/render_qa.py "$OUT" --audio-ref "$HERE/public/audio/mix.m4a" --out-dir "$QA" ${FMT[@]+"${FMT[@]}"}
QA_EXIT=$?
set -e
[ -f "$HERE/project.json" ] && uv run tools/project.py --base "$BASE" record "$NAME" "$OUT" --kind "$KIND" --qa "$QA/report.json"
echo "-> $OUT   (QA: $QA/contact_sheet.png — open it, then the evidence frames)"
exit $QA_EXIT
