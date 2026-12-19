#!/usr/bin/env python3
"""
Procedural sound design: a deterministic SFX kit and beat-locked music beds,
synthesised from code. Free, offline, no API key, no samples, no licence questions.

"No SFX assets" is never a reason to ship a silent video: this writes a minimal kit
(whoosh, pop, tick, click, thump, impact, riser, shimmer, kick, hat, snare, pad)
and original music beds whose beats, bars and drop are known EXACTLY (a sidecar
JSON records them, so visuals can be cut on the real grid and tools/beat_map.py
can be verified against ground truth).

Usage:
    # Full SFX kit -> public/sfx/*.wav
    uv run tools/sfx_synth.py kit --out projects/my-video/public/sfx

    # One effect
    uv run tools/sfx_synth.py one whoosh --duration 0.5 --out whoosh.wav

    # Beat-locked bed: 120 BPM, 8 bars, the drop on bar 4 (0-based) -> track.wav + track.beats.json
    uv run tools/sfx_synth.py track --bpm 120 --bars 8 --drop-bar 4 --out track.wav

    # Drop at a given film second instead of a bar (bpm adjusted to land exactly)
    uv run tools/sfx_synth.py track --bpm 120 --duration 5 --drop-at 2.0 --style pulse --out bed.wav

    uv run tools/sfx_synth.py list
    uv run tools/sfx_synth.py kit --out sfx --json

Everything is seeded (--seed), so the same command writes the same bytes.

Adapted from claude-remotion-skill (examples/scripts/gen-sfx.mjs, gen-track.mjs;
kids-animation-pilot procedural sound design) and claude-motion-design (synthesised
SFX option: click = decaying sine, pop = rising sine, thump = falling sine, whoosh =
windowed noise). See docs/unified/SOURCE_ATTRIBUTION.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import wave
import zlib
from pathlib import Path

import numpy as np

SR_DEFAULT = 48000


# ---------------------------------------------------------------------------
# I/O
# ---------------------------------------------------------------------------

def write_wav(path: Path, x: np.ndarray, sr: int, peak: float | None = None) -> dict:
    """Write mono or stereo float audio as 16-bit PCM. Optional peak normalisation."""
    x = np.asarray(x, dtype=np.float64)
    if peak is not None:
        m = float(np.max(np.abs(x))) or 1.0
        x = x * (peak / m)
    x = np.clip(x, -1.0, 1.0)
    if x.ndim == 1:
        x = x[:, None]
    pcm = np.round(x * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return {
        "file": str(path),
        "seconds": round(len(pcm) / sr, 4),
        "peak": round(float(np.max(np.abs(x))), 4),
        "channels": int(pcm.shape[1]),
        "sampleRate": sr,
    }


def _t(seconds: float, sr: int) -> np.ndarray:
    return np.arange(int(round(seconds * sr))) / sr


def _lowpass(x: np.ndarray, coeff: np.ndarray | float) -> np.ndarray:
    """One-pole lowpass with a (possibly time-varying) coefficient in (0, 1]."""
    out = np.empty_like(x)
    c = np.broadcast_to(np.asarray(coeff, dtype=np.float64), x.shape)
    acc = 0.0
    for i in range(len(x)):
        acc += c[i] * (x[i] - acc)
        out[i] = acc
    return out


def _fade(x: np.ndarray, sr: int, fin: float = 0.002, fout: float = 0.01) -> np.ndarray:
    x = x.copy()
    a = min(len(x), int(fin * sr))
    b = min(len(x), int(fout * sr))
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)
    return x


# ---------------------------------------------------------------------------
# Effects. Each returns mono float64 at `sr`. Peaks are placed deliberately so
# tools/audio_mix.py can align them ("SFX by measured peak").
# ---------------------------------------------------------------------------

def whoosh(sr: int, rng: np.random.Generator, duration: float = 0.45) -> np.ndarray:
    t = _t(duration, sr)
    u = t / duration
    env = np.sin(np.pi * u ** 0.7) ** 2
    cutoff = 0.04 + 0.22 * np.sin(np.pi * u)
    return _fade(_lowpass(rng.uniform(-1, 1, len(t)), cutoff) * env * 2.2, sr)


def whoosh_rev(sr: int, rng: np.random.Generator, duration: float = 0.5) -> np.ndarray:
    return _fade(whoosh(sr, rng, duration)[::-1], sr)


def pop(sr: int, rng: np.random.Generator, duration: float = 0.14) -> np.ndarray:
    t = _t(duration, sr)
    u = t / duration
    f = 380 + 420 * u  # rising sine
    ph = 2 * np.pi * np.cumsum(f) / sr
    return _fade(np.sin(ph) * np.exp(-u * 9) * 0.9, sr, 0.001)


def tick(sr: int, rng: np.random.Generator, duration: float = 0.05) -> np.ndarray:
    t = _t(duration, sr)
    return _fade(np.sin(2 * np.pi * 1900 * t) * np.exp(-t / duration * 14) * 0.6, sr, 0.0005)


def click(sr: int, rng: np.random.Generator, duration: float = 0.03) -> np.ndarray:
    t = _t(duration, sr)
    n = rng.uniform(-1, 1, len(t)) * np.exp(-t / duration * 25)
    s = np.sin(2 * np.pi * 3200 * t) * np.exp(-t / duration * 18)
    return _fade(0.5 * n + 0.6 * s, sr, 0.0003)


def thump(sr: int, rng: np.random.Generator, duration: float = 0.45) -> np.ndarray:
    t = _t(duration, sr)
    u = t / duration
    f = 85 - 30 * u  # falling sine
    ph = 2 * np.pi * np.cumsum(f) / sr
    return _fade(np.sin(ph) * np.exp(-u * 6) * 0.95, sr, 0.001)


def impact(sr: int, rng: np.random.Generator, duration: float = 1.0) -> np.ndarray:
    t = _t(duration, sr)
    u = t / duration
    f = 62 - 28 * np.minimum(1, t * 3)
    body = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-u * 4.5)
    crack = _lowpass(rng.uniform(-1, 1, len(t)), 0.35) * np.exp(-t * 18) * 0.8
    return _fade(body * 0.9 + crack, sr, 0.0005, 0.05)


def riser(sr: int, rng: np.random.Generator, duration: float = 1.0) -> np.ndarray:
    """Noise + rising tone that PEAKS AT ITS END: place it so the end lands on the hit."""
    t = _t(duration, sr)
    u = t / duration
    noise = _lowpass(rng.uniform(-1, 1, len(t)), 0.03 + 0.5 * u ** 2) * u ** 2
    f = 200 + 1400 * u ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / sr) * u ** 3 * 0.35
    return _fade(noise * 1.5 + tone, sr, 0.01, 0.004)


def shimmer(sr: int, rng: np.random.Generator, duration: float = 0.9) -> np.ndarray:
    t = _t(duration, sr)
    out = np.zeros_like(t)
    for k, f in enumerate([1760, 2217, 2637, 3520]):
        start = k * 0.06
        tt = np.clip(t - start, 0, None)
        out += np.where(t >= start, np.sin(2 * np.pi * f * tt) * np.exp(-tt * 5), 0) * 0.22
    return _fade(out, sr, 0.001, 0.08)


def kick(sr: int, rng: np.random.Generator, duration: float = 0.3) -> np.ndarray:
    t = _t(duration, sr)
    f = 140 - 95 * np.minimum(1, t * 9)
    return _fade(np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t / duration * 7) * 0.95, sr, 0.0005)


def hat(sr: int, rng: np.random.Generator, duration: float = 0.05) -> np.ndarray:
    t = _t(duration, sr)
    n = rng.uniform(-1, 1, len(t))
    hp = n - _lowpass(n, 0.35)
    return _fade(hp * np.exp(-t / duration * 10) * 0.5, sr, 0.0003)


def snare(sr: int, rng: np.random.Generator, duration: float = 0.22) -> np.ndarray:
    t = _t(duration, sr)
    n = rng.uniform(-1, 1, len(t))
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    return _fade((n - _lowpass(n, 0.2)) * np.exp(-t * 16) * 0.7 + body * 0.5, sr, 0.0005)


def pad(sr: int, rng: np.random.Generator, duration: float = 6.0, root: float = 110.0) -> np.ndarray:
    """Warm detuned major-triad drone with slow tremolo, faded in/out."""
    t = _t(duration, sr)
    out = np.zeros_like(t)
    for ratio in (1.0, 1.5, 2.0, 2.52):
        for det in (1 / 1.0015, 1.0015):
            out += np.sin(2 * np.pi * root * ratio * det * t + rng.uniform(0, 2 * np.pi))
    attack = np.minimum(1, t / min(1.6, duration / 3))
    release = np.minimum(1, (duration - t) / min(2.2, duration / 3))
    trem = 1 - 0.18 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.13 * t))
    return out * (0.5 / 8) * attack * release * trem


EFFECTS = {
    "whoosh": (whoosh, "noise swell, filtered sweep (transitions, entrances)"),
    "whoosh_rev": (whoosh_rev, "reverse swoosh into a cut"),
    "pop": (pop, "rising sine blip (UI pops, chips appearing)"),
    "tick": (tick, "tiny high blip (counters, typing)"),
    "click": (click, "sharp UI click (cursor presses)"),
    "thump": (thump, "falling low sine (soft landings, bass hit)"),
    "impact": (impact, "big low hit + crack (drops, logo slams)"),
    "riser": (riser, "noise + rising tone, peaks at its END (into a cut)"),
    "shimmer": (shimmer, "bright bell cluster (magic, success)"),
    "kick": (kick, "drum kick"),
    "hat": (hat, "closed hi-hat"),
    "snare": (snare, "snare / clap"),
    "pad": (pad, "warm drone bed (use --duration)"),
}


# ---------------------------------------------------------------------------
# Music beds
# ---------------------------------------------------------------------------

NOTE_RATIOS = {"minor": [1, 1.189, 1.498, 1.782], "major": [1, 1.26, 1.498, 1.888]}


def _place(buf: np.ndarray, x: np.ndarray, t: float, sr: int, gain: float = 1.0) -> None:
    i0 = int(round(t * sr))
    if i0 >= len(buf) or i0 + len(x) <= 0:
        return
    a, b = max(0, i0), min(len(buf), i0 + len(x))
    buf[a:b] += x[a - i0:b - i0] * gain


def track(sr: int, rng: np.random.Generator, bpm: float, bars: int, drop_bar: int | None,
          style: str = "drive", root: float = 55.0, mode: str = "minor",
          beats_per_bar: int = 4, offset: float = 0.0, duration: float | None = None) -> tuple[np.ndarray, dict]:
    """Original beat-locked bed. Returns (stereo audio, ground-truth grid)."""
    period = 60.0 / bpm
    total = duration if duration else offset + bars * beats_per_bar * period + 1.0
    n_beats = int(np.floor((total - offset) / period + 1e-6))
    buf = np.zeros(int(round(total * sr)))
    beats = [offset + k * period for k in range(n_beats + 1) if offset + k * period < total - 1e-6]
    drop_t = offset + drop_bar * beats_per_bar * period if drop_bar is not None else None
    pre = drop_t if drop_t is not None else 0.0

    # pad drone across the whole bed (quiet before the drop, fuller after)
    p = pad(sr, rng, total, root * 2)
    if drop_t is not None:
        lift = np.where(np.arange(len(buf)) / sr < drop_t, 0.55, 1.0)
        p = p * lift
    buf += p * 0.6

    kick_s, hat_s, snare_s = kick(sr, rng), hat(sr, rng), snare(sr, rng)
    for k, bt in enumerate(beats):
        in_bar = k % beats_per_bar
        after = drop_t is None or bt >= drop_t - 1e-6
        if style == "ambient":
            if in_bar == 0:
                _place(buf, kick_s, bt, sr, 0.35 if after else 0.18)
            continue
        if after or k >= beats_per_bar:  # sparse intro bar, then pulse
            _place(buf, kick_s, bt, sr, 0.9 if after else 0.55)
        if style == "drive" and after and in_bar in (1, 3):
            _place(buf, snare_s, bt, sr, 0.45)
        if style in ("drive", "pulse"):
            _place(buf, hat_s, bt + period / 2, sr, 0.35 if after else 0.2)

    # bass on 8ths after the drop, root/fifth pattern
    ratios = NOTE_RATIOS.get(mode, NOTE_RATIOS["minor"])
    if style != "ambient":
        pat = [ratios[0], ratios[0], ratios[0], ratios[2], ratios[0], ratios[0], ratios[1], ratios[2]]
        e = 0
        t8 = pre if drop_t is not None else offset
        while t8 < total - 0.2:
            f = root * pat[e % len(pat)]
            tt = _t(min(period / 2 * 0.9, total - t8), sr)
            env = np.minimum(1, tt * 90) * np.exp(-tt / (period / 2) * 3)
            note = (np.sin(2 * np.pi * f * tt) + np.sin(2 * np.pi * f * 3 * tt) / 3.5) * env * 0.3
            _place(buf, note, t8, sr)
            t8 += period / 2
            e += 1

    # riser into the drop + impact on it
    if drop_t is not None and drop_t > 0.3:
        rl = min(1.0, drop_t)
        _place(buf, riser(sr, rng, rl), drop_t - rl, sr, 0.35)
        _place(buf, impact(sr, rng), drop_t, sr, 0.9)

    # fade the tail
    tail = int(min(0.6, total / 5) * sr)
    buf[-tail:] *= np.linspace(1, 0, tail) ** 1.3
    buf = buf / (np.max(np.abs(buf)) or 1.0) * 0.89
    stereo = np.stack([buf, buf], axis=1)
    # a negative offset is a pickup: the bed starts mid-bar, beats before 0 s are not in the file
    downbeats = [b for k, b in enumerate(beats) if k % beats_per_bar == 0 and b >= -1e-6]
    grid = {
        "bpm": bpm,
        "beatPeriod": period,
        "beatsPerBar": beats_per_bar,
        "offset": offset,
        "beats": [round(b, 6) for b in beats if b >= -1e-6],
        "downbeats": [round(b, 6) for b in downbeats],
        "drop": round(drop_t, 6) if drop_t is not None else None,
        "duration": round(total, 6),
        "style": style,
        "source": "tools/sfx_synth.py (ground truth)",
    }
    return stereo, grid


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Procedural SFX kit and beat-locked music beds (free, offline, deterministic)")
    ap.add_argument("--sr", type=int, default=SR_DEFAULT, help="sample rate (default 48000)")
    ap.add_argument("--seed", type=int, default=7, help="random seed (default 7)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list effects")

    k = sub.add_parser("kit", help="write the whole SFX kit")
    k.add_argument("--out", required=True, help="output directory")

    o = sub.add_parser("one", help="write one effect")
    o.add_argument("name", choices=sorted(EFFECTS))
    o.add_argument("--duration", type=float, help="seconds (effect default when omitted)")
    o.add_argument("--out", required=True)

    t = sub.add_parser("track", help="beat-locked original music bed (+ ground-truth .beats.json)")
    t.add_argument("--bpm", type=float, default=120)
    t.add_argument("--bars", type=int, default=8)
    t.add_argument("--duration", type=float, help="total seconds (overrides --bars length)")
    t.add_argument("--drop-bar", type=int, help="bar index (0-based) of the drop")
    t.add_argument("--drop-at", type=float, help="put the drop at this second (sets the first-beat offset)")
    t.add_argument("--style", choices=["drive", "pulse", "ambient"], default="drive")
    t.add_argument("--root", type=float, default=55.0, help="bass root Hz (55 = A1)")
    t.add_argument("--mode", choices=["minor", "major"], default="minor")
    t.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    rng = np.random.default_rng(a.seed)
    if a.cmd == "list":
        rows = {name: desc for name, (_, desc) in EFFECTS.items()}
        print(json.dumps(rows, indent=1) if a.json else "\n".join(f"  {n:<11} {d}" for n, d in rows.items()))
        return 0

    if a.cmd == "kit":
        out = Path(a.out)
        res = []
        for name, (fn, _) in EFFECTS.items():
            x = fn(a.sr, np.random.default_rng(a.seed + zlib.crc32(name.encode()) % 1000)) if name != "pad" else pad(a.sr, rng, 6.0)
            res.append({"name": name, **write_wav(out / f"{name}.wav", x, a.sr, peak=0.89)})
        print(json.dumps({"success": True, "effects": res}, indent=1) if a.json else
              "\n".join(f"  {r['name']:<11} {r['seconds']:.2f}s -> {r['file']}" for r in res))
        return 0

    if a.cmd == "one":
        fn = EFFECTS[a.name][0]
        x = fn(a.sr, rng, a.duration) if a.duration else fn(a.sr, rng)
        r = write_wav(Path(a.out), x, a.sr, peak=0.89)
        print(json.dumps({"success": True, **r}) if a.json else f"{a.name} -> {r['file']} ({r['seconds']}s)")
        return 0

    # track
    bpb = 4
    offset = 0.0
    drop_bar = a.drop_bar
    if a.drop_at is not None:
        period = 60.0 / a.bpm
        bar_len = bpb * period
        drop_bar = max(1, int(a.drop_at // bar_len)) if drop_bar is None else drop_bar
        if a.drop_at < 0:
            print("Error: --drop-at must be >= 0", file=sys.stderr)
            return 1
        # a drop earlier than drop_bar whole bars makes the bed start mid-bar (a pickup)
        offset = a.drop_at - drop_bar * bar_len
    x, grid = track(a.sr, rng, a.bpm, a.bars, drop_bar, a.style, a.root, a.mode, bpb, offset, a.duration)
    out = Path(a.out)
    r = write_wav(out, x, a.sr)
    side = out.with_suffix(".beats.json")
    side.write_text(json.dumps(grid, indent=1))
    res = {"success": True, **r, "grid": str(side), "bpm": grid["bpm"], "drop": grid["drop"], "beats": len(grid["beats"])}
    print(json.dumps(res, indent=1) if a.json else
          f"track -> {r['file']} ({r['seconds']}s, {a.bpm} BPM, drop {grid['drop']}s); grid -> {side}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
