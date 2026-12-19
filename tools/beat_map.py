#!/usr/bin/env python3
"""
Beat map: tempo, beats, downbeats, the REAL drop, music cues and an energy profile
for any audio file — so cuts land on beats and the drop lands on the key visual.

    uv run tools/beat_map.py music.mp3                         # human summary
    uv run tools/beat_map.py music.mp3 --fps 30 --out beatmap.json --md BEATMAP.md
    uv run tools/beat_map.py music.mp3 --drop-at 8.0           # song offset so the drop hits 8.0 s of film
    uv run tools/beat_map.py music.mp3 --bpm 120               # force the tempo, still fit the phase
    uv run tools/beat_map.py track.wav --truth track.beats.json # score against a known grid

Rules this encodes (claude-motion-design):
  * never trust an auto beat grid for the drop: find it by band energy, per bar,
    then refine it in 20 ms windows;
  * start the song at `drop_in_song - drop_in_film` (reported as alignment.songStart;
    negative means the music must start late, reported as alignment.musicDelay);
  * music cues: onset peaks scored 0.45 onset + 0.25 contrast + 0.20 rms + 0.10 bass;
    reveals may shift <= 0.15 s (small entrances <= 0.10 s) to snap onto a cue.

Output JSON matches lib/motion/beat.ts `BeatMap` (fromBeatMap()), so a Remotion or
HTML film can read it directly.

Method: spectral-flux onset envelope -> tempo by autocorrelation with a log-normal
prior around 120 BPM (octave errors) -> dynamic-programming beat tracker (Ellis 2007)
-> sub-hop peak refinement. It is a heuristic: check `confidence`, and when it is
low, pass --bpm or listen. Pure numpy + ffmpeg, no extra dependencies.

Adapted from claude-motion-design (scripts/analyze_song.py, audio rules in SKILL.md).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 22050
N_FFT = 1024
HOP = 256
LOW_HZ = 150.0


def decode(path: str, sr: int = SR) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype="<f4").astype(np.float64)


def stft_mag(x: np.ndarray) -> np.ndarray:
    pad = N_FFT // 2
    xp = np.pad(x, (pad, pad))
    n = 1 + (len(xp) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    frames = xp[idx] * np.hanning(N_FFT)[None, :]
    return np.abs(np.fft.rfft(frames, axis=1))


def band_matrix(sr: int, n_bands: int = 40, fmin: float = 30.0, fmax: float = 11000.0) -> np.ndarray:
    """Log-spaced triangular bands (mel-like): stops broadband hats outvoting the kick."""
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    edges = np.geomspace(fmin, min(fmax, sr / 2), n_bands + 2)
    m = np.zeros((n_bands, len(freqs)))
    for b in range(n_bands):
        lo, c, hi = edges[b], edges[b + 1], edges[b + 2]
        up = (freqs - lo) / (c - lo)
        down = (hi - freqs) / (hi - c)
        m[b] = np.maximum(0, np.minimum(up, down))
    m /= m.sum(axis=1, keepdims=True) + 1e-12
    return m


def onset_envelopes(mag: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Spectral flux on log-spaced bands (log-compressed): full band and low band (< 150 Hz)."""
    bands = np.log1p(100.0 * mag @ band_matrix(sr).T)
    flux = np.maximum(0.0, np.diff(bands, axis=0, prepend=bands[:1]))
    lm = np.log1p(100.0 * mag)
    lflux = np.maximum(0.0, np.diff(lm, axis=0, prepend=lm[:1]))
    low_bins = max(2, int(LOW_HZ / (sr / N_FFT)))
    return flux.sum(axis=1), lflux[:, :low_bins].sum(axis=1)


def fix_phase(beats: np.ndarray, low: np.ndarray, period: float) -> tuple[np.ndarray, str]:
    """Beats sit where the kick is: if the half-period-shifted grid carries clearly more
    low-band onset energy than the tracked one, the tracker locked onto off-beats."""
    if len(beats) < 4:
        return beats, "kept"
    idx = np.arange(len(low))
    on = np.interp(beats, idx, low).mean()
    off = np.interp(beats + period / 2, idx, low).mean()
    if off > 1.3 * on:
        shifted = beats + period / 2
        return shifted[shifted < len(low) - 1], "shifted half a beat (low band)"
    return beats, "kept"


