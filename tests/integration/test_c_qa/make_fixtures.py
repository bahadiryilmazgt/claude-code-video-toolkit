#!/usr/bin/env python3
"""
TEST C fixtures: procedurally generated videos with KNOWN defects, plus clean
controls that contain intentional cuts, fades, holds, flashes and loops, so the QA
tools can be checked for both detection and false positives.

    uv run tests/integration/test_c_qa/make_fixtures.py --out tests/integration/.out/qa

Every fixture is 360x640, 30 fps, H.264 crf 18 (real codec noise), AAC audio mastered
to -14 LUFS with tools/audio_mix.py's mastering (except the clipping fixture).
Writes fixtures.json: name -> {file, expect, args}. All original, no external assets.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))

W, H, FPS, SR = 360, 640, 30, 48000


def background() -> np.ndarray:
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(0, 1, W)[None, :, None]
    top = np.array([24, 28, 52], np.float32)
    bot = np.array([60, 24, 70], np.float32)
    bg = top * (1 - y) + bot * y + 10 * x
    bg = np.broadcast_to(bg, (H, W, 3)).copy()
    bg[80:96, 40:320] = (220, 220, 235)   # a "title bar"
    bg[110:122, 40:240] = (150, 150, 170)
    return bg


BG = background()


def draw_box(img: np.ndarray, cx: float, cy: float, size: int = 70, color=(255, 92, 54)) -> None:
    x0, y0 = int(round(cx - size / 2)), int(round(cy - size / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + size), min(H, y0 + size)
    if xb > xa and yb > ya:
        img[ya:yb, xa:xb] = color


def circle_pos(t: float, period: float) -> tuple[float, float]:
    a = 2 * np.pi * t / period
    return W / 2 + 110 * np.cos(a), H / 2 + 110 * np.sin(a)


def frames_circle(n: int, period: float) -> list[np.ndarray]:
    out = []
    for i in range(n):
        f = BG.copy()
        draw_box(f, *circle_pos(i / FPS, period))
        out.append(f)
    return out


def ease_in_out(t: float) -> float:
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def encode(frames: list[np.ndarray], audio: np.ndarray | None, out: Path, crf: int = 18, master: bool = True) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    vid = out.with_suffix(".video.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                          "-color_range", "tv", "-movflags", "+faststart", str(vid)], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    if audio is None:
        vid.replace(out)
        return
    wav = out.with_suffix(".audio.wav")
    write_wav(wav, audio)
    if master:
        # master the ENCODED audio (AAC overshoots transients by 1-2 dB): tools/audio_mix.py
        import audio_mix

        m4a = out.with_suffix(".audio.m4a")
        audio_mix.master(wav, m4a, -14.0, -1.0)
        src, acodec = m4a, ["-c:a", "copy"]
    else:
        src, acodec = wav, ["-c:a", "aac", "-b:a", "192k"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(vid), "-i", str(src), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", *acodec, "-movflags", "+faststart", str(out)], check=True)
    vid.unlink()
    wav.unlink()
    if master:
        src.unlink()


def write_wav(path: Path, x: np.ndarray, clip: bool = True) -> None:
    import wave

    y = np.clip(x, -1, 1) if clip else x
    pcm = np.round(y * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def music_bed(seconds: float, hits: list[float] | None = None, seed: int = 3) -> np.ndarray:
    """Soft chord bed + optional clicks at `hits`, mastered to -14 LUFS / -1 dBTP."""
    import audio_mix

    t = np.arange(int(seconds * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * t) for f in (220, 277.2, 329.6)) * 0.08
    x *= np.minimum(1, t / 0.05) * np.minimum(1, (seconds - t) / 0.2)
    for h in hits or []:
        i = int(h * SR)
        n = int(0.06 * SR)
        rng = np.random.default_rng(seed + i)
        burst = rng.uniform(-1, 1, n) * np.exp(-np.arange(n) / (0.01 * SR)) * 0.6
        x[i:i + n] += burst[: len(x[i:i + n])]
    tmp = Path(sys.argv[0]).parent / ".tmp_master"
    tmp.mkdir(exist_ok=True)
    raw, mastered = tmp / "raw.wav", tmp / "master.wav"
    write_wav(raw, x)
    audio_mix.master(raw, mastered, -14.0, -1.0)
    y = audio_mix.decode(mastered)[:, 0]
    raw.unlink()
    mastered.unlink()
    tmp.rmdir()
    return y


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "tests/integration/.out/qa"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fx: dict[str, dict] = {}
    dur = 4.0
    n = int(dur * FPS)
    bed = music_bed(dur)

    def add(name, frames, audio, expect, args=None, desc="", master=True):
        f = out / f"{name}.mp4"
        encode(frames, audio, f, master=master)
        fx[name] = {"file": str(f), "expect": expect, "args": args or [], "description": desc}
        print(f"  {name:<22} {desc}")

    clean = frames_circle(n, period=dur)
    # --- clean controls ---------------------------------------------------------
    add("clean_loop", clean, bed, {"errors": 0, "warnings": 0}, ["--loop"],
        "smooth circular motion, period = duration: a seamless loop")

    two = frames_circle(n // 2, dur) + [np.full((H, W, 3), (230, 230, 210), np.float32) for _ in range(n - n // 2)]
    for i, f in enumerate(two[n // 2:]):
        draw_box(f, 60 + 240 * ease_in_out(min(1, i / 40)), H / 2, 90, (30, 90, 200))
    add("clean_cut_declared", two, bed, {"errors": 0, "warnings": 0}, ["--cuts", "2.0"], "hard cut to a new scene at 2.0 s (declared)")
    add("clean_cut_undeclared", two, bed, {"errors": 0, "warnings": 0}, [], "same hard cut, undeclared (edits cut all the time)")

    fade = []
    for i, f in enumerate(clean):
        k = 1.0
        if 50 <= i < 60:
            k = 1 - (i - 49) / 10
        elif 60 <= i < 63:
            k = 0.0
        elif 63 <= i < 73:
            k = (i - 62) / 10
        fade.append(f * k)
    add("clean_fade_black", fade, bed, {"errors": 0, "warnings": 0}, [], "fade through black (intentional dip)")

    hold = []
    for i in range(n):
        tt = i / FPS
        if tt < 1.2:
            x = 60 + 240 * ease_in_out(tt / 1.2)
        elif tt < 2.4:
            x = 300
        else:
            x = 300 - 240 * ease_in_out(min(1, (tt - 2.4) / 1.2))
        f = BG.copy()
        draw_box(f, x, H / 2)
        hold.append(f)
    add("clean_eased_hold", hold, bed, {"errors": 0, "warnings": 0}, [], "eases into a 1.2 s hold and out again")

    flash_decl = [f.copy() for f in clean]
    flash_decl[45] = np.full((H, W, 3), 245, np.float32)
    add("clean_flash_declared", flash_decl, bed, {"errors": 0, "warnings": 0}, ["--flashes", "1.5"], "white flash frame, declared")

    still = [BG.copy() for _ in range(n)]
    add("clean_static", still, bed, {"errors": 0, "warnings": 0}, [], "a held title card (stationary scene)")

    # a stat card: a big 7-segment counter easing out to 150 (fast multi-digit changes, then
    # sparse ticks that repeat frames irregularly; 146-147-147-148 reads like a two-frame
    # flash in pixel terms because 6 and 8 differ by one segment), a caption fading in
    # elsewhere, and sparse low-amplitude grain like Remotion's FilmGrain (d ~ 0.07)
    segs = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 5: "acdfg", 6: "acdefg", 7: "abc", 8: "abcdefg", 9: "abcdfg"}

    def digit(img, x0, y0, v, w=86, h=160, th=18, col=(240, 240, 245)):
        r = {"a": (x0, y0, w, th), "d": (x0, y0 + h - th, w, th), "g": (x0, y0 + h // 2 - th // 2, w, th),
             "f": (x0, y0, th, h // 2), "b": (x0 + w - th, y0, th, h // 2), "e": (x0, y0 + h // 2, th, h // 2),
             "c": (x0 + w - th, y0 + h // 2, th, h // 2)}
        for sname in segs[v]:
            x, y, ww, hh = r[sname]
            img[y:y + hh, x:x + ww] = col

    rng = np.random.default_rng(7)
    counter = []
    for i in range(n):
        tt = i / FPS
        f = BG.copy()
        v = int(round(150 * (1 - (1 - min(1.0, tt / 2.6)) ** 4)))
        for k, ch in enumerate(f"{v:3d}"):
            if ch != " ":
                digit(f, 34 + k * 100, 220, int(ch))
        cap = min(1.0, max(0.0, (tt - 1.8) / 1.6))  # slow caption fade, 1.8-3.4 s
        f[440:460, 40:300] = f[440:460, 40:300] * (1 - cap) + np.array([170, 170, 190], np.float32) * cap
        g = (rng.random((H // 8 + 1, W // 8 + 1)) < 0.01) * rng.choice([-3.0, 3.0], (H // 8 + 1, W // 8 + 1))
        f += np.kron(g, np.ones((8, 8)))[:H, :W, None]  # grain: new every frame
        counter.append(np.clip(f, 0, 255))
    add("clean_counter_grain", counter, bed, {"errors": 0, "warnings": 0}, [],
        "counter easing out (stepped ticks) while a caption fades in, with per-frame grain")

    # --- defects -----------------------------------------------------------------
    blk = [f.copy() for f in clean]
    blk[60] = np.zeros((H, W, 3), np.float32)
    add("defect_black_frame", blk, bed, {"errors": 1, "must": [["error", "visual", "black frame"]]}, [],
        "one unintended black frame at 2.0 s")

    fl = [f.copy() for f in clean]
    fl[45] = np.full((H, W, 3), 245, np.float32)
    add("defect_flash", fl, bed, {"errors": 1, "must": [["error", "visual", "single-frame"]]}, [],
        "one unintended white frame at 1.5 s")

    fz = [f.copy() for f in clean]
    for i in range(50, 71):
        fz[i] = fz[50].copy()
    add("defect_freeze", fz, bed, {"errors": 1, "must": [["error", "visual", "unexpected freeze"]]}, [],
        "motion stops dead for 0.7 s mid-move")

    lin = []
    for i in range(n):
        f = BG.copy()
        draw_box(f, 50 + 260 * i / (n - 1), H / 2)
        lin.append(f)
    add("defect_broken_loop", lin, bed, {"errors": 1, "must": [["error", "visual", "loop seam"]]}, ["--loop"],
        "left-to-right move claimed as a loop")

    pop = []
    for i in range(n):
        tt = i / FPS
        x = 60 + 240 * ease_in_out(min(1, tt / 3.0))
        if i == 40:
            x += 70  # one-frame position jump, back on track next frame -> reads as a flash/pop
        f = BG.copy()
        draw_box(f, x, H / 2)
        pop.append(f)
    add("defect_pop", pop, bed, {"errors": 1, "must": [["error", "visual", "flash"]]}, [],
        "box jumps 70 px for one frame (glitch)")

    jump = []
    for i in range(n):
        tt = i / FPS
        x = 60 + 120 * ease_in_out(min(1, tt / 3.0)) + (90 if i >= 40 else 0)
        f = BG.copy()
        draw_box(f, x, H / 2)
        jump.append(f)
    add("defect_position_jump", jump, bed, {"warnings": 1, "must": [["warning", "visual", "animation pop"]]}, [],
        "box teleports 90 px at frame 40 and stays (discontinuity)")

    t = np.arange(int(dur * SR)) / SR
    hot = np.sin(2 * np.pi * 110 * t) * 0.4
    hot[int(1.0 * SR):int(1.5 * SR)] *= 3.5  # driven into full scale -> clipped flat tops
    add("defect_clipping", clean, np.clip(hot, -1, 1), {"errors": 1, "must": [["error", "audio", "clipping"]]}, ["--loop"],
        "0.5 s of hard-clipped audio (encoded as-is, not mastered)", master=False)

    # A/V offset: clicks on visual hits, audio shifted 200 ms late
    hits = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]
    pulse = []
    for i in range(n):
        tt = i / FPS
        f = BG.copy()
        k = sum(np.exp(-(tt - h) / 0.08) for h in hits if tt >= h - 1e-6)
        f = f + min(1.0, k) * 120
        draw_box(f, W / 2, H / 2, 70 + int(60 * min(1.0, k)))
        pulse.append(f)
    synced = music_bed(dur, hits)
    add("clean_av_sync", pulse, synced, {"errors": 0, "warnings": 0}, [], "visual hits with clicks on the same frames")
    late = np.concatenate([np.zeros(int(0.2 * SR)), synced])[: len(synced)]
    ref = out / "av_ref.wav"
    write_wav(ref, synced)
    add("defect_av_offset", pulse, late, {"errors": 1, "must": [["error", "sync", "late"]]}, ["--audio-ref", str(ref)],
        "audio 200 ms late against the reference mix")

    # audio-only clipping fixture (stems are QA'd too)
    wavc = out / "defect_clipping_stem.wav"
    write_wav(wavc, np.clip(hot, -1, 1))
    fx["defect_clipping_stem"] = {"file": str(wavc), "expect": {"errors": 1, "must": [["error", "audio", "clipping"]]},
                                  "args": [], "description": "audio-only stem with clipping"}
    (out / "fixtures.json").write_text(json.dumps(fx, indent=1))
    print(f"{len(fx)} fixtures -> {out / 'fixtures.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
