#!/usr/bin/env python3
"""
Free neural voiceover with word timings — no API key, no credits (edge-tts).

    uv sync --extra edge
    uv run tools/edge_voice.py --text "Merhaba dünya" --out vo.mp3            # + vo.captions.json
    uv run tools/edge_voice.py --scene-dir public/audio/scenes                 # every <name>.txt -> <name>.mp3
    uv run tools/edge_voice.py --lines lines.json --out-dir public/audio/vo    # character lines
    uv run tools/edge_voice.py --list-voices --lang tr

Voices are Microsoft Edge "read aloud" neural voices (tr-TR-EmelNeural, tr-TR-AhmetNeural,
en-US-..., 400+). Every file gets a sibling `<name>.captions.json` in the same word-level
`Caption[]` shape tools/captions.py writes, so the shared <Captions> component and
lib/motion/lipsync.ts work without a transcription step, and `<name>.words.json`
({w, t, d} per word, seconds) for beat/word-anchored animation.

Character voices: `--shift 1.1` raises pitch AND formants with ffmpeg's rubberband
filter (a child, a robot) — edge's own `--pitch` only moves pitch.

lines.json: {"defaults": {"voice": "tr-TR-EmelNeural", "rate": "+6%"},
             "lines": [{"id": "l1", "text": "...", "voice"?, "rate"?, "pitch"?, "shift"?}]}

Limits, honestly: this uses the public endpoint behind Edge's read-aloud feature, not
a contracted API — free and good, but with no SLA, and its terms do not clearly cover
commercial redistribution. For client deliverables or a cloned/house voice use
tools/voiceover.py (ElevenLabs / Qwen3 / 60db). Text is sent to Microsoft.

Adapted from claude-remotion-skill (kids-animation-pilot scripts/voices.py) and
claude-motion-design (examples/cpl-reel vo.py).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import ssl
import subprocess
import sys
from pathlib import Path

DEFAULT_VOICE = "tr-TR-EmelNeural"


def _ssl_fix() -> None:
    """Behind a TLS-intercepting proxy, trust the CA bundle the environment points at."""
    import edge_tts.communicate as c

    ca = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    if ca and os.path.exists(ca) and hasattr(c, "_SSL_CTX"):
        c._SSL_CTX = ssl.create_default_context(cafile=ca)


async def synth(text: str, voice: str, rate: str, pitch: str, out: Path) -> list[dict]:
    import edge_tts

    com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary",
                               proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"))
    audio, words = bytearray(), []
    async for m in com.stream():
        if m["type"] == "audio":
            audio += m["data"]
        elif m["type"] == "WordBoundary":
            words.append({"w": m["text"], "t": round(m["offset"] / 1e7, 3), "d": round(m["duration"] / 1e7, 3)})
    if not audio:
        raise RuntimeError("no audio returned")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(audio))
    return words


def shift_voice(path: Path, shift: float) -> None:
    tmp = path.with_suffix(".shift" + path.suffix)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-af",
                    f"rubberband=pitch={shift}:formant=shifted:transients=smooth", str(tmp)], check=True)
    tmp.replace(path)


def duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def write_sidecars(audio: Path, words: list[dict]) -> None:
    caps = [{"text": (" " if i else "") + w["w"], "startMs": int(w["t"] * 1000), "endMs": int((w["t"] + w["d"]) * 1000),
             "timestampMs": int((w["t"] + w["d"] / 2) * 1000), "confidence": 1}
            for i, w in enumerate(words)]
    audio.with_suffix(".captions.json").write_text(json.dumps(caps, ensure_ascii=False, indent=1))
    audio.with_suffix(".words.json").write_text(json.dumps(words, ensure_ascii=False, indent=1))


async def run_jobs(jobs: list[dict], retries: int = 4) -> list[dict]:
    res = []
    for j in jobs:
        for attempt in range(retries):
            try:
                words = await synth(j["text"], j["voice"], j["rate"], j["pitch"], j["out"])
                break
            except Exception as e:  # noqa: BLE001 - network: retry with backoff
                if attempt == retries - 1:
                    raise RuntimeError(f"{j['out'].name}: {e}") from e
                await asyncio.sleep(2 ** attempt)
        if j.get("shift") and abs(j["shift"] - 1) > 1e-3:
            shift_voice(j["out"], j["shift"])
            # rubberband keeps timing: word times stay valid
        write_sidecars(j["out"], words)
        d = duration(j["out"])
        wpm = round(len(j["text"].split()) / d * 60) if d else None
        res.append({"file": str(j["out"]), "voice": j["voice"], "seconds": round(d, 3), "words": len(words), "wpm": wpm})
        print(f"  {j['out'].name:<28} {d:6.2f}s  {len(words):3d} words  {wpm} wpm  ({j['voice']})", file=sys.stderr)
    return res


async def list_voices(lang: str | None) -> None:
    import edge_tts

    vs = await edge_tts.list_voices()
    for v in sorted(vs, key=lambda v: v["ShortName"]):
        if lang and not v["Locale"].lower().startswith(lang.lower()):
            continue
        print(f"  {v['ShortName']:<36} {v['Gender']:<7} {v['Locale']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Free neural TTS (edge-tts) with word timings and caption sidecars")
    ap.add_argument("--text")
    ap.add_argument("--out", help="output audio for --text (.mp3)")
    ap.add_argument("--scene-dir", help="synthesise every <name>.txt here to <name>.mp3")
    ap.add_argument("--lines", help="lines.json with per-line voice settings")
    ap.add_argument("--out-dir", help="output folder for --lines (default: beside lines.json)")
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--rate", default="+0%", help="e.g. +8%%")
    ap.add_argument("--pitch", default="+0Hz", help="e.g. +6Hz")
    ap.add_argument("--shift", type=float, default=1.0, help="pitch+formant shift ratio (rubberband), e.g. 1.1")
    ap.add_argument("--force", action="store_true", help="regenerate files that exist")
    ap.add_argument("--list-voices", action="store_true")
    ap.add_argument("--lang", help="filter --list-voices, e.g. tr")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    try:
        _ssl_fix()
    except ImportError:
        print("Error: edge-tts is not installed: uv sync --extra edge", file=sys.stderr)
        return 1
    if a.list_voices:
        asyncio.run(list_voices(a.lang))
        return 0

    base = {"voice": a.voice, "rate": a.rate, "pitch": a.pitch, "shift": a.shift}
    jobs: list[dict] = []
    if a.text:
        if not a.out:
            ap.error("--text needs --out")
        jobs.append({**base, "text": a.text, "out": Path(a.out)})
    if a.scene_dir:
        for txt in sorted(Path(a.scene_dir).glob("*.txt")):
            out = txt.with_suffix(".mp3")
            if out.exists() and not a.force:
                continue
            jobs.append({**base, "text": txt.read_text().strip(), "out": out})
    if a.lines:
        lp = Path(a.lines)
        spec = json.loads(lp.read_text())
        d = {**base, **spec.get("defaults", {})}
        od = Path(a.out_dir) if a.out_dir else lp.parent
        for ln in spec["lines"]:
            out = od / f"{ln['id']}.mp3"
            if out.exists() and not a.force:
                continue
            jobs.append({**d, **{k: v for k, v in ln.items() if k in ("voice", "rate", "pitch", "shift")},
                         "text": ln["text"], "out": out})
    if not jobs:
        print("Nothing to do (files exist? use --force)", file=sys.stderr)
        return 0
    try:
        res = asyncio.run(run_jobs(jobs))
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"success": True, "files": res}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
