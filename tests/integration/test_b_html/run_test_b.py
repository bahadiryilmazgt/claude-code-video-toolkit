#!/usr/bin/env python3
"""
TEST B — a 5-second music-synchronised HTML/Canvas film rendered by the seek(t) engine:

    project.py new (html-motion, house-tr, draft916) -> procedural song (sfx_synth) -> beat_map
    --drop-at 2.0 (the song's drop lands on the film's cut) -> audio_mix (SFX on beats, by peak,
    stems) -> SFX placement measured in the stem -> determinism (out-of-order seeks, 1 vs 4
    workers) -> final render with subframe motion blur -> blur measured on the ball -> render_qa
    -> project.py record

    uv run tests/integration/test_b_html/run_test_b.py

The project lands in .test-projects/test-b-<timestamp>/ (gitignored); results in
tests/integration/.out/test_b/. Exit 0 only if every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = ROOT / ".test-projects"
OUT = ROOT / "tests/integration/.out/test_b"
RENDER = ["node", str(ROOT / "tools/html_render.mjs")]
LANDINGS = [2.5, 3.0, 3.5, 4.0, 4.5]
BLUR_T = 98 / 30  # frame 98, mid-hop: the ball crosses the frame at ~24.5 px per frame


def run(cmd: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(f"$ {' '.join(cmd)}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}\n")
    return r


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def read_png(p: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "csv=p=0", str(p)],
                                   capture_output=True, text=True).stdout.strip().split(","))
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32)


def video_frame(video: Path, t: float, out: Path) -> Path:
    n = int(round(t * 30))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"select=eq(n\\,{n})", "-frames:v", "1",
                    "-fps_mode", "passthrough", str(out)], check=True)
    return out


BAND = (460, 730)  # rows the ball travels in (floor at 0.74 H = 710)


def ball_mask(img: np.ndarray) -> np.ndarray:
    """The violet ball: strong blue, weak green (white text and the cyan rings have high green)."""
    band = img[BAND[0]:BAND[1]]
    return (band[..., 2] >= 190) & (band[..., 1] < 150)


def ball_y(img: np.ndarray) -> float | None:
    ys, _ = np.nonzero(ball_mask(img))
    return float(np.median(ys)) + BAND[0] if len(ys) > 200 else None


def _transition(profile: np.ndarray, c: int, step: int) -> float:
    """Pixels between the 80% and 20% levels of the ball's edge, walking out from its core."""
    hi = profile[c]
    lo = profile[min(len(profile) - 1, max(0, c + step * 60))]
    if hi - lo < 40:
        return 0.0
    v80, v20 = lo + 0.8 * (hi - lo), lo + 0.2 * (hi - lo)
    i = c
    while 0 < i < len(profile) - 1 and profile[i] > v80:
        i += step
    j = i
    while 0 < j < len(profile) - 1 and profile[j] > v20:
        j += step
    return float(abs(j - i))


