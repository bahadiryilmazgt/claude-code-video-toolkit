#!/usr/bin/env python3
"""
TEST E — fresh-clone reproduction: the unified system works from a clean checkout of the pushed
branch, with nothing but the documented setup (`uv sync`, `npm install`), and needs neither
source repository (claude-remotion-skill, claude-motion-design) at runtime.

    python3 tests/integration/test_e_fresh/run_test_e.py --dir /some/empty/scratch/dir
        [--repo URL] [--branch NAME]          # default: this checkout's origin + current branch

Standard library only, so it runs before `uv sync`. It clones into --dir/toolkit, then checks:
clone == remote branch head; no runtime reference to the source repos or to this machine;
uv sync into a new .venv; Python imports; skill / command / registry discovery the way a new
Claude Code session finds them; engine selection from a brief; a Remotion project created,
built with its build.sh (npm install, music, beat map, silent render, mix + mux, render_qa,
record); an HTML project created and rendered (beat map, mix, draft, render_qa, record); the
projects reopened from disk by a new process (status, list, versioned next output); the
approval gate. Results: tests/integration/.out/test_e/results.json in THIS checkout.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SELF_ROOT = HERE.parents[2]
OUT = SELF_ROOT / "tests/integration/.out/test_e"
checks: list[tuple[str, bool, str]] = []
times: dict[str, float] = {}
# paths of the machine this was built on; assembled from parts so this file does not match itself
MACHINE_PATHS = re.compile("|".join(re.escape(x) for x in ("/tmp/" + "claude", "/home/" + "user/", "scratch" + "pad/")))
SOURCE_USE = re.compile(r"github\.com/[^\s\"']*claude-(remotion-skill|motion-design)"
                        r"|claude-(remotion-skill|motion-design)/[A-Za-z0-9_.-]+")
ENV = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "PYTHONPATH")}


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)


def sh(cmd: list[str] | str, cwd: Path, timeout: int = 1200) -> subprocess.CompletedProcess:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=ENV,
                           shell=isinstance(cmd, str))
    except subprocess.TimeoutExpired as e:
        r = subprocess.CompletedProcess(cmd, 124, e.stdout or "", f"timeout after {timeout}s")
    if r.returncode not in (0,):
        sys.stderr.write(f"$ {cmd if isinstance(cmd, str) else ' '.join(cmd)}  (exit {r.returncode})\n{(r.stdout or '')[-1500:]}\n{(r.stderr or '')[-1500:]}\n")
    return r


class step:
    def __init__(self, label: str):
        self.label = label

    def __enter__(self):
        self.t = time.perf_counter()

    def __exit__(self, *exc):
        times[self.label] = round(time.perf_counter() - self.t, 2)


def frontmatter(md: Path) -> dict:
    text = md.read_text()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def registry_paths(o) -> list[str]:
    found = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "path" and isinstance(v, str):
                found.append(v)
            else:
                found += registry_paths(v)
    elif isinstance(o, list):
        for v in o:
            found += registry_paths(v)
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", help="empty scratch directory (default: a new temp dir)")
    ap.add_argument("--repo", default=subprocess.run(["git", "remote", "get-url", "origin"], cwd=SELF_ROOT,
                                                     capture_output=True, text=True).stdout.strip())
    ap.add_argument("--branch", default=subprocess.run(["git", "branch", "--show-current"], cwd=SELF_ROOT,
                                                       capture_output=True, text=True).stdout.strip())
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(a.dir or tempfile.mkdtemp(prefix="vtk-fresh-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    tk = work / "toolkit"
    if tk.exists():
        print(f"{tk} exists: give an empty --dir", file=sys.stderr)
        return 2
    t_all = time.perf_counter()

    # ---- clone
    remote_head = subprocess.run(["git", "ls-remote", a.repo, f"refs/heads/{a.branch}"], capture_output=True,
                                 text=True).stdout.split()[:1]
    with step("clone"):
        r = sh(["git", "clone", "--depth", "1", "--branch", a.branch, a.repo, str(tk)], work)
    head = sh(["git", "rev-parse", "HEAD"], tk).stdout.strip() if r.returncode == 0 else ""
    check("fresh clone of the pushed branch == remote branch head", r.returncode == 0 and remote_head and head == remote_head[0],
          f"{a.branch} @ {head[:12]} (remote {remote_head[0][:12] if remote_head else '?'})")
    if r.returncode:
        return 1

    # ---- independence from the source repos and from this machine
    code = sh("git ls-files '*.py' '*.ts' '*.tsx' '*.js' '*.mjs' '*.sh' '*.json' '*.html'", tk).stdout.split()
    bad_import, abs_paths = [], []
    for f in code:
        text = (tk / f).read_text(errors="ignore")
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            # a runtime dependency would be a clone URL or a path INTO a source repository;
            # attribution text ("Adapted from claude-motion-design (render_template.py)") is fine
            if SOURCE_USE.search(s):
                bad_import.append(f"{f}:{i}")
            if MACHINE_PATHS.search(s):
                abs_paths.append(f"{f}:{i}")
    check("no runtime use of claude-remotion-skill / claude-motion-design (no clone URL or path into them; attribution text only)",
          not bad_import, ", ".join(bad_import[:5]) or f"{len(code)} code files scanned")
    check("no absolute path from the build machine in committed code", not abs_paths, ", ".join(abs_paths[:5]))
    check("neither source repository is present in the clone",
          not any(p.name in ("claude-remotion-skill", "claude-motion-design") for p in tk.rglob("*") if p.is_dir()))

    # ---- Python environment
    with step("uv_sync"):
        r = sh(["uv", "sync"], tk)
    check("uv sync (new .venv from uv.lock)", r.returncode == 0 and (tk / ".venv").exists(), (r.stderr or "").strip().splitlines()[-1][:120] if r.stderr else "")
    r = sh(["uv", "run", "python", "-c", "import sys, numpy; sys.path.insert(0, 'tools'); "
            "import render_qa, beat_map, audio_mix, sfx_synth, project, engine_select, lipsync; print(numpy.__version__)"], tk)
    check("Python tools import in the new environment", r.returncode == 0, f"numpy {r.stdout.strip()}")

    # ---- discovery, as a new Claude Code session sees the repo
    skills = {p.parent.name: frontmatter(p) for p in (tk / ".claude/skills").glob("*/SKILL.md")}
    broken = [n for n, fm in skills.items() if not fm.get("name") or not fm.get("description")]
    md = skills.get("motion-design", {})
    check("skills: every SKILL.md has name + description frontmatter", not broken, f"{len(skills)} skills" + (f"; broken {broken}" if broken else ""))
    check("skills: motion-design is discoverable and covers every engine",
          md.get("name") == "motion-design" and all(w in md.get("description", "") for w in ("Remotion", "HTML", "render_qa")),
          md.get("description", "")[:100])
    refs = sorted(p.name for p in (tk / ".claude/skills/motion-design/references").glob("*.md"))
    check("motion-design references present", len(refs) >= 6, ", ".join(refs))
    video = (tk / ".claude/commands/video.md").read_text()
    check("/video is the single entry point and runs the unified pipeline",
          all(s in video for s in ("engine_select.py", "project.py new", "render_qa.py", "motion-design")), "")
    cl = (tk / "CLAUDE.md").read_text()
    check("CLAUDE.md documents the unified workflow, both new templates and the review loop",
          all(s in cl for s in ("Unified Production Workflow", "motion-graphics", "html-motion", "render_qa", "motion-design/SKILL.md")), "")
    reg = json.loads((tk / "_internal/toolkit-registry.json").read_text())
    missing = [p for p in registry_paths(reg) if not (tk / p).exists()]
    check("registry: valid JSON and every registered path exists", not missing, f"{len(registry_paths(reg))} paths" + (f"; missing {missing[:5]}" if missing else ""))

    # ---- describe, don't pick tools
    r = sh(["uv", "run", "tools/engine_select.py", "12 s Instagram reel, kinetic typography with an animated counter", "--json"], tk)
    e1 = json.loads(r.stdout) if r.returncode == 0 else {}
    r = sh(["uv", "run", "tools/engine_select.py", "8 s beat-synced particle loop for TikTok, music drop", "--json"], tk)
    e2 = json.loads(r.stdout) if r.returncode == 0 else {}
    check("engine_select: typography reel -> Remotion motion-graphics; beat-synced particles -> HTML",
          e1.get("engine") == "remotion" and e1.get("template") == "motion-graphics" and e2.get("engine") == "html",
          f"{e1.get('engine')}/{e1.get('template')}/{(e1.get('format') or {}).get('name')}, "
          f"{e2.get('engine')}/{e2.get('template')}/{(e2.get('format') or {}).get('name')}")

    # ---- Remotion project, built with its own build.sh
    with step("remotion_project_new"):
        r = sh(["uv", "run", "tools/project.py", "new", "fresh-reel", "--brief", "12 s Instagram reel, kinetic typography with an animated counter",
                "--brand", "house-tr"], tk)
    rp = tk / "projects/fresh-reel"
    check("project.py new: Remotion project from a brief, with brief/script/storyboard/timeline/reproduce",
          r.returncode == 0 and all((rp / f).exists() for f in ("project.json", "BRIEF.md", "SCRIPT.md", "STORYBOARD.md", "TIMELINE.md", "REPRODUCE.md", "build.sh", "mix.json")),
          r.stdout.strip().splitlines()[0] if r.stdout else "")
    with step("remotion_npm_install"):
        r = sh(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"], rp)
    check("npm install in the project", r.returncode == 0)
    r = sh(["npx", "tsc", "--noEmit"], rp)
    check("TypeScript: project + lib/motion + lib/components + lib/transitions type-check", r.returncode == 0, r.stdout.strip()[-200:])
    with step("remotion_build_preview"):
        r = sh(["./build.sh"], rp, timeout=1800)
    pj = json.loads((rp / "project.json").read_text())
    rec = [x for x in pj.get("renders", []) if x.get("kind") == "preview"]
    qa_rep = {}
    if rec and rec[-1].get("qa"):
        q = rec[-1]["qa"]
        qa_rep = q if isinstance(q, dict) else {}
    check("build.sh: music -> beat map -> silent render -> mix + mux -> render_qa -> recorded preview",
          r.returncode == 0 and bool(rec), (r.stdout or "").strip().splitlines()[-1][:160] if r.stdout else f"exit {r.returncode}")
    prev = rp / rec[-1]["file"] if rec else None
    rq = json.loads((prev.parent / "qa" / prev.stem / "report.json").read_text()) if prev and (prev.parent / "qa" / prev.stem / "report.json").exists() else {}
    tech, aud, sync = rq.get("technical", {}), rq.get("audio", {}), rq.get("sync", {})
    check("Remotion preview: render_qa 0 errors / 0 warnings, 540x960, -14 LUFS, A/V 0 ms",
          rq.get("errors") == 0 and rq.get("warnings") == 0 and (tech.get("width"), tech.get("height")) == (540, 960)
          and aud.get("lufs") is not None and abs(aud["lufs"] + 14) <= 1 and sync.get("offsetVsRefMs") is not None and abs(sync["offsetVsRefMs"]) <= 34,
          f"{rq.get('errors')} errors, {rq.get('warnings')} warnings; {tech.get('width')}x{tech.get('height')} {tech.get('duration')} s "
          f"{tech.get('codec')} {tech.get('colorSpace')}; {aud.get('lufs')} LUFS {aud.get('truePeak')} dBTP; A/V {sync.get('offsetVsRefMs')} ms; summary {qa_rep}")
    if prev and (prev.parent / "qa" / prev.stem / "contact_sheet.png").exists():
        shutil.copy(prev.parent / "qa" / prev.stem / "contact_sheet.png", OUT / "remotion_contact.png")
        shutil.copy(prev, OUT / "remotion_preview.mp4")

    # ---- HTML project
    with step("html_project"):
        r = sh(["uv", "run", "tools/project.py", "new", "fresh-loop", "--template", "html-motion", "--brand", "house-tr"], tk)
        hp = tk / "projects/fresh-loop"
        ok_new = r.returncode == 0 and (hp / "film.html").exists()
        steps = [
            ["uv", "run", "tools/sfx_synth.py", "track", "--bpm", "120", "--duration", "8", "--drop-at", "4.0", "--style", "drive", "--out", str(hp / "audio/music.wav")],
            ["uv", "run", "tools/beat_map.py", str(hp / "audio/music.wav"), "--drop-at", "4.0", "--out", str(hp / "beatmap.json")],
            ["uv", "run", "tools/audio_mix.py", str(hp / "mix.json"), "--out", str(hp / "audio/mix.m4a")],
        ]
        rcs = [sh(c, tk).returncode for c in steps]
        nxt = sh(["uv", "run", "tools/project.py", "next-output", "fresh-loop", "draft"], tk).stdout.strip()
        rd = sh(["node", "tools/html_render.mjs", "draft", str(hp / "film.html"), "--out", nxt], tk, timeout=1800)
        qd = Path(nxt).parent / "qa" / Path(nxt).stem
        rqa = sh(["uv", "run", "tools/render_qa.py", nxt, "--audio-ref", str(hp / "audio/mix.m4a"), "--out-dir", str(qd)], tk)
        rrec = sh(["uv", "run", "tools/project.py", "record", "fresh-loop", nxt, "--kind", "draft", "--qa", str(qd / "report.json")], tk)
    hq = json.loads((qd / "report.json").read_text()) if (qd / "report.json").exists() else {}
    check("project.py new: HTML project (seek(t) film served with the toolkit engine)", ok_new)
    check("HTML: music -> beat map -> mix -> draft render -> render_qa -> recorded",
          not any(rcs) and rd.returncode == 0 and rqa.returncode == 0 and rrec.returncode == 0,
          f"steps {rcs}, render {rd.returncode}, qa {rqa.returncode}, record {rrec.returncode}")
    ht = hq.get("technical", {})
    check("HTML draft: render_qa 0 errors / 0 warnings, H.264 BT.709, A/V 0 ms",
          hq.get("errors") == 0 and hq.get("warnings") == 0 and ht.get("codec") == "h264" and ht.get("colorSpace") == "bt709"
          and (hq.get("sync") or {}).get("offsetVsRefMs") is not None and abs(hq["sync"]["offsetVsRefMs"]) <= 34,
          f"{hq.get('errors')} errors, {hq.get('warnings')} warnings; {ht.get('width')}x{ht.get('height')} {ht.get('duration')} s "
          f"{ht.get('codec')} {ht.get('colorSpace')}; "
          f"A/V {(hq.get('sync') or {}).get('offsetVsRefMs')} ms")
    if (qd / "contact_sheet.png").exists():
        shutil.copy(qd / "contact_sheet.png", OUT / "html_contact.png")

    # ---- reopen from disk in new processes
    r = sh(["uv", "run", "tools/project.py", "list", "--json"], tk)
    lst = json.loads(r.stdout) if r.returncode == 0 else []
    names = {x.get("name") for x in (lst if isinstance(lst, list) else lst.get("projects", []))}
    check("reopen: project.py list finds both projects", {"fresh-reel", "fresh-loop"} <= names, ", ".join(sorted(n for n in names if n)))
    r = sh(["uv", "run", "tools/project.py", "status", "fresh-reel", "--json"], tk)
    st = json.loads(r.stdout) if r.returncode == 0 else {}
    check("reopen: status shows the recorded preview and the next steps", r.returncode == 0 and bool(st), json.dumps(st)[:220])
    n2 = sh(["uv", "run", "tools/project.py", "next-output", "fresh-reel", "preview"], tk).stdout.strip()
    check("reopen: the next preview gets a new version (nothing overwritten)", n2.endswith("-v2.mp4") and not Path(n2).exists(), Path(n2).name)

    # ---- approval gate
    sh(["uv", "run", "tools/project.py", "new", "fresh-gated", "--template", "motion-graphics", "--brand", "default", "--approval"], tk)
    r = sh(["uv", "run", "tools/project.py", "next-output", "fresh-gated", "final"], tk)
    check("approval gate: no final output path before an approved preview", r.returncode == 2, (r.stderr or r.stdout).strip()[:160])

    times["total"] = round(time.perf_counter() - t_all, 2)
    ok_all = all(c[1] for c in checks)
    (OUT / "results.json").write_text(json.dumps({
        "test": "E", "passed": ok_all, "branch": a.branch, "commit": head, "clone": str(tk), "seconds": times,
        "checks": [{"name": n, "ok": o, "detail": d} for n, o, d in checks]}, indent=2))
    print(f"\nTEST E {'PASS' if ok_all else 'FAIL'} in {times['total']} s  ->  {OUT.relative_to(SELF_ROOT)}/results.json")
    print("  " + ", ".join(f"{k} {v}s" for k, v in times.items()))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