def estimate_tempo(env: np.ndarray, rate: float, bpm_min: float, bpm_max: float) -> tuple[float, float]:
    e = env - env.mean()
    n = len(e)
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    ac = np.fft.irfft(np.abs(np.fft.rfft(e, nfft)) ** 2)[:n]
    ac /= ac[0] + 1e-12
    lags = np.arange(1, n)
    bpms = 60.0 * rate / lags
    ok = (bpms >= bpm_min) & (bpms <= bpm_max)
    prior = np.exp(-0.5 * (np.log2(bpms / 120.0) / 0.9) ** 2)
    score = np.where(ok, ac[1:] * prior, -np.inf)
    i = int(np.argmax(score))
    lag = float(lags[i])
    if 1 <= i < len(score) - 1 and np.isfinite(score[i - 1]) and np.isfinite(score[i + 1]):
        a, b, c = score[i - 1], score[i], score[i + 1]
        den = a - 2 * b + c
        if den != 0:
            lag += 0.5 * (a - c) / den
    conf = float(ac[int(round(lag))]) if int(round(lag)) < n else 0.0
    return 60.0 * rate / lag, max(0.0, conf)


def track_beats(env: np.ndarray, period: float, tightness: float = 100.0) -> np.ndarray:
    """Ellis (2007) dynamic programming beat tracker on the onset envelope."""
    e = env / (env.std() + 1e-12)
    n = len(e)
    score = e.copy()
    back = -np.ones(n, dtype=int)
    lo, hi = int(round(period / 2)), int(round(period * 2))
    offs = np.arange(lo, hi + 1)
    pen = -tightness * (np.log(offs / period)) ** 2
    for t in range(n):
        prev = t - offs
        valid = prev >= 0
        if not valid.any():
            continue
        cand = score[prev[valid]] + pen[valid]
        k = int(np.argmax(cand))
        if cand[k] > 0:
            score[t] = e[t] + cand[k]
            back[t] = prev[valid][k]
    tail = int(np.ceil(period))
    t = n - tail + int(np.argmax(score[n - tail:])) if n > tail else int(np.argmax(score))
    beats = [t]
    while back[t] >= 0:
        t = back[t]
        beats.append(t)
    return np.array(beats[::-1], dtype=float)


def refine(env: np.ndarray, beats: np.ndarray, radius: int = 2) -> np.ndarray:
    out = []
    for b in beats:
        i = int(round(b))
        a, z = max(1, i - radius), min(len(env) - 2, i + radius)
        j = a + int(np.argmax(env[a:z + 1])) if z >= a else i
        y0, y1, y2 = env[j - 1], env[j], env[j + 1]
        den = y0 - 2 * y1 + y2
        out.append(j + (0.5 * (y0 - y2) / den if den != 0 else 0.0))
    return np.array(out)


def band_rms_db(x: np.ndarray, sr: int, win: float, low: bool = False) -> tuple[np.ndarray, float]:
    if low:
        k = max(1, int(sr / (2 * LOW_HZ)))
        x = np.convolve(x, np.ones(k) / k, mode="same")
    h = max(1, int(win * sr))
    n = len(x) // h
    seg = x[: n * h].reshape(n, h)
    return 10 * np.log10((seg ** 2).mean(axis=1) + 1e-12), win