def edge_widths(img: np.ndarray) -> tuple[float, float]:
    """(horizontal, vertical) edge transition width of the ball, 20%-80%, on the blue channel along
    5-row / 5-column averaged profiles through its centre. A still ball has equal, anti-aliased
    edges (~1-2 px both ways); horizontal motion blur widens only the left/right transitions.
    Grain adds texture but no systematic width, so this is robust where a gradient sum is not."""
    m = ball_mask(img)
    ys, xs = np.nonzero(m)
    if len(ys) < 50:
        return 0.0, 0.0
    cy, cx = int(np.median(ys)) + BAND[0], int(np.median(xs))
    b = img[..., 2]
    row = b[cy - 2:cy + 3].mean(axis=0)
    col = b[:, cx - 2:cx + 3].mean(axis=1)
    h = (_transition(row, cx, -1) + _transition(row, cx, 1)) / 2
    v = (_transition(col, cy, -1) + _transition(col, cy, 1)) / 2
    return h, v


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default=f"test-b-{time.strftime('%Y%m%d-%H%M%S')}")
    ap.add_argument("--workers", default=str(min(4, os.cpu_count() or 2)))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    py = [sys.executable]
    times: dict[str, float] = {}
    checks: list[tuple[str, bool, str]] = []

    def step(label: str):
        class T:
            def __enter__(self):
                self.t = time.perf_counter()

            def __exit__(self, *exc):
                times[label] = round(time.perf_counter() - self.t, 2)
        return T()

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}{' — ' + detail if detail else ''}")

    t_all = time.perf_counter()
    with step("project_new"):
        r = run(py + ["tools/project.py", "--base", str(BASE), "new", a.name, "--template", "html-motion",
                      "--brand", "house-tr", "--format", "draft916", "--duration", "5",
                      "--brief", "5 s music-synced HTML motion test: beat words, drop flood, bouncing ball"])
    check("project.py new (html-motion)", r.returncode == 0, r.stderr.strip()[-200:])
    if r.returncode:
        return 1
    p = BASE / a.name
    check("brand.json copied for the HTML film", (p / "brand.json").exists())
    shutil.copy(HERE / "film.html", p / "film.html")
    shutil.copy(HERE / "mix.json", p / "mix.json")
    film = p / "film.html"

    # ---- music: an 8 s song with its drop at 4.0 s, aligned so the drop lands on film time 2.0
    music = p / "audio/music.wav"
    with step("music_synth"):
        r = run(py + ["tools/sfx_synth.py", "track", "--bpm", "120", "--duration", "8", "--drop-at", "4.0",
                      "--style", "drive", "--out", str(music)])
    check("procedural music", r.returncode == 0 and music.exists())
    with step("beat_map"):
        r = run(py + ["tools/beat_map.py", str(music), "--fps", "30", "--drop-at", "2.0",
                      "--truth", str(music.with_suffix(".beats.json")), "--out", str(p / "beatmap.json")])
    bm = json.loads((p / "beatmap.json").read_text()) if r.returncode == 0 else {}
    sc = bm.get("truthScore") or {}
    check("beat map vs ground truth: tempo, beats, drop", abs(bm.get("bpm", 0) - 120) < 1 and sc.get("beatRecall50ms", 0) >= 0.95
          and sc.get("dropErrorMs") is not None and sc["dropErrorMs"] <= 20, json.dumps(sc))
    al = bm.get("alignment") or {}
    check("song drop aligned to film 2.0 s", abs((al.get("dropInFilm") or 0) - 2.0) < 0.02 and abs((al.get("songStart") or 0) - 2.0) < 0.05,
          json.dumps({k: al.get(k) for k in ("songStart", "dropInFilm")}))

    # ---- mix: SFX by peak; verify placement independently in the SFX stem
    with step("audio_mix"):
        r = run(py + ["tools/audio_mix.py", str(p / "mix.json"), "--out", str(p / "audio/mix.m4a"), "--stems", str(p / "audio/stems")])
    mixrep = json.loads((p / "audio/mix.mix.json").read_text()) if (p / "audio/mix.mix.json").exists() else {}
    check("audio_mix", r.returncode == 0, json.dumps(mixrep.get("master", {}))[:200])
    sfx = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p / "audio/stems/sfx.wav"), "-f", "f32le", "-ac", "2", "-ar", "48000", "-"],
                         capture_output=True, check=True).stdout
    stem = np.frombuffer(sfx, np.float32).reshape(-1, 2).mean(axis=1)
    sys.path.insert(0, str(ROOT / "tools"))
    import audio_mix  # noqa: PLC0415 - the mixer's own synth: same seed, same waveform

    def placed_peak_ms(cue: dict) -> float:
        """Find the cue's own waveform in the stem by cross-correlation (cues overlap, so the
        argmax of the summed stem is not the cue's peak), then report where its peak landed."""
        x = audio_mix.synth_sfx(cue["synth"], 48000, 7, cue.get("duration"))
        off = audio_mix.peak_offset(x, 48000, cue.get("align", "peak"))
        tpl = x[:, 0]
        exp = int(round((cue["hit"] - off) * 48000))
        lags = range(exp - 2400, exp + 2401)
        ipk = int(np.argmax(np.abs(tpl)))  # correlate on the loudest 200 ms (a riser starts near silent)
        a0 = max(0, ipk - 4800)
        a1 = min(len(tpl), a0 + 9600)
        best = max(lags, key=lambda k: float(np.dot(stem[k + a0:k + a1], tpl[a0:a1])) if k + a0 >= 0 else -1e9)
        return float(round((best / 48000 + off - cue["hit"]) * 1000, 2))
    cues = json.loads((p / "mix.json").read_text())["sfx"]
    offsets = {f"{c['synth']}@{c['hit']}": placed_peak_ms(c) for c in cues}
    check("every SFX lands on its beat (peak, or end for the riser; found in the stem by cross-correlation, <= 1 ms)",
          max(abs(v) for v in offsets.values()) <= 1.0, f"offsets ms {offsets}")

    # ---- engine sanity + determinism
    r = run(RENDER + ["info", str(film)])
    info = json.loads(r.stdout) if r.returncode == 0 else {}
    check("html_render info: film loads, no page errors, beat map read", info.get("pageErrors") == [] and abs((info.get("beats") or {}).get("bpm", 0) - 120) < 1
          and (info.get("beats") or {}).get("drop") == 2, json.dumps({k: info.get(k) for k in ("beats", "cuts", "pageErrors", "chromium")}))
    with step("probe_out_of_order"):
        ra = run(RENDER + ["probe", str(film), "--at", "3.3", "1.2", "2.7", "0.75", "--out", str(p / "out/probe/a")])
        rb = run(RENDER + ["probe", str(film), "--at", "0.75", "1.2", "2.7", "3.3", "--out", str(p / "out/probe/b")])
    pa = {f.name.split("_", 2)[2]: md5(f) for f in (p / "out/probe/a").glob("p_*.png")}
    pb = {f.name.split("_", 2)[2]: md5(f) for f in (p / "out/probe/b").glob("p_*.png")}
    check("deterministic seek: same instant = same pixels in any order", ra.returncode == 0 and rb.returncode == 0 and len(pa) == 4 and pa == pb,
          f"{sum(pa.get(k) == pb.get(k) for k in pa)}/{len(pa)} identical")
    shutil.copy(p / "out/probe/b/sheet.png", OUT / "probe_sheet.png")
    with step("draft_1_worker"):
        r1 = run(RENDER + ["draft", str(film), "--workers", "1", "--out", str(p / "out/previews/draft-w1.mp4"), "--overwrite"])
    with step("draft_n_workers"):
        r4 = run(RENDER + ["draft", str(film), "--workers", a.workers, "--out", str(p / "out/previews/draft-w4.mp4"), "--overwrite"])
    same = r1.returncode == 0 and r4.returncode == 0 and md5(p / "out/previews/draft-w1.mp4") == md5(p / "out/previews/draft-w4.mp4")
    check(f"deterministic render: 1 worker == {a.workers} workers (byte-identical MP4)", same)

    # ---- final: subframe motion blur (6 x 180 degrees), hard cut at the drop protected
    final = Path(run(py + ["tools/project.py", "--base", str(BASE), "next-output", a.name, "final"]).stdout.strip())
    with step("render_final"):
        r = run(RENDER + ["render", str(film), "--out", str(final), "--subframes", "6", "--shutter", "0.5", "--workers", a.workers])
    man = json.loads(final.with_suffix(".render.json").read_text()) if final.with_suffix(".render.json").exists() else {}
    check("final render", r.returncode == 0 and final.exists(), str(final.relative_to(ROOT)))
    if not final.exists():
        return 1
    check("manifest: subframes, cut protection, frame count verified", man.get("subframes") == 6 and 2.0 in (man.get("cuts") or [])
          and man.get("frameCountVerified"), json.dumps({k: man.get(k) for k in ("subframes", "shutter", "cuts", "captures", "staticFrames", "frameCountVerified")}))

    # motion blur, measured: the ball in a probe still (one instant) vs in the final frame (6 subframes)
    run(RENDER + ["probe", str(film), "--at", str(BLUR_T), "--out", str(p / "out/probe/blur")])
    still = next((p / "out/probe/blur").glob("p_*.png"))
    fh, fv = edge_widths(read_png(video_frame(final, BLUR_T, p / "out/probe/blur/final_frame.png")))
    sh, sv = edge_widths(read_png(still))
    check("motion blur widens the moving ball's leading/trailing edges only (final vs one instant)",
          sh > 0 and sv > 0 and fv > 0 and fh >= 3 * sh and fh >= 2.5 * fv,
          f"edge 20-80% width px (horizontal/vertical): one instant {sh:.1f}/{sv:.1f}, final {fh:.1f}/{fv:.1f}")

    # picture/sound sync measured on the hits themselves: the frame where the ball is lowest
    # (on the floor) vs the beat its thump peaks on
    nfr = 150
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(final), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(nfr, 960, 540, 3)
    ys = [ball_y(frames[i].astype(np.float32)) for i in range(nfr)]
    land_err = []
    for hit in LANDINGS:
        c = int(round(hit * 30))
        win = [(ys[i] if ys[i] is not None else -1, i) for i in range(c - 5, min(nfr, c + 6))]
        land_err.append(max(win)[1] - c)
    check("ball lands on the frame its thump peaks on (<= 1 frame)", all(abs(e) <= 1 for e in land_err), f"frame offsets {land_err}")

    # ---- QA
    qa_dir = p / "out/qa" / final.stem
    with step("render_qa"):
        r = run(py + ["tools/render_qa.py", str(final), "--format", "draft916", "--duration", "5",
                      "--audio-ref", str(p / "audio/mix.m4a"), "--out-dir", str(qa_dir)])
    rep = json.loads((qa_dir / "report.json").read_text())
    tech, aud, sync = rep.get("technical", {}), rep.get("audio", {}), rep.get("sync", {})
    check("render_qa: 0 errors, 0 warnings", rep["errors"] == 0 and rep["warnings"] == 0, f"{rep['errors']} errors, {rep['warnings']} warnings")
    check("540x960 @ 30 fps, 5.0 s, 150 frames", (tech.get("width"), tech.get("height"), tech.get("frames")) == (540, 960, 150)
          and abs(tech.get("duration", 0) - 5) < 0.034, f"{tech.get('width')}x{tech.get('height')}, {tech.get('duration')} s, {tech.get('frames')} frames")
    check("h264 yuv420p bt709 tv, faststart", (tech.get("codec"), tech.get("pixFmt"), tech.get("colorSpace"), tech.get("colorRange")) == ("h264", "yuv420p", "bt709", "tv")
          and tech.get("faststart"), f"{tech.get('codec')} {tech.get('pixFmt')} {tech.get('colorSpace')} {tech.get('colorRange')}")
    check("loudness -14 LUFS ±1, true peak <= -1 dBTP", aud.get("lufs") is not None and abs(aud["lufs"] + 14) <= 1 and aud.get("truePeak", 0) <= -1.0,
          f"{aud.get('lufs')} LUFS, {aud.get('truePeak')} dBTP")
    check("delivered audio == mix (A/V offset <= 1 frame)", sync.get("offsetVsRefMs") is not None and abs(sync["offsetVsRefMs"]) <= 34,
          f"{sync.get('offsetVsRefMs')} ms")

    run(py + ["tools/project.py", "--base", str(BASE), "record", a.name, str(final), "--kind", "final", "--qa", str(qa_dir / "report.json")])
    pj = json.loads((p / "project.json").read_text())
    check("project.json: final recorded, phase complete", pj.get("phase") == "complete", f"phase {pj.get('phase')}")

    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(final), "-vf",
                    "select='not(mod(n\\,13))',scale=180:-2,tile=6x2:padding=4:color=white", "-frames:v", "1",
                    "-fps_mode", "passthrough", str(OUT / "contact.png")], check=False)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(still), "-i", str(p / "out/probe/blur/final_frame.png"),
                    "-filter_complex", "[0:v]crop=540:300:0:460[a];[1:v]crop=540:300:0:460[b];[a][b]vstack", str(OUT / "blur_compare.png")], check=False)
    shutil.copy(final, OUT / "test_b.mp4")
    times["total"] = round(time.perf_counter() - t_all, 2)
    ok_all = all(c[1] for c in checks)
    res = {"test": "B", "passed": ok_all, "project": str(p.relative_to(ROOT)), "video": str(final.relative_to(ROOT)),
           "seconds": times, "checks": [{"name": n, "ok": o, "detail": d} for n, o, d in checks],
           "render": {k: man.get(k) for k in ("subframes", "shutter", "cuts", "captures", "staticFrames", "captureSeconds", "encodeSeconds", "elapsedSeconds", "chromium")},
           "qa": {"errors": rep["errors"], "warnings": rep["warnings"], "info": [f["message"] for f in rep["findings"] if f["level"] == "info"]},
           "beatMap": {"bpm": bm.get("bpm"), "truthScore": sc, "alignment": al}, "sfxPlacementErrorsMs": offsets,
           "landingFrameOffsets": land_err, "edgeWidthPx": {"oneInstant": [sh, sv], "final": [fh, fv]}}
    (OUT / "results.json").write_text(json.dumps(res, indent=2))
    print(f"\nTEST B {'PASS' if ok_all else 'FAIL'} in {times['total']} s  ->  {OUT.relative_to(ROOT)}/results.json")
    print("  " + ", ".join(f"{k} {v}s" for k, v in times.items()))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
