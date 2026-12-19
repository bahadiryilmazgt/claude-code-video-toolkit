#!/usr/bin/env python3
"""
Lip-sync data for 2D characters: Rhubarb visemes (A-H, X) + a per-frame loudness
envelope for every dialogue line, as the JSON lib/motion/lipsync.ts `mouthAt()` reads.

    uv run tools/lipsync.py public/audio/lines/*.wav --fps 30 --out src/generated/lipsync.json
    uv run tools/lipsync.py vo.mp3 --envelope-only                 # no Rhubarb: robot/screen mouths
    uv run tools/lipsync.py --manifest dialogue.json --fps 24 --out lipsync.json

Rhubarb Lip Sync (MIT, Daniel S. Wolf) runs its language-independent `phonetic`
recogniser, so it works for Turkish and any other language. It is downloaded once
(~25 MB) into tools/.bin/ (gitignored) from its GitHub release; pass --rhubarb PATH to
use an installed copy, or --envelope-only to skip it. With no Rhubarb and no network
the tool falls back to the envelope only and says so.

`--manifest` takes {"lines": [{"id": "...", "file": "...", "duration"?: s}]}; file
paths are relative to the manifest. Without it, each audio file is one line, keyed
by its file stem.

Adapted from claude-remotion-skill (kids-animation-pilot scripts/lipsync.py).
"""
from __future__ import annotations

import argparse
import io
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

BIN = Path(__file__).resolve().parent / ".bin"
VERSION = "1.13.0"
ASSET = {"Linux": "Linux", "Darwin": "macOS", "Windows": "Windows"}


def rhubarb_path(explicit: str | None, download: bool) -> Path | None:
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    found = shutil.which("rhubarb")
    if found:
        return Path(found)
    osname = ASSET.get(platform.system())
    if not osname:
        return None
    exe = BIN / f"Rhubarb-Lip-Sync-{VERSION}-{osname}" / ("rhubarb.exe" if osname == "Windows" else "rhubarb")
    if exe.exists():
        return exe
    if not download:
        return None
    url = (f"https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v{VERSION}/"
           f"Rhubarb-Lip-Sync-{VERSION}-{osname}.zip")
    try:
        print(f"Downloading Rhubarb Lip Sync {VERSION} ({osname}) -> {BIN}", file=sys.stderr)
        data = urllib.request.urlopen(url, timeout=120).read()
        BIN.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(io.BytesIO(data)).extractall(BIN)
        exe.chmod(0o755)
        return exe
    except (OSError, zipfile.BadZipFile) as e:
        print(f"  Rhubarb download failed ({e}); falling back to the envelope only", file=sys.stderr)
        return None


def decode_mono(path: Path, sr: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4").astype(np.float64)


def envelope(x: np.ndarray, sr: int, fps: float) -> list[float]:
    """RMS per video frame, normalised to the line's 95th percentile, 0..1."""
    hop = sr / fps
    n = int(np.ceil(len(x) / hop))
    env = np.array([np.sqrt(np.mean(x[int(i * hop):int(min(len(x), (i + 1) * hop))] ** 2) + 1e-12) for i in range(n)])
    env = env / (np.percentile(env, 95) + 1e-9)
    env[env < 0.04] = 0.0
    return [round(float(min(1.0, v)), 3) for v in env]


def visemes(rh: Path, audio: Path, dialog: str | None = None) -> list[list]:
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "line.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(audio), "-ac", "1", "-ar", "22050", str(wav)], check=True)
        cmd = [str(rh), "-r", "phonetic", "-f", "json", "--extendedShapes", "GHX", "-q"]
        if dialog:
            df = Path(td) / "dialog.txt"
            df.write_text(dialog)
            cmd += ["--dialogFile", str(df)]
        res = subprocess.run([*cmd, str(wav)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip()[-300:])
        cues = json.loads(res.stdout)["mouthCues"]
    return [[round(c["start"], 3), round(c["end"], 3), c["value"]] for c in cues]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rhubarb visemes + loudness envelope per dialogue line")
    ap.add_argument("audio", nargs="*", help="audio files (one line each)")
    ap.add_argument("--manifest", help='{"lines": [{"id", "file", "text"?}]}')
    ap.add_argument("--fps", type=float, default=30.0, help="envelope frame rate (match the composition)")
    ap.add_argument("--out", help="output JSON (default stdout)")
    ap.add_argument("--rhubarb", help="path to an installed rhubarb binary")
    ap.add_argument("--no-download", action="store_true", help="never download Rhubarb")
    ap.add_argument("--envelope-only", action="store_true", help="skip visemes (screen/robot mouths)")
    a = ap.parse_args(argv)

    lines: list[dict] = []
    if a.manifest:
        mp = Path(a.manifest)
        for ln in json.loads(mp.read_text())["lines"]:
            f = Path(ln["file"])
            lines.append({"id": ln["id"], "file": f if f.is_absolute() else mp.parent / f, "text": ln.get("text")})
    for f in a.audio:
        lines.append({"id": Path(f).stem, "file": Path(f), "text": None})
    if not lines:
        ap.error("give audio files or --manifest")

    rh = None if a.envelope_only else rhubarb_path(a.rhubarb, not a.no_download)
    if rh is None and not a.envelope_only:
        print("Rhubarb not available: writing envelopes only (mouthAt() falls back to them)", file=sys.stderr)
    out: dict = {}
    for ln in lines:
        if not ln["file"].exists():
            print(f"Error: {ln['file']} not found", file=sys.stderr)
            return 1
        sr = 16000
        x = decode_mono(ln["file"], sr)
        entry = {"duration": round(len(x) / sr, 3), "fps": a.fps, "cues": [], "env": envelope(x, sr, a.fps)}
        if rh is not None:
            try:
                entry["cues"] = visemes(rh, ln["file"], ln.get("text"))
            except RuntimeError as e:
                print(f"  {ln['id']}: Rhubarb failed ({e}); envelope only", file=sys.stderr)
        out[ln["id"]] = entry
        print(f"  {ln['id']:<16} {entry['duration']:6.2f}s  {len(entry['cues']):3d} visemes  {len(entry['env'])} env frames",
              file=sys.stderr)
    text = json.dumps(out, separators=(",", ":"))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text)
        print(f"-> {a.out}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
