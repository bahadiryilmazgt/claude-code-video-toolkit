#!/usr/bin/env python3
"""
Audio mix from a cue sheet: music aligned to its drop, voiceover with ducking,
SFX placed by their MEASURED peak, two-pass loudness normalisation, optional mux.

    uv run tools/audio_mix.py mix.json --out out/mix.wav
    uv run tools/audio_mix.py mix.json --out out/mix.m4a --mux out/video.mp4 --mux-out out/final.mp4
    uv run tools/audio_mix.py mix.json --out out/mix.wav --stems out/stems --json

Cue sheet (times in seconds; `frame` + top-level `fps` also accepted anywhere `at`/`hit` is):

    {
      "duration": 5.0, "fps": 30,
      "music": {"file": "public/audio/bed.wav", "gainDb": -4,
                "alignDrop": {"filmTime": 2.0}},          # or "songStart": 12.5, "at": 0
      "voiceover": [{"file": "public/audio/vo/01.mp3", "at": 0.4}],
      "duck": {"amountDb": -9, "attack": 0.08, "release": 0.35},
      "sfx": [
        {"synth": "whoosh", "hit": 1.9, "gainDb": -8},    # generated, no asset needed
        {"file": "public/sfx/impact.wav", "frame": 60},   # its loudest sample lands on frame 60
        {"synth": "riser", "hit": 2.0, "align": "end"}    # risers peak at their end
      ],
      "master": {"lufs": -14, "truePeak": -1.0}
    }

Rules (claude-motion-design): sound is placed by where it PEAKS, not where its file
starts (a whoosh peaks ~0.2 s in, a riser at its end); the drop is found by band energy
(tools/beat_map.py), never by trusting an auto grid; the master is gain-staged into a
4x-oversampled true-peak limiter, then the ENCODED file is measured and corrected until it
sits at -14 LUFS integrated / -1 dBTP (YouTube/Instagram reference).

`alignDrop` runs beat_map on the music (or reads `beatmap: <json>`), then starts the
song at drop_in_song - filmTime; if that is negative, the music enters late instead.

Adapted from claude-motion-design (skill/motion-design/scripts/audio_template.py, audio rules in
SKILL.md) and claude-remotion-skill (kids-animation-pilot scripts/build_audio.py). MIT, see
docs/unified/SOURCE_ATTRIBUTION.md.

Free and offline: numpy + ffmpeg. `synth` SFX come from tools/sfx_synth.py.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

SR = 48000


def decode(path: Path, sr: int = SR) -> np.ndarray:
    """Any audio/video file -> float stereo (n, 2) at `sr`. Mono is duplicated at unity
    (ffmpeg's own mono->stereo upmix would drop it 3 dB)."""
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                         "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        ch = int(pr.stdout.strip().split(",")[0])
    except ValueError:
        ch = 2
    mono = ch == 1
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1" if mono else "2", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    x = np.frombuffer(raw, dtype="<f4").astype(np.float64)
    return np.repeat(x[:, None], 2, axis=1) if mono else x.reshape(-1, 2)


def db(x: float) -> float:
    return 10 ** (x / 20.0)


def when(cue: dict, key: str, fps: float | None, default: float | None = None) -> float | None:
    if key in cue:
        return float(cue[key])
    if "frame" in cue:
        if not fps:
            raise ValueError(f"cue {cue} uses 'frame' but the sheet has no 'fps'")
        return float(cue["frame"]) / fps
    return default


def place(buf: np.ndarray, x: np.ndarray, start_s: float, sr: int, gain: float = 1.0) -> tuple[int, int]:
    i0 = int(round(start_s * sr))
    a, b = max(0, i0), min(len(buf), i0 + len(x))
    if b > a:
        buf[a:b] += x[a - i0:b - i0] * gain
    return a, b


def synth_sfx(name: str, sr: int, seed: int, duration: float | None) -> np.ndarray:
    import sfx_synth  # noqa: PLC0415 - optional, only for `synth` cues

    if name not in sfx_synth.EFFECTS:
        raise ValueError(f"unknown synth sfx '{name}' (have: {', '.join(sfx_synth.EFFECTS)})")
    fn = sfx_synth.EFFECTS[name][0]
    rng = np.random.default_rng(seed + zlib.crc32(name.encode()) % 1000)
    x = fn(sr, rng, duration) if duration else fn(sr, rng)
    x = x / (np.max(np.abs(x)) or 1.0) * 0.89
    return np.stack([x, x], axis=1)


def peak_offset(x: np.ndarray, sr: int, align: str = "peak") -> float:
    """Seconds from file start to the moment that must land on the hit."""
    if align == "start":
        return 0.0
    if align == "end":
        mono = np.abs(x).max(axis=1)
        nz = np.nonzero(mono > 1e-4)[0]
        return (nz[-1] if len(nz) else len(x) - 1) / sr
    return float(np.argmax(np.abs(x).max(axis=1))) / sr


def activity_envelope(vo: np.ndarray, sr: int, attack: float, release: float,
                      threshold_db: float = -40.0, win: float = 0.02) -> np.ndarray:
    """0..1 'voice present' per sample, with attack/release smoothing (for ducking)."""
    mono = vo.mean(axis=1)
    h = max(1, int(win * sr))
    n = int(np.ceil(len(mono) / h))
    padded = np.pad(mono, (0, n * h - len(mono)))
    rms = np.sqrt((padded.reshape(n, h) ** 2).mean(axis=1) + 1e-12)
    on = (20 * np.log10(rms) > threshold_db).astype(float)
    a = 1 - np.exp(-win / max(attack, 1e-3))
    r = 1 - np.exp(-win / max(release, 1e-3))
    out = np.zeros(n)
    v = 0.0
    for i, o in enumerate(on):
        v += (a if o > v else r) * (o - v)
        out[i] = v
    return np.repeat(out, h)[: len(mono)]


def resolve(base: Path, p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else (base / q)


def build(sheet: dict, base: Path, seed: int = 7) -> tuple[np.ndarray, dict, dict]:
    fps = sheet.get("fps")
    sr = int(sheet.get("sampleRate", SR))
    report: dict = {"sampleRate": sr, "music": None, "voiceover": [], "sfx": [], "warnings": []}

    vo_items = []
    for cue in sheet.get("voiceover", []):
        x = decode(resolve(base, cue["file"]), sr)
        vo_items.append((cue, x))
    sfx_items = []
    for cue in sheet.get("sfx", []):
        if "synth" in cue:
            x = synth_sfx(cue["synth"], sr, seed, cue.get("duration"))
            src = f"synth:{cue['synth']}"
        else:
            x = decode(resolve(base, cue["file"]), sr)
            src = cue["file"]
        sfx_items.append((cue, x, src))

    music = sheet.get("music")
    m_x = None
    m_start = 0.0
    m_song = 0.0
    if music:
        m_x = decode(resolve(base, music["file"]), sr)
        m_start = when(music, "at", fps, 0.0) or 0.0
        m_song = float(music.get("songStart", 0.0))
        if "alignDrop" in music:
            ad = music["alignDrop"]
            film_t = when(ad, "filmTime", fps)
            if "beatmap" in ad:
                bm = json.loads(resolve(base, ad["beatmap"]).read_text())
            else:
                import beat_map  # noqa: PLC0415

                bm = beat_map.analyse(str(resolve(base, music["file"])))
            drop = (bm.get("drop") or {}).get("time")
            if drop is None:
                report["warnings"].append("alignDrop: no drop found in the music; left unaligned")
            else:
                s = drop - film_t
                m_song, m_start = (s, m_start) if s >= 0 else (0.0, m_start - s)
                report["dropAlignment"] = {"dropInSong": drop, "dropInFilm": film_t,
                                           "songStart": round(m_song, 4), "musicEntersAt": round(m_start, 4)}

    # duration
    dur = sheet.get("duration")
    if dur is None:
        ends = [when(c, "at", fps, 0.0) + len(x) / sr for c, x in vo_items]
        ends += [when(c, "hit", fps, 0.0) + len(x) / sr for c, x, _ in sfx_items]
        if m_x is not None:
            ends.append(m_start + len(m_x) / sr - m_song)
        dur = max(ends) if ends else 1.0
    n = int(round(float(dur) * sr))

    stems = {"music": np.zeros((n, 2)), "voiceover": np.zeros((n, 2)), "sfx": np.zeros((n, 2))}

    for cue, x in vo_items:
        at = when(cue, "at", fps, 0.0)
        g = db(float(cue.get("gainDb", 0.0)))
        place(stems["voiceover"], x, at, sr, g)
        end = at + len(x) / sr
        report["voiceover"].append({"file": cue["file"], "at": round(at, 4), "end": round(end, 4)})
        if end > dur + 1e-3:
            report["warnings"].append(f"voiceover {cue['file']} ends at {end:.2f}s, after the mix ends ({dur}s): cut off")

    for cue, x, src in sfx_items:
        hit = when(cue, "hit", fps, when(cue, "at", fps, 0.0))
        align = cue.get("align", "peak" if "hit" in cue or "frame" in cue else "start")
        off = peak_offset(x, sr, align)
        start = hit - off
        g = db(float(cue.get("gainDb", -6.0)))
        place(stems["sfx"], x, start, sr, g)
        report["sfx"].append({"source": src, "hit": round(hit, 4), "align": align,
                              "peakOffset": round(off, 4), "fileStartsAt": round(start, 4)})
        if start < 0:
            report["warnings"].append(f"sfx {src}: starts {-start:.2f}s before 0; its head is cut")

    if m_x is not None:
        seg = m_x[int(round(m_song * sr)):]
        g = db(float(music.get("gainDb", -6.0)))
        place(stems["music"], seg, m_start, sr, g)
        # fades
        fi = float(music.get("fadeIn", 0.0))
        fo = float(music.get("fadeOut", min(1.0, dur / 5)))
        t = np.arange(n) / sr
        env = np.ones(n)
        if fi > 0:
            env *= np.clip((t - m_start) / fi, 0, 1)
        if fo > 0:
            env *= np.clip((dur - t) / fo, 0, 1)
        stems["music"] *= env[:, None]
        report["music"] = {"file": music["file"], "songStart": round(m_song, 4), "entersAt": round(m_start, 4),
                           "gainDb": float(music.get("gainDb", -6.0)), "fadeIn": fi, "fadeOut": fo}
        if len(seg) / sr + m_start < dur - 0.05:
            report["warnings"].append("music ends before the mix: it will go silent near the end")

        duck = sheet.get("duck", {"amountDb": -9.0, "attack": 0.08, "release": 0.35}) if vo_items else None
        if duck:
            act = activity_envelope(stems["voiceover"], sr, float(duck.get("attack", 0.08)),
                                    float(duck.get("release", 0.35)))
            gain = 1 - act * (1 - db(float(duck.get("amountDb", -9.0))))
            stems["music"] *= gain[:, None]
            report["duck"] = {**duck, "duckedSeconds": round(float((act > 0.5).sum()) / sr, 3)}

    mix = stems["music"] + stems["voiceover"] + stems["sfx"]
    pre_peak = float(np.max(np.abs(mix))) if n else 0.0
    report["prePeak"] = round(pre_peak, 4)
    if pre_peak > 1.0:
        # loudnorm will bring the level down anyway; scale so the float mix doesn't clip on write
        mix = mix / pre_peak * 0.98
        report["warnings"].append(f"pre-master peak {pre_peak:.2f} > 1.0: scaled before mastering (no clipping written)")
    report["duration"] = round(n / sr, 4)
    return mix, stems, report


def write_wav(path: Path, x: np.ndarray, sr: int) -> None:
    import wave

    pcm = np.round(np.clip(x, -1, 1) * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def master(raw_wav: Path, out: Path, lufs: float, tp: float, max_iter: int = 3) -> dict:
    """Gain to the LUFS target, then a 4x-oversampled limiter under the true-peak ceiling.

    ffmpeg's loudnorm alone falls back to dynamic mode (and can overshoot the true-peak
    ceiling) on short, punchy mixes, which is exactly what ads and reels are; a gain +
    oversampled limiter, re-measured and corrected, lands both numbers reliably.
    """
    from qc import measure_loudness  # noqa: PLC0415

    m1 = measure_loudness(raw_wav)
    if not m1 or m1.get("lufs") is None:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav), str(out)], check=True)
        return {"measured": None, "note": "loudness not measurable (silence?); written un-normalised"}
    margin = 0.3  # the limiter is sample-peak at 4x, not an inter-sample-peak limiter
    gain = lufs - m1["lufs"]
    tmp = out.with_suffix(".master.wav")
    enc = {".m4a": ["-c:a", "aac", "-b:a", "256k"], ".aac": ["-c:a", "aac", "-b:a", "256k"],
           ".mp3": ["-c:a", "libmp3lame", "-b:a", "256k"]}.get(out.suffix.lower(), ["-c:a", "pcm_s16le"])
    m3 = None
    for _ in range(max_iter + 1):
        af = (f"volume={gain:.3f}dB,aresample=192000,"
              f"alimiter=limit={db(tp - margin):.5f}:attack=1:release=60:level=0,aresample=48000")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav), "-af", af, "-c:a", "pcm_s16le", str(tmp)],
                       check=True)
        if out.suffix.lower() == ".wav":
            tmp.replace(out)
        else:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), *enc, str(out)], check=True)
        m3 = measure_loudness(out)  # measure what ships (lossy encoders overshoot peaks)
        if not m3 or m3["lufs"] is None:
            break
        lufs_ok = abs(m3["lufs"] - lufs) <= 0.3
        tp_ok = m3["true_peak"] is None or m3["true_peak"] <= tp
        if lufs_ok and tp_ok:
            break
        if not tp_ok:
            margin += (m3["true_peak"] - tp) + 0.1
        if not lufs_ok:
            gain += lufs - m3["lufs"]
    tmp.unlink(missing_ok=True)
    res = {"target": {"lufs": lufs, "truePeak": tp},
           "before": {"lufs": m1["lufs"], "truePeak": m1["true_peak"]},
           "after": {"lufs": m3 and m3["lufs"], "truePeak": m3 and m3["true_peak"]},
           "gainDb": round(gain, 2), "limiterMarginDb": round(margin, 2),
           "method": "gain + 4x oversampled limiter, encoded output re-measured and corrected"}
    if m3 and m3["lufs"] is not None and abs(m3["lufs"] - lufs) > 1.0:
        res["note"] = "integrated loudness > 1 LU off target: the limiter is working hard (very dynamic mix)"
    if m3 and m3["true_peak"] is not None and m3["true_peak"] > tp + 0.1:
        res["note"] = f"true peak {m3['true_peak']} dBTP is above the {tp} ceiling (lossy encoder overshoot?)"
    return res