def find_drop(x: np.ndarray, sr: int, beats: list[float], beats_per_bar: int = 4,
              min_jump_db: float = 3.0, near_peak_db: float = 3.0) -> dict | None:
    """The drop = the biggest energy jump INTO the loudest section.

    Every beat is a candidate (a mis-phased downbeat grid must not hide the drop); the
    level of the bar after a candidate must come within `near_peak_db` of the song's
    loud level (90th percentile of bar levels), so an intro's first kick, which is a
    jump too, is not mistaken for the drop. Refined in 20 ms windows.
    """
    if len(beats) < 2 * beats_per_bar:
        return None
    win = 0.05
    full, _ = band_rms_db(x, sr, win)
    low, _ = band_rms_db(x, sr, win, low=True)

    def mean_db(arr, t0, t1):
        a, b = int(t0 / win), max(int(t0 / win) + 1, int(t1 / win))
        seg = arr[a:b]
        return float(10 * np.log10(np.mean(10 ** (seg / 10)) + 1e-12)) if len(seg) else -120.0

    period = float(np.median(np.diff(beats)))
    bar_len = period * beats_per_bar
    dur = len(x) / sr
    levels = [mean_db(full, t, min(dur, t + bar_len)) for t in beats if t + bar_len * 0.5 <= dur]
    loud_ref = float(np.percentile(levels, 90)) if levels else 0.0
    cands = []
    for j, t in enumerate(beats):
        # need a bar of context before (a truncated window at the very start reads as a
        # jump out of silence) and half a bar after
        if t < bar_len * 0.9 or t + bar_len * 0.5 > dur:
            continue
        before_f = mean_db(full, max(0, t - 2 * bar_len), t)
        after_f = mean_db(full, t, min(dur, t + bar_len))
        before_l = mean_db(low, max(0, t - 2 * bar_len), t)
        after_l = mean_db(low, t, min(dur, t + bar_len))
        jump = (after_f - before_f) + 0.5 * (after_l - before_l)
        cands.append({"beat": j, "t": t, "jump": jump, "full": after_f - before_f, "low": after_l - before_l,
                      "loud": after_f >= loud_ref - near_peak_db})
    if not cands:
        return None
    pool = [c for c in cands if c["loud"]] or cands
    pool.sort(key=lambda c: -c["jump"])
    best = pool[0]
    top3 = [{"beat": c["beat"], "time": round(c["t"], 3), "jumpDb": round(c["jump"], 2), "intoLoud": c["loud"]}
            for c in pool[:3]]
    if best["jump"] < min_jump_db:
        return {"time": None, "note": f"no energy jump >= {min_jump_db} dB into the loud section", "candidates": top3}
    # local stage: 2-bar windows locate the SECTION change but blur it over a few beats
    # (a riser lifts the bar before the drop). Within +-1 bar pick the beat with the
    # sharpest one-beat jump, low band first (the drop is where the kick and bass land).
    def local(c):
        t = c["t"]
        return ((mean_db(low, t, t + period) - mean_db(low, max(0, t - period), t))
                + 0.5 * (mean_db(full, t, t + period) - mean_db(full, max(0, t - period), t)))
    near = [c for c in cands if abs(c["beat"] - best["beat"]) <= beats_per_bar]
    best = max(near, key=local)
    fine, w = band_rms_db(x, sr, 0.02)
    t0 = best["t"]
    a, b = max(1, int((t0 - 0.15) / w)), min(len(fine) - 1, int((t0 + 0.15) / w))
    d = np.diff(np.convolve(fine, np.ones(2) / 2, mode="same"))[a - 1:b]
    t_ref = (a + int(np.argmax(d))) * w if len(d) else t0
    # confidence: margin over the best candidate that is not a neighbouring beat
    rivals = [c["jump"] for c in pool if abs(c["beat"] - best["beat"]) > beats_per_bar] or [0.0]
    conf = float(np.clip((best["jump"] - max(rivals)) / (abs(best["jump"]) + 1e-9), 0, 1))
    return {
        "time": round(t_ref, 3),
        "beatTime": round(t0, 3),
        "beat": best["beat"],
        "jumpDb": round(best["jump"], 2),
        "fullJumpDb": round(best["full"], 2),
        "lowJumpDb": round(best["low"], 2),
        "loudLevelDb": round(loud_ref, 1),
        "confidence": round(conf, 3),
        "method": "biggest band-energy jump (2 bars before vs 1 after) into the loud section, sharpest 1-beat low-band jump within a bar, refined in 20 ms",
        "candidates": top3,
    }


