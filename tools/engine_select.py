#!/usr/bin/env python3
"""
Pick the render engine, template, delivery format and tool chain for a video brief —
so the user describes WHAT they want and the workflow decides HOW.

    uv run tools/engine_select.py "15 saniyelik Instagram reels, müziğe senkron ürün reklamı"
    uv run tools/engine_select.py "YouTube explainer about our API, 3 minutes, voiceover" --json
    uv run tools/engine_select.py "cut our webinar recording into a short" --platform shorts
    uv run tools/engine_select.py --check                  # dependency / credential readiness only

Engines (one production system, several back ends; all share tokens, audio, QA, output conventions):
  remotion  React compositions (templates/motion-graphics, product-demo, sprint-review...):
            typography, motion graphics, explainers, data viz, UI demos, 2D characters, long-form
  html      seek(t) HTML/Canvas/WebGL films rendered by tools/html_render.mjs (templates/html-motion):
            beat-locked ads, kinetic type on a music grid, generative/particle/WebGL looks, loops
  moviepy   Python build.py composition (templates/concept-explainer-short): footage and AI clips
            with text overlays, captions, stills with Ken Burns, quick ad spots
  ffmpeg    tools/cutdown.py, addmusic.py, redub.py: edit/reformat/re-voice EXISTING footage
  + ai      ltx2 / soulx / sadtalker / flux2 / ideogram4 generate SOURCE material for any engine

Rules are keyword heuristics over the brief (English + Turkish) plus explicit flags; the
JSON lists the reasons and the runner-up so the choice can be overridden (--engine).
Readiness checks only look for binaries, packages and the NAMES of credential variables;
they never call a paid API.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS = ROOT / "lib" / "motion" / "tokens.json"

PLATFORMS = {
    "reels": ["reels", "instagram", "insta", "ig "],
    "shorts": ["shorts", "youtube short", "yt short"],
    "tiktok": ["tiktok", "tik tok"],
    "portrait45": ["linkedin", "4:5"],
    "square": ["square", "kare video", "1:1", "x post", "twitter"],
    "landscape": ["youtube", "long-form", "long form", "uzun", "presentation", "sunum", "webinar", "web site",
                  "website", "16:9", "landscape", "yatay", "corporate", "kurumsal", "sprint review", "tv"],
}
VERTICAL_HINTS = ["vertical", "dikey", "9:16", "story", "hikaye", "reel"]

SIGNALS = {
    # signal: (keywords, engine scores)
    "music_sync": (["beat", "müzik", "muzik", "music", "senkron", "sync", "drop", "ritim", "rhythm", "bpm",
                    "klip", "music video", "hype", "trailer", "fragman"], {"html": 3, "remotion": 1}),
    "generative": (["particle", "parçacık", "webgl", "shader", "3d", "generative", "canvas", "glitch art",
                    "fluid", "noise field", "loop", "döngü", "abstract"], {"html": 3}),
    "typography": (["typography", "tipografi", "kinetic", "kinetik", "text animation", "yazı animasyonu",
                    "quote", "alıntı", "lyric"], {"html": 1, "remotion": 2}),
    "motion_graphics": (["motion graphic", "motion design", "hareketli grafik", "animasyon", "animation",
                         "animated", "promo", "tanıtım", "ad ", "ads", "reklam", "commercial", "launch",
                         "lansman", "logo"], {"remotion": 2, "html": 2}),
    "explainer": (["explainer", "açıklayıcı", "anlatım", "eğitim", "education", "tutorial", "how it works",
                   "nasıl çalışır", "ders", "course"], {"remotion": 3, "moviepy": 1}),
    "data_viz": (["data", "veri", "chart", "grafik", "istatistik", "statistics", "dashboard", "kpi",
                  "infographic", "rakam", "numbers"], {"remotion": 3, "html": 1}),
    "corporate": (["corporate", "kurumsal", "presentation", "sunum", "sprint", "review", "town hall",
                   "quarterly", "çeyrek", "rapor", "report"], {"remotion": 3}),
    "product_demo": (["product demo", "ürün demosu", "demo", "walkthrough", "ui", "arayüz", "app", "uygulama",
                      "saas", "release notes", "changelog", "feature"], {"remotion": 3}),
    "character": (["character", "karakter", "cartoon", "çizgi", "mascot", "maskot", "kids", "çocuk",
                   "2d animation", "lip sync", "dudak", "episode", "bölüm"], {"remotion": 4}),
    "footage": (["footage", "recording", "kayıt", "video kaydı", "çekim", "clip", "edit", "kurgu", "montaj",
                 "trim", "kes", "cut down", "cutdown", "webinar", "podcast", "interview", "röportaj", "vlog",
                 "existing video", "mevcut video", "mp4"], {"moviepy": 3, "ffmpeg": 3}),
    "reformat": (["reformat", "resize", "crop", "vertical version", "dikey versiyon", "cutdown", "cut down",
                  "kısalt", "highlight", "öne çıkan"], {"ffmpeg": 4}),
    "redub": (["redub", "dublaj", "dub", "translate voice", "seslendirmeyi değiştir", "voice swap"],
              {"ffmpeg": 5}),
    "cinematic": (["cinematic", "sinematik", "b-roll", "broll", "film look", "realistic", "gerçekçi",
                   "drone", "aerial"], {"moviepy": 2, "remotion": 1, "ai": 3}),
    "talking_head": (["talking head", "presenter", "sunucu", "avatar", "spokesperson", "konuşan"],
                     {"remotion": 2, "moviepy": 1, "ai": 3}),
}

TEMPLATES = {
    "remotion": {"default": "motion-graphics", "explainer": "motion-graphics", "product_demo": "product-demo",
                 "corporate": "sprint-review-v2", "character": "motion-graphics"},
    "html": {"default": "html-motion"},
    "moviepy": {"default": "concept-explainer-short"},
    "ffmpeg": {"default": None},
}


def load_formats() -> dict:
    t = json.loads(TOKENS.read_text())
    return {k: v for k, v in t["formats"].items() if not k.startswith("$")}


def detect_platform(text: str, explicit: str | None) -> tuple[str, list[str]]:
    if explicit:
        p = explicit.lower()
        alias = {"instagram": "reels", "ig": "reels", "youtube": "landscape", "yt": "landscape", "linkedin": "portrait45",
                 "x": "square", "twitter": "square", "vertical": "reels", "16:9": "landscape", "9:16": "reels"}
        return alias.get(p, p), [f"platform given: {explicit}"]
    t = text.lower()
    for fmt in ("shorts", "tiktok", "reels", "portrait45", "square"):
        hit = [k for k in PLATFORMS[fmt] if k in t]
        if hit:
            return fmt, [f"platform from brief: '{hit[0].strip()}'"]
    if any(k in t for k in VERTICAL_HINTS):
        return "reels", ["vertical format from brief"]
    hit = [k for k in PLATFORMS["landscape"] if k in t]
    if hit:
        return "landscape", [f"landscape from brief: '{hit[0]}'"]
    return "landscape", ["no platform named: 16:9 default"]


def detect_duration(text: str, explicit: float | None) -> float | None:
    if explicit:
        return explicit
    t = text.lower()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:-|to)?\s*(sn|saniye|sec|second|seconds|s\b)", t)
    if m:
        return float(m.group(1).replace(",", "."))
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(dk|dakika|min|minute|minutes)", t)
    if m:
        return float(m.group(1).replace(",", ".")) * 60
    return None


def score(text: str, flags: dict) -> tuple[dict, list[str], set[str]]:
    t = f" {text.lower()} "
    s = {"remotion": 1.0, "html": 0.0, "moviepy": 0.0, "ffmpeg": 0.0}  # remotion: the toolkit's home engine
    ai = 0.0
    reasons, signals = [], set()
    for name, (keys, weights) in SIGNALS.items():
        hits = [k for k in keys if k in t]
        if flags.get(name):
            hits = hits or [f"--{name.replace('_', '-')}"]
        if not hits:
            continue
        signals.add(name)
        for eng, w in weights.items():
            if eng == "ai":
                ai += w
            else:
                s[eng] += w
        reasons.append(f"{name}: {', '.join(h.strip() for h in hits[:3])}")
    if flags.get("footage"):
        s["moviepy"] += 2
        s["ffmpeg"] += 2
    if "footage" in signals and not ({"motion_graphics", "typography", "data_viz", "explainer"} & signals):
        s["remotion"] -= 1
    return s, reasons, signals | ({"ai"} if ai >= 3 else set())


def which_playwright() -> bool:
    node = shutil.which("node")
    if not node:
        return False
    code = ("const {createRequire}=require('module');const p=require('path');"
            f"const bases=[p.join({json.dumps(str(ROOT))},'playwright','package.json'),__filename];"
            "let ok=false;for(const b of bases){try{createRequire(b)('playwright');ok=true;break}catch(e){}}"
            "if(!ok){try{const g=require('child_process').execSync('npm root -g').toString().trim();"
            "createRequire(p.join(g,'x.js'))('playwright');ok=true}catch(e){}}process.exit(ok?0:1)")
    return subprocess.run([node, "-e", code], capture_output=True).returncode == 0


def readiness() -> dict:
    py_ok = {}
    for mod in ("numpy", "moviepy", "PIL", "edge_tts"):
        r = subprocess.run([sys.executable, "-c", f"import {mod}"], capture_output=True)
        py_ok[mod] = r.returncode == 0
    env = {}
    try:
        from dotenv import dotenv_values

        env = dotenv_values(ROOT / ".env")
    except ImportError:
        pass
    has = lambda k: bool(os.environ.get(k) or env.get(k))  # noqa: E731 - names only, values never read out
    return {
        "node": bool(shutil.which("node")),
        "ffmpeg": bool(shutil.which("ffmpeg")) and bool(shutil.which("ffprobe")),
        "playwright": which_playwright(),
        "python": py_ok,
        "rhubarb": (ROOT / "tools" / ".bin").exists() or bool(shutil.which("rhubarb")),
        "credentials": {k: has(k) for k in ("ELEVENLABS_API_KEY", "ACEMUSIC_API_KEY", "IDEOGRAM_API_KEY",
                                            "RUNPOD_API_KEY", "MODAL_TOKEN_ID", "SIXTYDB_API_KEY")},
        "note": "credentials: True means the variable is set (or a proxy may inject it); nothing was called",
    }


def plan(text: str, a: argparse.Namespace) -> dict:
    flags = {k: getattr(a, k, False) for k in ("music_sync", "footage", "character", "data_viz")}
    fmt_name, p_reasons = detect_platform(text, a.platform)
    formats = load_formats()
    if fmt_name not in formats:
        fmt_name = "landscape"
    fmt = formats[fmt_name]
    dur = detect_duration(text, a.duration)
    scores, reasons, signals = score(text, flags)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    engine = a.engine or ranked[0][0]
    if engine == "ffmpeg" and not ({"reformat", "redub"} & signals) and scores["moviepy"] >= scores["ffmpeg"]:
        engine = "moviepy"
    runner_up = next(e for e, _ in ranked if e != engine)
    long_form = dur is not None and dur > 90
    if engine == "html" and long_form:
        reasons.append("long-form: HTML films are best for short pieces; Remotion scales better past ~90 s")
        if not a.engine:
            engine, runner_up = "remotion", "html"
    tmpl_map = TEMPLATES[engine]
    template = next((tmpl_map[s] for s in ("product_demo", "corporate", "character", "explainer") if s in signals and s in tmpl_map),
                    tmpl_map["default"])
    if engine == "remotion" and fmt["aspect"] != "16:9" and template in ("sprint-review-v2", "product-demo"):
        template = "motion-graphics"  # those templates are 16:9 compositions
    ready = readiness() if not a.no_check else None

    music_sync = "music_sync" in signals
    vo_wanted = any(k in text.lower() for k in ("voice", "seslendirme", "narrat", "anlatıcı", "vo ", "dış ses", "voiceover"))
    audio = {
        "voiceover": ("tools/voiceover.py --brand <brand> (ElevenLabs, paid) — or tools/edge_voice.py (free, word timings)"
                      if vo_wanted else "none requested (add one with /generate-voiceover or tools/edge_voice.py)"),
        "music": ("tools/music_gen.py (ACE-Step) or a licensed track; tools/sfx_synth.py track (free, offline, exact grid)"
                  + "; then tools/beat_map.py --drop-at <film s> to align the drop" if music_sync else
                  "optional bed: tools/music_gen.py --preset corporate-bg, or tools/sfx_synth.py track --style ambient"),
        "sfx": "tools/sfx_synth.py kit (free) or tools/sfx.py (ElevenLabs, paid); place by peak in tools/audio_mix.py",
        "mix": "tools/audio_mix.py mix.json --out out/mix.wav  (ducking, SFX by peak, -14 LUFS / -1 dBTP)",
    }
    render = {
        "remotion": ["npx remotion still <Comp> out/probe.png --frame=N (probe frames)",
                     "npx remotion render <Comp> out/draft.mp4 --scale=0.5 (draft)",
                     "npx remotion render <Comp> out/final.mp4 --codec=h264 --crf=16"],
        "html": ["node tools/html_render.mjs probe film.html --at ...",
                 "node tools/html_render.mjs draft film.html",
                 "node tools/html_render.mjs render film.html --audio out/mix.wav"],
        "moviepy": ["uv run build.py (renders at every stage: placeholders -> silent -> final)"],
        "ffmpeg": ["uv run tools/cutdown.py / addmusic.py / redub.py on the source video"],
    }[engine]
    qa = ["uv run tools/render_qa.py out/<video>.mp4 --format " + fmt_name + (f" --duration {dur:g}" if dur else ""),
          "uv run tools/qc.py --project <project> (pre-render: assets, timing, pacing, loudness)",
          "inspect out/qa/<video>/contact_sheet.png and every evidence strip, fix, re-render"]
    deps_missing = []
    if ready:
        if engine in ("remotion", "html") and not ready["node"]:
            deps_missing.append("node (Node.js 18+)")
        if engine == "html" and not ready["playwright"]:
            deps_missing.append("playwright (cd playwright && npm install && npx playwright install chromium)")
        if not ready["ffmpeg"]:
            deps_missing.append("ffmpeg")
        if engine == "moviepy" and not ready["python"].get("moviepy"):
            deps_missing.append("moviepy (uv sync)")
    if deps_missing and not a.engine:
        alt = "remotion" if engine == "html" and ready and ready["node"] else None
        if alt:
            reasons.append(f"{engine} not ready ({', '.join(deps_missing)}): falling back to {alt}")
            engine, runner_up = alt, engine
    return {
        "brief": text,
        "engine": engine,
        "runnerUp": runner_up,
        "scores": {k: round(v, 1) for k, v in ranked},
        "template": template if engine == a.engine or not a.engine else TEMPLATES[engine]["default"],
        "format": {"name": fmt_name, **{k: fmt[k] for k in ("width", "height", "fps", "aspect", "safe", "maxSeconds")},
                   "draft": "draft916" if fmt["aspect"] == "9:16" else "draft169"},
        "durationSeconds": dur,
        "signals": sorted(signals),
        "aiSource": ("ai" in signals) and "generate source shots with tools/ltx2.py / flux2.py / soulx.py, then compose",
        "reasons": p_reasons + reasons,
        "audio": audio,
        "render": render,
        "qa": qa,
        "dependenciesMissing": deps_missing,
        "readiness": ready,
        "pipeline": "UNIFIED_VIDEO_WORKFLOW: brief -> direction -> engine -> script/storyboard -> timeline -> "
                    "design tokens -> audio plan -> build -> probe frames -> inspect -> fix -> draft -> verify "
                    "motion/timing/audio -> (approval) -> final -> render_qa -> deliver",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Choose engine, template, format and tool chain for a brief")
    ap.add_argument("brief", nargs="?", default="", help="what the video is (any language)")
    ap.add_argument("--platform", help="reels, shorts, tiktok, landscape/youtube, square, portrait45/linkedin")
    ap.add_argument("--duration", type=float, help="seconds")
    ap.add_argument("--engine", choices=["remotion", "html", "moviepy", "ffmpeg"], help="override the choice")
    ap.add_argument("--music-sync", action="store_true")
    ap.add_argument("--footage", action="store_true", help="the source is existing video")
    ap.add_argument("--character", action="store_true")
    ap.add_argument("--data-viz", action="store_true")
    ap.add_argument("--no-check", action="store_true", help="skip dependency readiness checks")
    ap.add_argument("--check", action="store_true", help="only report readiness")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.check:
        print(json.dumps(readiness(), indent=1))
        return 0
    if not a.brief:
        ap.error("give a brief (or --check)")
    r = plan(a.brief, a)
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
        return 0
    f = r["format"]
    print(f"engine:   {r['engine']}  (runner-up {r['runnerUp']}; scores {r['scores']})")
    print(f"template: {r['template']}")
    print(f"format:   {f['name']} {f['width']}x{f['height']} @ {f['fps']} fps ({f['aspect']}), draft {f['draft']}"
          + (f", {r['durationSeconds']:g}s" if r["durationSeconds"] else ""))
    print("why:      " + "\n          ".join(r["reasons"]))
    if r["aiSource"]:
        print(f"ai:       {r['aiSource']}")
    print("render:   " + "\n          ".join(r["render"]))
    print("audio:    " + "\n          ".join(f"{k}: {v}" for k, v in r["audio"].items()))
    print("qa:       " + "\n          ".join(r["qa"]))
    if r["dependenciesMissing"]:
        print("missing:  " + ", ".join(r["dependenciesMissing"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
