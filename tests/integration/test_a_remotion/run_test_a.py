#!/usr/bin/env python3
"""
TEST A — a 5-second vertical Remotion motion film, built the way /video builds one:

    project.py new (motion-graphics, house-tr brand, draft916)  ->  custom easing tokens
    -> procedural music (sfx_synth) -> beat_map check -> audio_mix (SFX by peak, -14 LUFS)
    -> tsc -> probe stills -> render -> render_qa -> project.py record

    uv run tests/integration/test_a_remotion/run_test_a.py
    uv run tests/integration/test_a_remotion/run_test_a.py --npm-ci   # fresh node_modules

The project lands in .test-projects/test-a-<timestamp>/ (gitignored, never overwritten);
results in tests/integration/.out/test_a/. Exit 0 only if every check passes.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = ROOT / ".test-projects"
OUT = ROOT / "tests/integration/.out/test_a"
TEMPLATE = ROOT / "templates/motion-graphics"
PROBE_FRAMES = [20, 46, 75, 120]  # hook, flood midpoint (1.5 s), counter, list


def run(cmd: list[str], cwd: Path = ROOT, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.stderr.write(f"$ {' '.join(cmd)}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}\n")
    return r


def deep_merge(a: dict, b: dict) -> dict:
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            deep_merge(a[k], v)
        else:
            a[k] = v
    return a


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default=f"test-a-{time.strftime('%Y%m%d-%H%M%S')}")
    ap.add_argument("--npm-ci", action="store_true", help="install node_modules in the project instead of linking the template's")
    ap.add_argument("--concurrency", default=str(min(4, os.cpu_count() or 2)))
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
    # 1. project
    with step("project_new"):
        r = run(py + ["tools/project.py", "--base", str(BASE), "new", a.name, "--template", "motion-graphics",
                      "--brand", "house-tr", "--format", "draft916", "--duration", "5", "--json",
                      "--brief", "5 s vertical motion test: kinetic type, counter, staggered list, beat-synced flood"])
    check("project.py new", r.returncode == 0, r.stderr.strip()[-200:])
    if r.returncode:
        return 1
    p = BASE / a.name
    cfg = p / "src/config"
    shutil.copy(HERE / "film.ts", cfg / "film.ts")
    bm = json.loads((cfg / "brand-motion.json").read_text())
    check("brand motion block applied", "spring" in bm, f"keys {sorted(bm)}")
    (cfg / "brand-motion.json").write_text(json.dumps(deep_merge(bm, json.loads((HERE / "motion-overrides.json").read_text())), indent=2))
    shutil.copy(HERE / "mix.json", p / "mix.json")
    check("brand.ts generated from brand", "House (TR)" in (cfg / "brand.ts").read_text() or "7C3AED" in (cfg / "brand.ts").read_text().upper())

    # 2. node_modules
    with step("node_modules"):
        if not a.npm_ci and (TEMPLATE / "node_modules").exists():
            os.symlink(TEMPLATE / "node_modules", p / "node_modules")
            ok, how = True, "linked from template"
        else:
            r = run(["npm", "ci", "--no-audit", "--no-fund"], cwd=p)
            ok, how = r.returncode == 0, "npm ci"
    check("node_modules", ok, how)

    # 3. audio: a 9 s bed whose drop is 4.0 s into the song; beat_map measures it and aligns
    #    the drop onto film time 1.5 s (the colorFlood cut); the mix and the film both use that map
    music = p / "public/audio/music/music.wav"
    with step("music_synth"):
        r = run(py + ["tools/sfx_synth.py", "track", "--bpm", "120", "--duration", "9", "--drop-at", "4.0",
                      "--style", "drive", "--out", str(music)])
    check("procedural music", r.returncode == 0 and music.exists())
    with step("beat_map"):
        r = run(py + ["tools/beat_map.py", str(music), "--fps", "30", "--drop-at", "1.5",
                      "--truth", str(music.with_suffix(".beats.json")), "--out", str(music.with_name("beatmap.json"))])
    bmap = json.loads(music.with_name("beatmap.json").read_text()) if r.returncode == 0 else {}
    bpm = bmap.get("bpm", 0)
    drop = (bmap.get("drop") or {}).get("time") if isinstance(bmap.get("drop"), dict) else bmap.get("drop")
    al = bmap.get("alignment") or {}
    check("beat_map tempo 120 BPM", abs(bpm - 120) < 1.0, f"{bpm}")
    check("beat_map drop at 4.0 s in the song", drop is not None and abs(float(drop) - 4.0) <= 0.05, f"{drop}")
    check("drop aligned to film 1.5 s (song starts 2.5 s in)", abs((al.get("songStart") or 0) - 2.5) <= 0.05
          and abs((al.get("dropInFilm") or 0) - 1.5) <= 0.05, json.dumps({k: al.get(k) for k in ("songStart", "musicDelay", "dropInFilm")}))
    with step("audio_mix"):
        r = run(py + ["tools/audio_mix.py", str(p / "mix.json"), "--out", str(p / "public/audio/mix.m4a")])
    mixrep = {}
    mr = p / "public/audio/mix.mix.json"
    if mr.exists():
        mixrep = json.loads(mr.read_text())
    check("audio_mix", r.returncode == 0 and (p / "public/audio/mix.m4a").exists(), r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")

    # 4. type-check
    with step("typecheck"):
        r = run(["npx", "tsc", "--noEmit"], cwd=p)
    check("tsc --noEmit (template + lib)", r.returncode == 0, (r.stdout + r.stderr).strip()[:300])

    # 5. probe stills (look before rendering)
    stills = []
    with step("probe_stills"):
        for f in PROBE_FRAMES:
            out = p / f"out/probe/f{f:03d}.png"
            r = run(["npx", "remotion", "still", "MotionGraphics", str(out), f"--frame={f}"], cwd=p)
            if r.returncode == 0:
                stills.append(out)
    check("probe stills", len(stills) == len(PROBE_FRAMES), f"{len(stills)}/{len(PROBE_FRAMES)}")
    if stills:
        run(["ffmpeg", "-v", "error", "-y", *sum((["-i", str(s)] for s in stills), []), "-filter_complex",
             f"{''.join(f'[{i}:v]' for i in range(len(stills)))}hstack=inputs={len(stills)}", str(OUT / "probe.png")])

    # 6. render (versioned path from the project manager). The picture is rendered muted and
    #    the mastered mix muxed by ffmpeg: Remotion's own AAC track lands 2048 samples (42.7 ms)
    #    late (no encoder-delay edit list), measured on Remotion 4.0.529.
    final = Path(run(py + ["tools/project.py", "--base", str(BASE), "next-output", a.name, "final"]).stdout.strip())
    silent = p / "out/previews" / f"{final.stem}.silent.mp4"
    with step("render"):
        r = run(["npx", "remotion", "render", "MotionGraphics", str(silent), "--muted", f"--concurrency={a.concurrency}"], cwd=p)
    check("remotion render (muted)", r.returncode == 0 and silent.exists(), str(silent.relative_to(ROOT)))
    with step("mux"):
        r = run(py + ["tools/audio_mix.py", str(p / "mix.json"), "--out", str(p / "public/audio/mix.m4a"),
                      "--mux", str(silent), "--mux-out", str(final)])
    check("mix muxed onto the picture", r.returncode == 0 and final.exists(), str(final.relative_to(ROOT)))
    if not final.exists():
        return 1

    # 7. QA
    qa_dir = p / "out/qa" / final.stem
    with step("render_qa"):
        r = run(py + ["tools/render_qa.py", str(final), "--format", "draft916", "--duration", "5",
                      "--audio-ref", str(p / "public/audio/mix.m4a"), "--out-dir", str(qa_dir)])
    rep = json.loads((qa_dir / "report.json").read_text())
    tech = rep.get("technical", {})
    check("render_qa: 0 errors", rep["errors"] == 0, f"{rep['errors']} errors, {rep['warnings']} warnings")
    check("540x960 @ 30 fps", (tech.get("width"), tech.get("height")) == (540, 960) and abs((tech.get("fps") or 0) - 30) < 0.01,
          f"{tech.get('width')}x{tech.get('height')} @ {tech.get('fps')}")
    check("duration 5.0 s / 150 frames", abs((tech.get("duration") or 0) - 5.0) <= 1 / 30 and tech.get("frames") in (150, None),
          f"{tech.get('duration')} s, {tech.get('frames')} frames")
    check("h264 yuv420p bt709", (tech.get("codec"), tech.get("pixFmt"), tech.get("colorSpace")) == ("h264", "yuv420p", "bt709"),
          f"{tech.get('codec')} {tech.get('pixFmt')} {tech.get('colorSpace')}")
    aud = rep.get("audio", {})
    check("loudness -14 LUFS ±1, true peak <= -1 dBTP",
          aud.get("lufs") is not None and abs(aud["lufs"] + 14) <= 1 and aud.get("truePeak", 0) <= -0.95,
          f"{aud.get('lufs')} LUFS, {aud.get('truePeak')} dBTP")
    sync = rep.get("sync", {})
    off = sync.get("offsetVsRefMs")
    check("A/V: delivered audio matches the mix within 1 frame", off is not None and abs(off) <= 34, f"{off} ms")

    # 8. record in project.json
    with step("record"):
        r = run(py + ["tools/project.py", "--base", str(BASE), "record", a.name, str(final), "--kind", "final",
                      "--qa", str(qa_dir / "report.json")])
    pj = json.loads((p / "project.json").read_text())
    check("project.json: final recorded, phase complete", pj.get("phase") == "complete" and pj["renders"][-1]["qa"]["passed"],
          f"phase {pj.get('phase')}")

    # evidence for review
    run(["ffmpeg", "-v", "error", "-y", "-i", str(final), "-vf",
         "select='not(mod(n\\,13))',scale=180:-2,tile=6x2:padding=4:color=white", "-frames:v", "1",
         "-fps_mode", "passthrough", str(OUT / "contact.png")])
    shutil.copy(final, OUT / "test_a.mp4")
    times["total"] = round(time.perf_counter() - t_all, 2)
    ok_all = all(c[1] for c in checks)
    res = {"test": "A", "passed": ok_all, "project": str(p.relative_to(ROOT)), "video": str(final.relative_to(ROOT)),
           "seconds": times, "checks": [{"name": n, "ok": o, "detail": d} for n, o, d in checks],
           "qa": {"errors": rep["errors"], "warnings": rep["warnings"],
                  "findings": [f for f in rep["findings"] if f["level"] != "info"],
                  "info": [f["message"] for f in rep["findings"] if f["level"] == "info"]},
           "beatMap": {"bpm": bpm, "drop": drop, "alignment": al, "truthScore": bmap.get("truthScore")}, "mix": {k: mixrep.get(k) for k in ("lufs", "truePeak") if k in mixrep}}
    (OUT / "results.json").write_text(json.dumps(res, indent=2))
    print(f"\nTEST A {'PASS' if ok_all else 'FAIL'} in {times['total']} s  ->  {OUT.relative_to(ROOT)}/results.json")
    print("  " + ", ".join(f"{k} {v}s" for k, v in times.items()))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