def music_cues(env: np.ndarray, low: np.ndarray, x: np.ndarray, sr: int, rate: float, top: int = 64) -> list[dict]:
    if len(env) < 5:
        return []
    e = env / (env.max() + 1e-12)
    lw = low / (low.max() + 1e-12)
    thr = e.mean() + 1.5 * e.std()
    w = max(1, int(0.05 * rate))
    peaks = [i for i in range(w, len(e) - w) if e[i] >= thr and e[i] == e[i - w:i + w + 1].max()]
    rms, _ = band_rms_db(x, sr, 1 / rate)
    rms = (rms - rms.min()) / (np.ptp(rms) + 1e-9)
    cues = []
    for i in peaks:
        a = max(0, i - int(0.5 * rate))
        contrast = float(e[i] - np.median(e[a:i + 1]))
        r = float(rms[min(i, len(rms) - 1)])
        inten = 0.45 * e[i] + 0.25 * max(0.0, contrast) + 0.20 * r + 0.10 * lw[i]
        cues.append({"time": round(i / rate, 3), "intensity": round(float(inten), 3)})
    cues.sort(key=lambda c: -c["intensity"])
    return sorted(cues[:top], key=lambda c: c["time"])


def energy_profile(x: np.ndarray, sr: int) -> list[dict]:
    full, _ = band_rms_db(x, sr, 1.0)
    low, _ = band_rms_db(x, sr, 1.0, low=True)
    return [{"t": i, "full": round(float(f), 1), "low": round(float(lw), 1)} for i, (f, lw) in enumerate(zip(full, low))]


def analyse(path: str, bpm: float | None = None, bpm_min: float = 70, bpm_max: float = 180,
            beats_per_bar: int = 4, latency: float = 0.0) -> dict:
    x = decode(path)
    dur = len(x) / SR
    mag = stft_mag(x)
    env, low = onset_envelopes(mag, SR)
    rate = SR / HOP
    est_bpm, conf = estimate_tempo(env, rate, bpm_min, bpm_max)
    use_bpm = bpm or est_bpm
    period = 60.0 * rate / use_bpm
    tracked = track_beats(env, period)
    octave_note = "kept"
    if not bpm and use_bpm * 2 <= bpm_max and len(tracked) >= 4:
        # half-time check: kicks between the tracked beats mean the real tempo is double
        idx = np.arange(len(low))
        on = np.interp(tracked, idx, low).mean()
        mid = np.interp(tracked[:-1] + np.diff(tracked) / 2, idx, low).mean()
        if mid >= 0.6 * on:
            use_bpm *= 2
            period /= 2
            tracked = track_beats(env, period)
            octave_note = "doubled (kicks between half-time beats)"
    tracked, phase_note = fix_phase(tracked, low, period)
    beats = refine(env, tracked) / rate - latency
    beats = beats[(beats >= 0) & (beats < dur)]
    if len(beats) >= 4 and not bpm:
        use_bpm = 60.0 / float(np.median(np.diff(beats)))
    # downbeat phase: the beat position with the most low-band onset energy
    lowi = np.interp(beats * rate, np.arange(len(low)), low)
    drop = find_drop(x, SR, [float(b) for b in beats], beats_per_bar)
    if drop and drop.get("time") is not None:
        phase, phase_src = drop["beat"] % beats_per_bar, "drop (a drop lands on a downbeat)"
    else:
        phase = int(np.argmax([lowi[p::beats_per_bar].mean() if len(lowi[p::beats_per_bar]) else 0
                               for p in range(beats_per_bar)]))
        phase_src = "low-band energy"
    downbeats = beats[phase::beats_per_bar]
    if drop and drop.get("time") is not None:
        drop["bar"] = int(np.argmin(np.abs(downbeats - drop["beatTime"])))
    return {
        "file": str(path),
        "duration": round(dur, 3),
        "bpm": round(float(use_bpm), 2),
        "bpmEstimated": round(float(est_bpm), 2),
        "tempoConfidence": round(conf, 3),
        "beatPeriod": round(60.0 / use_bpm, 5),
        "beatsPerBar": beats_per_bar,
        "beats": [round(float(b), 4) for b in beats],
        "downbeats": [round(float(b), 4) for b in downbeats],
        "drop": drop if drop and drop.get("time") is not None else None,
        "dropSearch": drop if drop and drop.get("time") is None else None,
        "cues": music_cues(env, low, x, SR, rate),
        "energy": energy_profile(x, SR),
        "octaveCheck": octave_note,
        "phaseCheck": phase_note,
        "downbeatPhaseFrom": phase_src,
        "method": "log-band spectral-flux onsets, autocorrelation tempo (log-normal prior at 120 BPM), "
                  "DP beat tracking, low-band phase check",
    }