def mux(video: Path, audio: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    # An AAC mix is copied (no second lossy pass; ffmpeg keeps its encoder-delay edit list,
    # so the audio stays sample-aligned); anything else is encoded once here.
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name",
                            "-of", "csv=p=0", str(audio)], capture_output=True, text=True)
    acodec = ["copy"] if probe.stdout.strip() == "aac" else ["aac", "-b:a", "256k"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio),
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", *acodec,
                    "-shortest", "-movflags", "+faststart", str(out)], check=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mix music + VO + SFX from a JSON cue sheet, master to -14 LUFS")
    ap.add_argument("sheet", help="cue sheet JSON (paths relative to the sheet's folder)")
    ap.add_argument("--out", required=True, help="output audio (.wav, .m4a, .mp3)")
    ap.add_argument("--stems", help="also write music/voiceover/sfx stems (pre-master) here")
    ap.add_argument("--no-master", action="store_true", help="skip loudness normalisation")
    ap.add_argument("--lufs", type=float, help="override master LUFS target")
    ap.add_argument("--true-peak", type=float, help="override master true-peak ceiling (dBTP)")
    ap.add_argument("--mux", help="video to put the mix on (video stream copied)")
    ap.add_argument("--mux-out", help="muxed output path (default <video>.mixed.mp4)")
    ap.add_argument("--seed", type=int, default=7, help="seed for synth SFX")
    ap.add_argument("--report", help="write the mix report JSON here (default <out>.mix.json)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    sheet_path = Path(a.sheet)
    sheet = json.loads(sheet_path.read_text())
    base = sheet_path.resolve().parent
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        mix, stems, report = build(sheet, base, a.seed)
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    sr = report["sampleRate"]
    if a.stems:
        sd = Path(a.stems)
        for k, v in stems.items():
            write_wav(sd / f"{k}.wav", v, sr)
        report["stems"] = str(sd)

    m = sheet.get("master", {})
    lufs = a.lufs if a.lufs is not None else float(m.get("lufs", -14.0))
    tp = a.true_peak if a.true_peak is not None else float(m.get("truePeak", -1.0))
    raw = out.with_suffix(".premaster.wav")
    write_wav(raw, mix, sr)
    if a.no_master:
        if out.suffix.lower() == ".wav":
            raw.replace(out)
        else:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), str(out)], check=True)
            raw.unlink(missing_ok=True)
    else:
        report["master"] = master(raw, out, lufs, tp)
        raw.unlink(missing_ok=True)
    report["out"] = str(out)
    if a.mux:
        mo = Path(a.mux_out) if a.mux_out else Path(a.mux).with_suffix(".mixed.mp4")
        mux(Path(a.mux), out, mo)
        report["muxed"] = str(mo)
    rp = Path(a.report) if a.report else out.with_suffix(".mix.json")
    rp.write_text(json.dumps(report, indent=1))
    if a.json:
        print(json.dumps(report, indent=1))
    else:
        print(f"mix -> {out} ({report['duration']} s)")
        if report.get("dropAlignment"):
            print(f"  drop aligned: {report['dropAlignment']}")
        for s in report["sfx"]:
            print(f"  sfx {s['source']:<22} hit {s['hit']:.3f}s  (peak +{s['peakOffset']:.3f}s, file at {s['fileStartsAt']:.3f}s)")
        if report.get("master"):
            mm = report["master"]
            print(f"  master: {mm.get('before')} -> {mm.get('after')}")
        for w in report["warnings"]:
            print(f"  warning: {w}")
        if report.get("muxed"):
            print(f"  muxed -> {report['muxed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
