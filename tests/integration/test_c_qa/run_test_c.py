#!/usr/bin/env python3
"""
TEST C — does tools/render_qa.py catch the planted defects, and stay quiet on the clean
controls (intentional cuts, fades, holds, declared flashes, loops, stationary scenes)?

    uv run tests/integration/test_c_qa/run_test_c.py            # make fixtures + check
    uv run tests/integration/test_c_qa/run_test_c.py --reuse    # reuse existing fixtures

Exit 0 only if every defect is detected with the expected finding and every clean
control has zero errors and zero warnings. Writes results.json and results.md.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "tests/integration/.out/qa"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--reuse", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    t0 = time.time()
    if not a.reuse or not (out / "fixtures.json").exists():
        subprocess.run([sys.executable, str(Path(__file__).parent / "make_fixtures.py"), "--out", str(out)], check=True)
    gen_s = time.time() - t0
    fx = json.loads((out / "fixtures.json").read_text())
    rows, ok_all = [], True
    for name, f in fx.items():
        rp = out / "reports" / f"{name}.json"
        t1 = time.time()
        r = subprocess.run([sys.executable, str(ROOT / "tools/render_qa.py"), f["file"], "--report", str(rp),
                            "--out-dir", str(out / "reports" / name), *f["args"]], capture_output=True, text=True)
        el = time.time() - t1
        rep = json.loads(rp.read_text())
        exp = f["expect"]
        problems = []
        if "must" in exp:
            for lvl, check, text in exp["must"]:
                if not any(x["level"] == lvl and x["check"] == check and text.lower() in x["message"].lower()
                           for x in rep["findings"]):
                    problems.append(f"missing {lvl}/{check} '{text}'")
            if exp.get("errors") and rep["errors"] < exp["errors"]:
                problems.append(f"errors {rep['errors']} < {exp['errors']}")
            if r.returncode != (1 if rep["errors"] else 0):
                problems.append(f"exit code {r.returncode}")
        else:
            if rep["errors"] != exp.get("errors", 0):
                problems.append(f"false positive: {rep['errors']} error(s)")
            if rep["warnings"] != exp.get("warnings", 0):
                problems.append(f"false positive: {rep['warnings']} warning(s)")
            if r.returncode != 0:
                problems.append(f"exit code {r.returncode}")
        ok = not problems
        ok_all &= ok
        flagged = [f"{x['level']}: {x['message'][:90]}" for x in rep["findings"] if x["level"] in ("error", "warning")]
        rows.append({"fixture": name, "kind": "defect" if name.startswith("defect") else "clean",
                     "description": f["description"], "pass": ok, "errors": rep["errors"], "warnings": rep["warnings"],
                     "flagged": flagged, "problems": problems, "seconds": round(el, 2)})
        print(f"{'PASS' if ok else 'FAIL'}  {name:<24} errors={rep['errors']} warnings={rep['warnings']}  "
              f"{'; '.join(problems) if problems else (flagged[0] if flagged else 'clean')}")
    defects = [r for r in rows if r["kind"] == "defect"]
    cleans = [r for r in rows if r["kind"] == "clean"]
    summary = {"pass": ok_all, "defectsDetected": f"{sum(r['pass'] for r in defects)}/{len(defects)}",
               "cleanWithoutFalsePositives": f"{sum(r['pass'] for r in cleans)}/{len(cleans)}",
               "fixtureSeconds": round(gen_s, 1), "qaSeconds": round(sum(r["seconds"] for r in rows), 1), "rows": rows}
    (out / "results.json").write_text(json.dumps(summary, indent=1))
    md = ["| Fixture | Kind | Result | Errors | Warnings | First finding |", "|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['fixture']} | {r['kind']} | {'PASS' if r['pass'] else 'FAIL'} | {r['errors']} | {r['warnings']} | "
                  f"{(r['flagged'][0] if r['flagged'] else '-').replace('|', '/')} |")
    (out / "results.md").write_text("\n".join(md) + "\n")
    print(f"\ndefects detected {summary['defectsDetected']}, clean controls without false positives "
          f"{summary['cleanWithoutFalsePositives']}  (fixtures {gen_s:.1f}s, QA {summary['qaSeconds']}s)")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