def add_warnings(r: dict) -> None:
    w = []
    if r["tempoConfidence"] < 0.2:
        w.append("weak pulse (tempoConfidence < 0.2): beats are unreliable - pass --bpm, or sync to cues/drop only")
    if r.get("drop") and r["drop"]["confidence"] < 0.25:
        w.append("drop is ambiguous (confidence < 0.25): check the candidates by ear")
    if not r.get("drop"):
        w.append("no drop found: put the key moment on a downbeat or a strong cue instead")
    r["warnings"] = w


def align(result: dict, drop_at: float | None) -> None:
    if drop_at is None:
        result["alignment"] = None
        return
    if not result.get("drop"):
        result["alignment"] = {"error": "no drop found; pass a bar time manually"}
        return
    s = result["drop"]["time"] - drop_at
    result["alignment"] = {
        "dropInFilm": drop_at,
        "songStart": round(max(0.0, s), 3),
        "musicDelay": round(max(0.0, -s), 3),
        "note": "play the song from songStart at film 0" if s >= 0 else "start the music musicDelay seconds into the film",
    }


def with_frames(result: dict, fps: float) -> None:
    shift = (result.get("alignment") or {}).get("songStart", 0.0) or 0.0
    delay = (result.get("alignment") or {}).get("musicDelay", 0.0) or 0.0
    to_f = lambda t: int(round((t - shift + delay) * fps))  # noqa: E731
    result["fps"] = fps
    result["frames"] = {
        "framesPerBeat": round(fps * 60.0 / result["bpm"], 4),
        "beats": [to_f(b) for b in result["beats"] if b - shift + delay >= 0],
        "downbeats": [to_f(b) for b in result["downbeats"] if b - shift + delay >= 0],
        "drop": to_f(result["drop"]["time"]) if result.get("drop") else None,
    }


def score_truth(result: dict, truth_path: str) -> dict:
    t = json.loads(Path(truth_path).read_text())
    tb = np.array(t["beats"])
    eb = np.array(result["beats"])
    errs = [float(np.min(np.abs(eb - b))) for b in tb if b < result["duration"] - 0.3] if len(eb) else []
    hits = sum(1 for e in errs if e <= 0.05)
    out = {
        "truthBpm": t["bpm"],
        "bpmError": round(abs(result["bpm"] - t["bpm"]), 3),
        "beatRecall50ms": round(hits / max(1, len(errs)), 3),
        "beatMeanAbsErrorMs": round(1000 * float(np.mean(errs)), 1) if errs else None,
    }
    if t.get("drop") is not None:
        out["truthDrop"] = t["drop"]
        out["dropErrorMs"] = round(1000 * abs(result["drop"]["time"] - t["drop"]), 1) if result.get("drop") else None
    return out


