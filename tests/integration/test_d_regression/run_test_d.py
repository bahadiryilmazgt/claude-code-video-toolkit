#!/usr/bin/env python3
"""
TEST D — regression: the motion-design integration must not break what the toolkit already did.

Everything is compared against a BASE ref (default da3f474, the main commit the integration
branched from), checked out as a detached git worktree under .test-projects/ (gitignored), on the
same machine, with the same node_modules and Python environment, so only the code differs:

  1. CI lint gate (.github/workflows/lint-python.yml): ruff F821/F811/F822/F823 on scripts/ tools/
  2. every Python file in tools/ and scripts/ compiles; every .mjs/.js engine file passes node --check
  3. --help parity: every tool whose --help worked at BASE still works; every new tool works
  4. TypeScript parity: tsc --noEmit on every Remotion project; no error that BASE did not have
  5. render-baseline (.github/workflows/render-baseline.yml harness): BASE vs HEAD, threshold 0
  6. pixel parity: stills of every config-driven template at three frames, BASE vs HEAD, exact
  7. qc.py and sync_timing.py parity on the templates (same findings, same JSON)
  8. voiceover.py: per-scene dry run, and --stored-settings sends no voice_settings (fake client,
     no network)
  9. the new motion-graphics template: half-size preview render + render_qa
 10. the new html-motion template: draft render + render_qa

    uv run tests/integration/test_d_regression/run_test_d.py [--base REF] [--quick] [--keep-worktree]

--quick skips 6, 9 and 10 (the renders). Results: tests/integration/.out/test_d/results.json.
Exit 0 only if every check passes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "tests/integration/.out/test_d"

# Remotion projects that existed before the integration (BASE and HEAD) + the new template (HEAD)
OLD_PROJECTS = ["templates/product-demo", "templates/sprint-review", "templates/sprint-review-v2",
                "templates/ai-engineering-review", "examples/hello-world", "examples/ds-free-schedule-demo",
                "examples/ds-release-649", "showcase/transitions", "showcase/banner", "tests/render-baseline"]
NEW_PROJECTS = ["templates/motion-graphics"]
# (project, composition, frames) rendered as stills on both sides and compared pixel for pixel
STILLS = [("templates/product-demo", "ProductDemo", [20, 140, 400]),
          ("templates/sprint-review", "SprintReview", [20, 140, 400]),
          ("templates/sprint-review-v2", "SprintReviewV2", [20, 140, 400]),
          ("templates/ai-engineering-review", "AIEngineeringReview", [20, 140, 400])]
QC_TEMPLATES = ["templates/product-demo", "templates/sprint-review", "templates/sprint-review-v2",
                "templates/ai-engineering-review"]
TS_ERR = re.compile(r"^(?P<file>[^(\s][^(]*)\(\d+,\d+\): error (?P<code>TS\d+): (?P<msg>.*)$")

checks: list[tuple[str, bool, str]] = []
times: dict[str, float] = {}


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)


def sh(cmd: list[str], cwd: Path, timeout: int = 900, env: dict | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                              env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(cmd, 124, e.stdout or "", f"timeout after {timeout}s")


class step:
    def __init__(self, label: str):
        self.label = label

    def __enter__(self):
        self.t = time.perf_counter()

    def __exit__(self, *exc):
        times[self.label] = round(time.perf_counter() - self.t, 2)


def donor_node_modules(proj: str) -> Path | None:
    """A project's own node_modules, else one from a project with a superset of its dependencies
    (all pin remotion 4.0.529)."""
    own = ROOT / proj / "node_modules"
    if own.is_dir():
        return own
    for d in ("templates/sprint-review-v2", "templates/product-demo"):
        cand = ROOT / d / "node_modules"
        if cand.is_dir() and (cand / "@remotion/google-fonts").exists() >= ("google-fonts" in (ROOT / proj / "package.json").read_text()):
            return cand
    return None


LINKS: list[Path] = []  # node_modules symlinks this run made in the checkout (removed at the end)


def link_node_modules(tree: Path, proj: str) -> bool:
    nm = tree / proj / "node_modules"
    if nm.exists() or nm.is_symlink():
        return True
    src = donor_node_modules(proj)
    if not src:
        return False
    nm.symlink_to(src.resolve(), target_is_directory=True)
    if tree == ROOT:
        LINKS.append(nm)
    return True


RESOLVE_PATHS = {  # where lib/ finds its packages when tsc checks it from a project (webpack does this at bundle time)
    "react": ["node_modules/@types/react"], "react/*": ["node_modules/@types/react/*"],
    "remotion": ["node_modules/remotion"], "remotion/*": ["node_modules/remotion/*"],
    "@remotion/transitions/*": ["node_modules/@remotion/transitions/dist/presentations/*"],
    "@remotion/*": ["node_modules/@remotion/*"],
}


def tsc_errors(tree: Path, proj: str, resolve: bool = False) -> tuple[int, set[tuple[str, str, str]]]:
    """tsc --noEmit on a project. resolve=True checks through an overlay tsconfig (in OUT, the
    project untouched) that maps react/remotion for files under lib/: these projects' own tsconfig
    leaves lib/ unable to resolve them, so plain tsc fails at BASE already (Remotion's webpack
    resolves them at bundle time); the overlay makes BASE and HEAD comparable on real errors."""
    d = tree / proj
    tsc = d / "node_modules/.bin/tsc"
    cfg = "."
    if resolve:
        own = json.loads((d / "tsconfig.json").read_text())
        paths = {**((own.get("compilerOptions") or {}).get("paths") or {}), **RESOLVE_PATHS}
        overlay = OUT / "tsc" / f"{'base' if tree != ROOT else 'head'}-{proj.replace('/', '_')}.json"
        overlay.parent.mkdir(parents=True, exist_ok=True)
        overlay.write_text(json.dumps({"extends": str(d / "tsconfig.json"),
                                       "compilerOptions": {"baseUrl": str(d), "paths": paths, "noEmit": True}}, indent=1))
        cfg = str(overlay)
    r = sh([str(tsc), "--noEmit", "-p", cfg], d, timeout=600)
    errs = set()
    for line in r.stdout.splitlines():
        m = TS_ERR.match(line.strip())
        if m:
            f = m["file"].replace(str(tree) + "/", "").replace(str(d) + "/", "")
            errs.add((f, m["code"], m["msg"].replace(str(tree), "<ROOT>")))
    return r.returncode, errs


def png(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8)


def help_ok(tree: Path, tool: Path) -> bool:
    r = sh([sys.executable, str(tool), "--help"], tree, timeout=90)
    return r.returncode == 0 and ("usage" in (r.stdout + r.stderr).lower() or len(r.stdout) > 40)


def norm_json(text: str, tree: Path) -> object:
    text = text.replace(str(tree), "<ROOT>").replace(str(ROOT), "<ROOT>")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text.strip()
    def scrub(o):
        if isinstance(o, dict):
            return {k: scrub(v) for k, v in o.items() if k not in ("elapsed", "elapsedSeconds", "generated", "timestamp")}
        if isinstance(o, list):
            return [scrub(v) for v in o]
        return o
    return scrub(data)


def qa(video: Path) -> dict:
    """render_qa on a render; evidence and report.json under OUT/qa/<name>/."""
    if not video.exists():
        return {}
    d = OUT / "qa" / video.stem
    sh([sys.executable, "tools/render_qa.py", str(video), "--out-dir", str(d)], ROOT, timeout=600)
    f = d / "report.json"
    return json.loads(f.read_text()) if f.exists() else {}


NO_AUDIO_YET = ("no audio stream", "film audio")  # a template ships without its generated mix


def qa_ok(rep: dict) -> tuple[bool, str]:
    warns = [f["message"] for f in rep.get("findings", []) if f["level"] == "warning"]
    other = [w for w in warns if not w.startswith(NO_AUDIO_YET)]
    return rep.get("errors") == 0 and not other, (f"{rep.get('errors')} errors, {len(warns)} warnings"
                                                  + (f" ({len(warns) - len(other)} = no audio yet)" if len(warns) > len(other) else "")
                                                  + (f"; {other[:2]}" if other else ""))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="da3f474", help="ref to compare against (default: the pre-integration main)")
    ap.add_argument("--quick", action="store_true", help="skip the renders (stills parity, template renders)")
    ap.add_argument("--keep-worktree", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()
    base_sha = sh(["git", "rev-parse", a.base], ROOT).stdout.strip()
    head_sha = sh(["git", "rev-parse", "HEAD"], ROOT).stdout.strip()
    wt = ROOT / ".test-projects" / f"regression-base-{base_sha[:7]}"
    print(f"TEST D: HEAD {head_sha[:7]} vs BASE {base_sha[:7]} ({wt.relative_to(ROOT)})", flush=True)
    if not wt.exists():
        r = sh(["git", "worktree", "add", "--detach", str(wt), base_sha], ROOT)
        if r.returncode:
            print(r.stderr)
            return 1
    for proj in OLD_PROJECTS + NEW_PROJECTS:
        link_node_modules(ROOT, proj)
    for proj in OLD_PROJECTS:
        link_node_modules(wt, proj)

    # 1-2: lint gate, compile, node --check
    with step("lint_compile"):
        r = sh(["uvx", "ruff", "check", "--select", "F821,F811,F822,F823", "scripts/", "tools/"], ROOT)
        check("CI lint gate: ruff F821,F811,F822,F823 on scripts/ tools/", r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()[-1][:160])
        bad = []
        for f in sorted(list((ROOT / "tools").glob("*.py")) + list((ROOT / "scripts").glob("*.py"))):
            try:
                compile(f.read_text(), str(f), "exec")
            except SyntaxError as e:
                bad.append(f"{f.name}: {e}")
        check("every tools/*.py and scripts/*.py compiles", not bad, "; ".join(bad) or f"{len(list((ROOT / 'tools').glob('*.py')))} tools")
        js = sorted(list((ROOT / "tools").glob("*.mjs")) + list((ROOT / "scripts").glob("*.mjs")) + [ROOT / "lib/html-engine/motion.js"])
        bad = [f.name for f in js if sh(["node", "--check", str(f)], ROOT).returncode]
        check("node --check on every engine/tool script", not bad, ", ".join(bad) or f"{len(js)} files")

    # 3: --help parity
    with step("help_parity"):
        base_tools = {f.name for f in (wt / "tools").glob("*.py") if not f.name.startswith("_")}
        head_tools = {f.name for f in (ROOT / "tools").glob("*.py") if not f.name.startswith("_")}
        base_ok = {t for t in base_tools if help_ok(wt, wt / "tools" / t)}
        head_ok = {t for t in head_tools if help_ok(ROOT, ROOT / "tools" / t)}
        lost = sorted(base_ok - head_ok)
        removed = sorted(base_tools - head_tools)
        new_bad = sorted((head_tools - base_tools) - head_ok)
        check("--help: every tool that worked before still works", not lost and not removed,
              f"{len(base_ok)}/{len(base_tools)} at BASE, {len(head_ok & base_tools)} of those at HEAD" + (f"; lost {lost}" if lost else "") + (f"; removed {removed}" if removed else ""))
        check("--help: every new tool works", not new_bad, f"new: {sorted(head_tools - base_tools)}" + (f"; failing {new_bad}" if new_bad else ""))

    # 4: tsc parity
    with step("typecheck"):
        for proj in OLD_PROJECTS:
            _, raw_b = tsc_errors(wt, proj)
            _, raw_h = tsc_errors(ROOT, proj)
            _, eb = tsc_errors(wt, proj, resolve=True)
            _, eh = tsc_errors(ROOT, proj, resolve=True)
            new = sorted(eh - eb)
            check(f"tsc {proj}: no new type errors (lib/ module resolution fixed on both sides)", not new,
                  f"base {len(eb)} / head {len(eh)} errors" + (f", NEW {new[:3]}" if new else "")
                  + f"; plain tsc (pre-existing lib/ resolution failure): base {len(raw_b)} / head {len(raw_h)}")
        for proj in NEW_PROJECTS:
            rc, eh = tsc_errors(ROOT, proj)
            check(f"tsc {proj} (new template): clean with its own tsconfig", rc == 0 and not eh, f"{len(eh)} errors {sorted(eh)[:2]}")

    # 5: render-baseline harness, BASE vs HEAD, threshold 0
    with step("render_baseline"):
        rb = ROOT / "tests/render-baseline/out"
        shutil.rmtree(rb / "base", ignore_errors=True)
        r1 = sh(["node", "scripts/render-baseline.mjs", "render", "base"], wt, timeout=900)
        if r1.returncode == 0:
            shutil.copytree(wt / "tests/render-baseline/out/base", rb / "base")
        r2 = sh(["node", "scripts/render-baseline.mjs", "render", "head"], ROOT, timeout=900)
        r3 = sh(["node", "scripts/render-baseline.mjs", "diff", "base", "head", "--threshold=0"], ROOT, timeout=300)
        rep = rb / "diff-base-vs-head/report.json"
        detail = (r3.stdout or r3.stderr).strip().splitlines()[-1][:200] if (r3.stdout or r3.stderr) else ""
        if rep.exists():
            data = json.loads(rep.read_text())
            frames = data.get("frames") or data.get("results") or []
            detail = f"{len(frames)} frames compared; " + detail
        check("render-baseline harness: BASE vs HEAD stills identical (threshold 0)",
              r1.returncode == 0 and r2.returncode == 0 and r3.returncode == 0, detail)

    # 6: pixel parity of the config-driven templates
    if not a.quick:
        with step("stills_parity"):
            for proj, comp, frames in STILLS:
                diffs, errs = [], []
                for n in frames:
                    outs = []
                    for tree, side in ((wt, "base"), (ROOT, "head")):
                        o = OUT / "stills" / f"{Path(proj).name}_{n}_{side}.png"
                        o.parent.mkdir(parents=True, exist_ok=True)
                        r = sh([str(tree / proj / "node_modules/.bin/remotion"), "still", "src/index.ts", comp, str(o),
                                f"--frame={n}", "--scale=0.5", "--log=error",
                                # Google Fonts through this sandbox's TLS proxy: Chrome does not trust its CA
                                "--ignore-certificate-errors"], tree / proj, timeout=600)
                        if r.returncode:
                            errs.append(f"{side}@{n}: {r.stderr.strip()[-160:]}")
                        outs.append(o)
                    if all(o.exists() for o in outs):
                        pa, pb = png(outs[0]), png(outs[1])
                        diffs.append(0 if pa.shape == pb.shape and np.array_equal(pa, pb) else
                                     int(np.count_nonzero(pa != pb)) if pa.shape == pb.shape else -1)
                check(f"stills {proj} ({comp}) frames {frames}: BASE == HEAD pixel for pixel",
                      not errs and diffs and all(d == 0 for d in diffs), "; ".join(errs) or f"differing values per frame {diffs}")

    # 7: qc.py and sync_timing.py parity
    with step("qc_sync_parity"):
        for proj in QC_TEMPLATES:
            rb_ = sh([sys.executable, str(wt / "tools/qc.py"), "--project", str(wt / proj), "--json", "--skip-loudness"], wt, timeout=300)
            rh_ = sh([sys.executable, str(ROOT / "tools/qc.py"), "--project", str(ROOT / proj), "--json", "--skip-loudness"], ROOT, timeout=300)
            same = rb_.returncode == rh_.returncode and norm_json(rb_.stdout, wt) == norm_json(rh_.stdout, ROOT)
            check(f"qc.py {proj}: same exit code and findings as BASE", same, f"exit {rb_.returncode}/{rh_.returncode}")
            sb = sh([sys.executable, str(wt / "tools/sync_timing.py"), "--json"], wt / proj, timeout=120)
            sh_ = sh([sys.executable, str(ROOT / "tools/sync_timing.py"), "--json"], ROOT / proj, timeout=120)
            same = sb.returncode == sh_.returncode and norm_json(sb.stdout, wt) == norm_json(sh_.stdout, ROOT)
            check(f"sync_timing.py {proj}: same result as BASE", same, f"exit {sb.returncode}/{sh_.returncode}")

    # 8: voiceover.py (the one pre-existing tool changed for the house brand) — offline
    with step("voiceover"):
        sd = OUT / "vo_scenes"
        shutil.rmtree(sd, ignore_errors=True)
        sd.mkdir(parents=True)
        (sd / "01_intro.txt").write_text("This sprint we shipped the motion design system.")
        (sd / "02_outro.txt").write_text("Thanks for watching.")
        env = {"ELEVENLABS_API_KEY": os.environ.get("ELEVENLABS_API_KEY") or "dry-run-placeholder"}
        r = sh([sys.executable, "tools/voiceover.py", "--scene-dir", str(sd), "--voice-id", "test-voice", "--dry-run", "--json"], ROOT, env=env)
        try:
            dr = json.loads(r.stdout)
        except json.JSONDecodeError:
            dr = {}
        check("voiceover.py per-scene dry run (no API call)", r.returncode == 0 and dr.get("dry_run") and len(dr.get("scenes", [])) == 2,
              f"exit {r.returncode}, {len(dr.get('scenes', []))} scenes")
        code = r'''
import sys, json, subprocess, types
sys.path.insert(0, "tools")
import voiceover
mp3 = subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","anullsrc=r=44100:cl=mono","-t","1","-f","mp3","-"],capture_output=True,check=True).stdout
calls = []
class TTS:
    def convert(self, **kw):
        calls.append(sorted(kw)); return iter([mp3])
client = types.SimpleNamespace(text_to_speech=TTS())
out = sys.argv[1]
voiceover.generate_single_audio(client, "Hello there.", __import__("pathlib").Path(out + "/a.mp3"), "v", "eleven_multilingual_v2", 0.85, 0.75, 0.0, 1.0)
voiceover.generate_single_audio(client, "Hello there.", __import__("pathlib").Path(out + "/b.mp3"), "v", "eleven_multilingual_v2", None, None, 0.0, 1.0)
print(json.dumps(calls))
'''
        r = sh([sys.executable, "-c", code, str(sd)], ROOT)
        try:
            calls = json.loads(r.stdout.strip().splitlines()[-1])
        except (json.JSONDecodeError, IndexError):
            calls = []
        check("voiceover: explicit settings sent as before; --stored-settings sends none (fake client)",
              len(calls) == 2 and "voice_settings" in calls[0] and "voice_settings" not in calls[1], json.dumps(calls) or r.stderr[-200:])

    # 9: motion-graphics template preview + render_qa
    if not a.quick:
        with step("motion_graphics_preview"):
            mg = ROOT / "templates/motion-graphics"
            o = OUT / "motion-graphics-preview.mp4"
            r = sh([str(mg / "node_modules/.bin/remotion"), "render", "MotionGraphics", str(o), "--scale=0.5", "--log=error", "--overwrite"], mg, timeout=900)
            rep = qa(o)
            ok, why = qa_ok(rep)
            check("motion-graphics template: preview renders; render_qa 0 errors, no warning but 'no audio yet'",
                  r.returncode == 0 and ok, f"render exit {r.returncode}; qa {why}; "
                  f"{(rep.get('technical') or {}).get('width')}x{(rep.get('technical') or {}).get('height')} {(rep.get('technical') or {}).get('duration')} s")

    # 10: html-motion template draft + render_qa
    if not a.quick:
        with step("html_motion_draft"):
            hm = ROOT / "templates/html-motion/film.html"
            o = OUT / "html-motion-draft.mp4"
            r = sh(["node", "tools/html_render.mjs", "draft", str(hm), "--out", str(o), "--overwrite"], ROOT, timeout=900)
            rep = qa(o)
            ok, why = qa_ok(rep)
            check("html-motion template: draft renders; render_qa 0 errors, no warning but 'no audio yet'",
                  r.returncode == 0 and ok, f"render exit {r.returncode}; qa {why}")

    for link in LINKS:
        if link.is_symlink():
            link.unlink()
    if not a.keep_worktree:
        sh(["git", "worktree", "remove", "--force", str(wt)], ROOT)
    times["total"] = round(time.perf_counter() - t_all, 2)
    ok_all = all(c[1] for c in checks)
    (OUT / "results.json").write_text(json.dumps({
        "test": "D", "passed": ok_all, "head": head_sha, "base": base_sha, "quick": a.quick, "seconds": times,
        "checks": [{"name": n, "ok": o, "detail": d} for n, o, d in checks]}, indent=2))
    print(f"\nTEST D {'PASS' if ok_all else 'FAIL'} in {times['total']} s  ->  {OUT.relative_to(ROOT)}/results.json")
    print("  " + ", ".join(f"{k} {v}s" for k, v in times.items()))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