def to_markdown(r: dict) -> str:
    lines = [f"# Beat map — {Path(r['file']).name}", "",
             f"- Duration: {r['duration']} s",
             f"- Tempo: **{r['bpm']} BPM** (beat {r['beatPeriod']} s, confidence {r['tempoConfidence']})"]
    if r.get("fps"):
        lines.append(f"- {r['fps']} fps: **{r['frames']['framesPerBeat']} frames per beat**")
    if r.get("drop"):
        d = r["drop"]
        lines.append(f"- Drop: **{d['time']} s** (bar {d['bar']}, +{d['jumpDb']} dB, confidence {d['confidence']})")
    else:
        lines.append("- Drop: none found (no bar-start energy jump); place the key moment on a downbeat")
    if r.get("alignment") and "songStart" in r["alignment"]:
        a = r["alignment"]
        lines.append(f"- Alignment: drop on film {a['dropInFilm']} s -> songStart {a['songStart']} s, musicDelay {a['musicDelay']} s")
    for w in r.get("warnings", []):
        lines.append(f"- **Warning:** {w}")
    lines += ["", "| Bar | Downbeat in song (s) | Film frame |", "|---|---|---|"]
    al = r.get("alignment") or {}
    shift = (al.get("songStart") or 0.0) - (al.get("musicDelay") or 0.0)
    for i, b in enumerate(r["downbeats"][:64]):
        film = b - shift
        frame = int(round(film * r["fps"])) if r.get("fps") and film >= 0 else ""
        lines.append(f"| {i} | {b:.3f} | {frame} |")
    lines += ["", "## Strongest cues", "", "| Time (s) | Intensity |", "|---|---|"]
    for c in sorted(r["cues"], key=lambda c: -c["intensity"])[:12]:
        lines.append(f"| {c['time']} | {c['intensity']} |")
    lines += ["", "## Energy per second (full / low dB)", ""]
    row = [f"{e['t']:>3}: {e['full']:6.1f} / {e['low']:6.1f}" for e in r["energy"]]
    lines += ["```"] + ["   ".join(row[i:i + 4]) for i in range(0, len(row), 4)] + ["```", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Tempo, beats, downbeats, drop and cues for music sync")
    ap.add_argument("audio", help="audio (or video) file")
    ap.add_argument("--fps", type=float, help="also report beat/drop FRAMES at this fps")
    ap.add_argument("--bpm", type=float, help="force the tempo (phase still fitted)")
    ap.add_argument("--bpm-min", type=float, default=70)
    ap.add_argument("--bpm-max", type=float, default=180)
    ap.add_argument("--beats-per-bar", type=int, default=4)
    ap.add_argument("--drop-at", type=float, help="film time (s) where the drop must land")
    ap.add_argument("--latency", type=float, default=0.0, help="subtract this many seconds from beat times")
    ap.add_argument("--truth", help="ground-truth grid (sfx_synth .beats.json) to score against")
    ap.add_argument("--out", help="write JSON here")
    ap.add_argument("--md", help="write a BEATMAP.md here")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    a = ap.parse_args(argv)

    if not Path(a.audio).exists():
        print(f"Error: {a.audio} not found", file=sys.stderr)
        return 1
    r = analyse(a.audio, a.bpm, a.bpm_min, a.bpm_max, a.beats_per_bar, a.latency)
    add_warnings(r)
    align(r, a.drop_at)
    if a.fps:
        with_frames(r, a.fps)
    if a.truth:
        r["truthScore"] = score_truth(r, a.truth)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(r, indent=1))
    if a.md:
        Path(a.md).write_text(to_markdown(r))
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        d = r.get("drop")
        print(f"{Path(a.audio).name}: {r['duration']} s, {r['bpm']} BPM (conf {r['tempoConfidence']}), "
              f"{len(r['beats'])} beats, {len(r['downbeats'])} bars")
        print(f"  drop: {d['time']} s (bar {d['bar']}, +{d['jumpDb']} dB)" if d else "  drop: none found")
        if r.get("alignment"):
            print(f"  alignment: {r['alignment']}")
        if r.get("frames"):
            print(f"  {r['frames']['framesPerBeat']} frames/beat; drop frame {r['frames']['drop']}")
        if r.get("truthScore"):
            print(f"  vs truth: {r['truthScore']}")
        for w in r["warnings"]:
            print(f"  warning: {w}")
        if a.out:
            print(f"  -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
