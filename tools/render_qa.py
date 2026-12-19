#!/usr/bin/env python3
"""
Post-render QA: technical spec, visual defects, audio defects and A/V sync of a
finished video — with evidence images, so a human can confirm each finding.

    uv run tools/render_qa.py out/video.mp4                          # everything it can infer
    uv run tools/render_qa.py out/video.mp4 --format reels --duration 15
    uv run tools/render_qa.py out/video.mp4 --cuts 2.0,4.5 --holds 6-8 --loop
    uv run tools/render_qa.py out/video.mp4 --audio-ref out/mix.wav  # A/V offset vs the mix
    uv run tools/render_qa.py out/video.mp4 --json --report out/qa/report.json

Exit 1 when an ERROR is found (gate a delivery on it), 0 otherwise.

Checks
  technical  codec, pixel format, resolution / fps / duration / frame count (vs --format or
             --width/--height/--fps/--duration), BT.709 tags, faststart, audio stream, A/V length
  visual     black frames (abrupt vs fade/dip vs head/tail), one- and two-frame flashes,
             animation pops vs hard cuts, frozen sequences (abrupt freeze vs eased hold vs
             final hold vs static video), duplicate-frame stutter, loop seam (position +
             velocity), poster frame (frame 0 blank?)
  audio      clipping runs, sample peak, integrated LUFS / true peak vs -14 / -1, long silences
  sync       cross-correlation offset against --audio-ref; visual events vs audio onsets
  assets     page errors / missing assets recorded in an html_render manifest

Intent: a cut, flash, hold or stationary scene that is ON PURPOSE is reported as INFO
when declared (--cuts/--holds/--flashes/--hits, or the html_render manifest's qaHints), and
heuristics classify the rest (fade vs abrupt, eased vs dead stop). These are pixel
statistics on a downscaled greyscale copy: they catch what changes abruptly, not what
looks wrong. A clean report is not proof of visual quality — look at the contact sheet
and the evidence strips.

Adapted from claude-motion-design (render_template.py pops/loop, SKILL.md §8-9 QA
rules) and claude-remotion-skill (qc_final.py A/V checks). MIT, see
docs/unified/SOURCE_ATTRIBUTION.md.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

TOKENS = Path(__file__).resolve().parent.parent / "lib" / "motion" / "tokens.json"
QW = 144  # analysis width (px); height follows the aspect ratio

BLACK_MEAN = 12.0       # 0-255 luma: frame is black when mean < this and p95 < BLACK_P95
BLACK_P95 = 24.0
FREEZE_EPS = 0.08       # mean abs diff below this = same picture
POP_RATIO = 3.0         # a diff this many times its neighbours is a discontinuity
POP_MIN = 2.0           # ...and at least this big
FLASH_MIN = 2.0
CHANGE_LEVEL = 6.0      # a pixel "changed" between frames when its luma moves more than this
NOISE_AREA = 0.0005     # changes spread over less than this fraction of pixels = grain/encoder noise
LOCAL_OVERLAP = 0.2     # a jump whose changed area barely touches what moved next to it is a state change
IN_PLACE = 0.8          # a change this much inside what changed in the last frames = content changing in place
FLASH_SKIP_RATIO = 0.35  # frames either side of a flash look alike
CLIP_LEVEL = 0.999
CLIP_RUN = 3            # consecutive samples at full scale = a clip
LUFS_TARGET = -14.0
TP_MAX = -1.0


# ----------------------------------------------------------------------------- report

class Report:
    def __init__(self) -> None:
        self.findings: list[dict] = []
        self.data: dict = {}

    def add(self, level: str, check: str, message: str, **extra) -> None:
        self.findings.append({"level": level, "check": check, "message": message, **extra})

    def count(self, level: str) -> int:
        return sum(1 for f in self.findings if f["level"] == level)


# ----------------------------------------------------------------------------- probe

def ffprobe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout)


def rate(s: str | None) -> float | None:
    if not s or s == "0/0":
        return None
    n, _, d = s.partition("/")
    return float(n) / float(d or 1)


def moov_first(path: Path) -> bool | None:
    """True if the moov atom precedes mdat (faststart: plays before fully downloaded)."""
    try:
        with open(path, "rb") as f:
            pos = 0
            for _ in range(64):
                f.seek(pos)
                hdr = f.read(16)
                if len(hdr) < 8:
                    return None
                size = int.from_bytes(hdr[:4], "big")
                kind = hdr[4:8].decode("latin-1")
                if size == 1:
                    size = int.from_bytes(hdr[8:16], "big")
                if kind == "moov":
                    return True
                if kind == "mdat":
                    return False
                if size < 8:
                    return None
                pos += size
    except OSError:
        return None
    return None


def load_formats() -> dict:
    try:
        t = json.loads(TOKENS.read_text())
        return {k: v for k, v in t.get("formats", {}).items() if not k.startswith("$")}
    except (OSError, json.JSONDecodeError):
        return {}


def check_technical(path: Path, info: dict, a: argparse.Namespace, rep: Report) -> dict:
    vs = [s for s in info["streams"] if s.get("codec_type") == "video"]
    aus = [s for s in info["streams"] if s.get("codec_type") == "audio"]
    if not vs:
        if aus:
            rep.add("info", "technical", "audio-only file: video checks skipped")
            au = aus[0]
            rep.data["technical"] = {"audio": {"codec": au.get("codec_name"), "sampleRate": int(au.get("sample_rate", 0)),
                                               "channels": au.get("channels"), "duration": round(float(au.get("duration") or 0), 3)}}
            return rep.data["technical"]
        rep.add("error", "technical", "no video or audio stream")
        return {}
    v = vs[0]
    fps = rate(v.get("avg_frame_rate")) or rate(v.get("r_frame_rate"))
    dur = float(v.get("duration") or info["format"].get("duration") or 0)
    nb = int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else None
    w, h = int(v["width"]), int(v["height"])
    tech = {"codec": v.get("codec_name"), "profile": v.get("profile"), "pixFmt": v.get("pix_fmt"),
            "width": w, "height": h, "fps": round(fps, 3) if fps else None, "duration": round(dur, 3),
            "frames": nb, "colorSpace": v.get("color_space"), "colorRange": v.get("color_range"),
            "colorTransfer": v.get("color_transfer"), "colorPrimaries": v.get("color_primaries"),
            "bitrateKbps": round(int(info["format"].get("bit_rate", 0)) / 1000) if info["format"].get("bit_rate") else None,
            "faststart": moov_first(path) if path.suffix.lower() in (".mp4", ".mov", ".m4v") else None,
            "audio": None}
    exp: dict = {}
    if a.format:
        fm = load_formats().get(a.format)
        if not fm:
            rep.add("warning", "technical", f"unknown --format {a.format} (see lib/motion/tokens.json formats)")
        else:
            exp.update(width=fm["width"], height=fm["height"], fps=fm.get("fps"), maxSeconds=fm.get("maxSeconds"))
    for k in ("width", "height", "fps", "duration"):
        if getattr(a, k, None) is not None:
            exp[k] = getattr(a, k)
    if a.codec:
        exp["codec"] = a.codec
    tech["expected"] = exp

    codec = exp.get("codec", "h264")
    if tech["codec"] != codec:
        rep.add("error" if a.codec else "warning", "technical", f"video codec {tech['codec']} (expected {codec})")
    if tech["pixFmt"] not in ("yuv420p", "yuvj420p"):
        rep.add("warning", "technical", f"pixel format {tech['pixFmt']}: many players/platforms need yuv420p")
    if w % 2 or h % 2:
        rep.add("error", "technical", f"odd dimensions {w}x{h}: H.264 4:2:0 needs even sizes")
    if "width" in exp and (w, h) != (exp["width"], exp["height"]):
        rep.add("error", "technical", f"resolution {w}x{h}, expected {exp['width']}x{exp['height']}")
    if exp.get("fps") and fps and abs(fps - exp["fps"]) > 0.01:
        rep.add("error", "technical", f"frame rate {fps:.3f}, expected {exp['fps']}")
    if fps and abs(fps - round(fps)) > 0.01 and abs(fps - 29.97) > 0.01 and abs(fps - 23.976) > 0.01:
        rep.add("warning", "technical", f"unusual frame rate {fps:.3f} (variable frame rate?)")
    if exp.get("duration") is not None and fps:
        if abs(dur - exp["duration"]) > 1.0 / fps + 1e-3:
            rep.add("error", "technical", f"duration {dur:.3f}s, expected {exp['duration']}s (±1 frame)")
    if exp.get("maxSeconds") and dur > exp["maxSeconds"]:
        rep.add("warning", "technical", f"{dur:.1f}s is over the {a.format} limit of {exp['maxSeconds']}s")
    if nb is not None and fps and abs(nb - dur * fps) > 1.5:
        rep.add("warning", "technical", f"frame count {nb} != duration x fps ({dur * fps:.1f}): dropped/duplicated frames?")
    if tech["colorSpace"] in (None, "unknown") or tech["colorPrimaries"] in (None, "unknown"):
        rep.add("info", "technical", "colour tags missing: players assume BT.709 for HD, BT.601 for SD — tag it explicitly")
    elif tech["colorSpace"] != "bt709" and h >= 720:
        rep.add("warning", "technical", f"colour space {tech['colorSpace']} on HD material (expected bt709)")
    if tech["faststart"] is False:
        rep.add("warning", "technical", "moov atom after mdat: not faststart (re-mux with -movflags +faststart)")

    if not aus:
        rep.add("warning" if not a.silent_ok else "info", "technical", "no audio stream")
    else:
        au = aus[0]
        adur = float(au.get("duration") or 0)
        tech["audio"] = {"codec": au.get("codec_name"), "sampleRate": int(au.get("sample_rate", 0)),
                         "channels": au.get("channels"), "duration": round(adur, 3)}
        if adur and abs(adur - dur) > 0.1:
            rep.add("warning", "technical", f"audio {adur:.2f}s vs video {dur:.2f}s: tail is silent or cut")
        if au.get("codec_name") not in ("aac", "mp3", "opus"):
            rep.add("info", "technical", f"audio codec {au.get('codec_name')}")
    rep.data["technical"] = tech
    return tech


# ----------------------------------------------------------------------------- visual

def decode_gray(path: Path, w: int, h: int) -> np.ndarray:
    qh = max(2, int(round(QW * h / w / 2)) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-vf",
                          f"scale={QW}:{qh}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, qh, QW).astype(np.float32)


def parse_times(s: str | None) -> list[float]:
    return [float(x) for x in s.split(",") if x.strip()] if s else []


def parse_ranges(s: str | None) -> list[tuple[float, float]]:
    out = []
    for part in (s or "").split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            out.append((float(a), float(b)))
    return out


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[start, end] inclusive index runs where mask is True."""
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        elif not m and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def check_visual(fr: np.ndarray, fps: float, a: argparse.Namespace, hints: dict, rep: Report) -> dict:
    n = len(fr)
    t = lambda i: round(i / fps, 3)  # noqa: E731
    near = lambda i, times, tol=1.5: any(abs(i - x * fps) <= tol for x in times)  # noqa: E731
    in_ranges = lambda i, rs: any(x * fps - 1 <= i <= y * fps + 1 for x, y in rs)  # noqa: E731
    cuts = hints["cuts"]
    holds = hints["holds"]
    flashes_ok = hints["flashes"]
    hits = hints.get("hits", [])

    mean = fr.mean(axis=(1, 2))
    p95 = np.percentile(fr.reshape(n, -1), 95, axis=1)
    d = np.zeros(n)
    d[1:] = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))  # d[i] = |f[i] - f[i-1]|
    area = np.zeros(n)
    area[1:] = (np.abs(np.diff(fr, axis=0)) > CHANGE_LEVEL).mean(axis=(1, 2))  # fraction of pixels that changed

    _changed: dict[int, np.ndarray] = {}

    def changed(i: int) -> np.ndarray:
        """Pixels that changed from frame i-1 to i, grown by 2 px (at analysis size)."""
        if i not in _changed:
            m = np.abs(fr[i] - fr[i - 1]) > CHANGE_LEVEL
            g = m.copy()
            for dy, dx in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                g |= np.roll(np.roll(m, dy, axis=0), dx, axis=1)
            _changed[i] = g
        return _changed[i]

    def in_place(i: int, back: int = 6) -> bool:
        """The change at frame i lands where things already changed in the last `back` frames:
        content swapping in place (counter digits, ticker, typing), not an element moving into
        new territory, which is what a pop or a stutter of a MOVING element looks like."""
        mi = changed(i)
        if not mi.any() or i < 2:
            return False
        terr = np.zeros_like(mi)
        for j in range(max(1, i - back), i):
            terr |= changed(j)
        return float((mi & terr).sum()) / float(mi.sum()) >= IN_PLACE

    # the same picture: no difference, or only grain/encoder noise (tiny changes spread thin;
    # per-frame film grain alone sits right at FREEZE_EPS and would make holds flicker in and out)
    same = np.zeros(n, dtype=bool)
    same[1:] = (d[1:] < FREEZE_EPS) | ((area[1:] < NOISE_AREA) & (d[1:] < 3 * FREEZE_EPS))

    def stepped_in_place(first: int, last: int) -> bool:
        """Frames first..last look like a flash, but they are a local, in-place change in a
        region that keeps stepping (repeated frames nearby): a counter showing 146-147-148."""
        if area[first] > 0.1 or not in_place(first):
            return False
        lo, hi = max(1, first - 6), min(n, last + 8)
        repeats = int(same[lo:hi].sum()) - int(same[first:last + 2].sum())
        return repeats >= 2
    moving = d[1:][d[1:] > FREEZE_EPS]
    med_motion = float(np.median(moving)) if len(moving) else 0.0
    stats = {"frames": n, "meanLuma": round(float(mean.mean()), 1), "medianMotion": round(med_motion, 3),
             "maxDiff": round(float(d.max()), 2), "blackFrames": 0, "flashes": 0, "pops": 0, "cuts": [],
             "freezes": 0, "duplicates": 0}
    if n < 3:
        rep.add("warning", "visual", f"only {n} frames: visual checks skipped")
        return stats
    evidence: list[int] = []

    # --- poster / frame 0
    if mean[0] < BLACK_MEAN and p95[0] < BLACK_P95:
        rep.add("info", "visual", "frame 0 is black: thumbnails/autoplay grids show frame 0 — design a poster frame",
                frame=0, time=0.0)

    # --- black frames
    black = (mean < BLACK_MEAN) & (p95 < BLACK_P95)
    stats["blackFrames"] = int(black.sum())
    if black.all():
        rep.add("error", "visual", "every frame is black")
    else:
        for s, e in runs(black):
            length = e - s + 1
            if s == 0:
                rep.add("info", "visual", f"starts on black for {length} frame(s) (fade-in/head)", frame=s, time=t(s))
                continue
            if e == n - 1:
                rep.add("info", "visual", f"ends on black for {length} frame(s) (fade-out/tail)", frame=s, time=t(s))
                continue
            before = mean[max(0, s - 3):s]
            after = mean[e + 1:e + 4]
            # a fade/dip ramps: the frames next to the black run are already dark-ish or ramping
            abrupt_in = mean[s - 1] > 3 * BLACK_MEAN and (len(before) < 2 or abs(before[-1] - before[0]) < 0.5 * before[-1])
            abrupt_out = len(after) and after[0] > 3 * BLACK_MEAN
            if near(s, cuts, 2) and length >= 2 and not (abrupt_in and abrupt_out and length <= 2):
                rep.add("info", "visual", f"black for {length} frame(s) at a declared cut", frame=s, time=t(s))
            elif abrupt_in and abrupt_out and length <= 3:
                rep.add("error", "visual", f"unintended black frame(s): {length} frame(s) of black between bright frames",
                        frame=s, time=t(s), frames=[int(s), int(e)])
                evidence.append(s)
            elif abrupt_in and abrupt_out:
                rep.add("warning", "visual", f"{length / fps:.2f}s of black cut in abruptly (no fade)", frame=s, time=t(s))
                evidence.append(s)
            else:
                rep.add("info", "visual", f"dip to black for {length} frame(s) (fade through black)", frame=s, time=t(s))

    # --- one- and two-frame flashes (n differs from both neighbours while they match each other)
    flash_frames: set[int] = set()
    stepped_changes: list[float] = []
    for i in range(1, n - 1):
        a1, b1 = d[i], d[i + 1]
        skip = float(np.abs(fr[i + 1] - fr[i - 1]).mean())
        if min(a1, b1) > FLASH_MIN and skip < FLASH_SKIP_RATIO * min(a1, b1):
            flash_frames.add(i)
            kind = "black" if black[i] else ("bright" if mean[i] > mean[i - 1] else "dark")
            if black[i]:
                continue  # already reported as a black frame
            if near(i, flashes_ok):
                rep.add("info", "visual", f"declared {kind} flash", frame=i, time=t(i))
            elif stepped_in_place(i, i):
                stepped_changes.append(t(i))
            else:
                rep.add("error", "visual", f"single-frame {kind} flash (frame differs from both neighbours, which match)",
                        frame=i, time=t(i), diff=round(min(a1, b1), 2), neighbourMatch=round(skip, 2))
                evidence.append(i)
                stats["flashes"] += 1
    for i in range(1, n - 2):
        if i in flash_frames or i + 1 in flash_frames:
            continue
        a1, b1 = d[i], d[i + 2]
        skip = float(np.abs(fr[i + 2] - fr[i - 1]).mean())
        inner = float(np.abs(fr[i + 1] - fr[i]).mean())
        if min(a1, b1) > FLASH_MIN and skip < FLASH_SKIP_RATIO * min(a1, b1) and inner < 0.5 * min(a1, b1):
            if black[i] and black[i + 1]:
                continue
            if near(i, flashes_ok):
                rep.add("info", "visual", "declared two-frame flash", frame=i, time=t(i))
            elif stepped_in_place(i, i + 1):
                stepped_changes.append(t(i))
            else:
                rep.add("error", "visual", "two-frame flash (2 frames differ from the matching frames around them)",
                        frame=i, time=t(i), diff=round(min(a1, b1), 2))
                evidence.append(i)
                stats["flashes"] += 1
            flash_frames.update((i, i + 1))

    def local_change(i: int) -> bool:
        mi = changed(i)
        if not mi.any():
            return False
        around = np.zeros_like(mi)
        for j in (i - 2, i - 1, i + 1, i + 2):
            if 1 <= j < n:
                around |= changed(j)
        return float((mi & around).sum()) / float(mi.sum()) < LOCAL_OVERLAP

    # --- pops vs cuts
    detected_cuts = []
    instant: list[float] = []
    hit_pops: list[float] = []
    for i in range(1, n):
        nb = max(d[i - 1] if i > 1 else 0, d[i + 1] if i + 1 < n else 0, 0.3)
        if not (d[i] > POP_RATIO * nb and d[i] > POP_MIN):
            continue
        if i in flash_frames or i - 1 in flash_frames or black[i] or black[i - 1]:
            continue
        x, y = fr[i - 1].ravel(), fr[i].ravel()
        corr = float(np.corrcoef(x, y)[0, 1]) if x.std() > 1 and y.std() > 1 else 0.0
        if near(i, cuts):
            detected_cuts.append(t(i))
        elif corr < 0.6 or d[i] > 25:
            detected_cuts.append(t(i))  # new picture: an (undeclared) hard cut, normal in edits
        elif max(d[i - 1] if i > 1 else 0, d[i + 1] if i + 1 < n else 0) < FREEZE_EPS:
            # nothing moves on either side: an instant state change on a still picture
            # (counter tick, text swap, UI toggle, hit), not motion that skipped a step
            instant.append(t(i))
        elif local_change(i) or in_place(i):
            # what jumped was not moving: the frames around it change elsewhere (a caption
            # fading in while a counter ticks). A pop is a MOVING element skipping ahead.
            instant.append(t(i))
        elif near(i, hits):
            # a declared hit (beat punch, impact shake): an instant jump on purpose. Motion
            # blur smooths it in a final render; a draft without blur shows it as a pop.
            hit_pops.append(t(i))
        else:
            rep.add("warning", "visual", "animation pop: the picture jumps in one frame while nearby frames move smoothly",
                    frame=i, time=t(i), diff=round(float(d[i]), 2), neighbours=round(float(nb), 2), correlation=round(corr, 3))
            evidence.append(i)
            stats["pops"] += 1
    stats["cuts"] = detected_cuts
    stats["instantChanges"] = len(instant)
    if stepped_changes:
        rep.add("info", "visual", f"{len(stepped_changes)} stepped in-place change(s) that look like a flash in pixel terms "
                f"(counter digits returning to a similar shape) at {', '.join(f'{x:.2f}s' for x in stepped_changes[:8])}")
    if hit_pops:
        rep.add("info", "visual", f"{len(hit_pops)} one-frame jump(s) on declared hits (beat punches) at "
                + ", ".join(f"{x:.2f}s" for x in hit_pops[:12]))
    stats["hitJumps"] = len(hit_pops)
    if instant:
        rep.add("info", "visual", f"{len(instant)} instant change(s) of still elements (counter ticks, text swaps, hits) at "
                + ", ".join(f"{x:.2f}s" for x in instant[:12]))
    undeclared = [c for c in detected_cuts if not any(abs(c - x) <= 1.5 / fps for x in cuts)]
    if detected_cuts:
        rep.add("info", "visual", f"{len(detected_cuts)} hard cut(s) at {', '.join(f'{c:.2f}s' for c in detected_cuts[:12])}"
                + (f" ({len(undeclared)} undeclared)" if cuts and undeclared else ""))
    for c in cuts:
        if not any(abs(c - x) <= 1.5 / fps for x in detected_cuts):
            rep.add("info", "visual", f"declared cut at {c:.2f}s not visible as a hard cut (soft transition?)", time=c)

    # --- frozen sequences and duplicate-frame stutter
    if same[1:].all():
        rep.add("info", "visual", "the whole video is one still picture")
    else:
        # "fast" is relative to this video's own motion: a small object moving steadily
        # changes few pixels, so an absolute threshold would miss its freezes
        v_hi = max(0.5 * med_motion, 3 * FREEZE_EPS)
        stepped: list[float] = []
        min_freeze = max(3, int(round(a.freeze_seconds * fps)))
        for s, e in runs(same):
            a0, b0 = s - 1, e  # frames a0..b0 are identical
            length = b0 - a0 + 1
            if a0 < 0 or black[a0:b0 + 1].all():
                continue  # black runs are the black-frame check's business (fades, dips)
            # both frames on each side must move fast: a deceleration into a still
            # (spring tail, ease-out) is a hold, not motion that stopped dead
            speed_in = float(d[max(1, a0 - 1):a0 + 1].min()) if a0 >= 1 else 0.0
            speed_out = float(d[b0 + 1:b0 + 3].min()) if b0 + 1 < n else 0.0
            # other repeats right around this one = stepped motion by design (integer
            # counter tail, ticker, 12/15 fps animation on 30), not a dropped frame/freeze
            lo, hi = max(1, a0 - 5), min(n, b0 + 6)
            repeats = int(same[lo:hi].sum()) - int(same[a0 + 1:b0 + 1].sum())
            declared = in_ranges(a0, holds) and in_ranges(b0, holds)
            # ...and not ramping: an eased stop decelerates (last step << the one before),
            # an eased start accelerates out of the still
            decel = a0 >= 2 and d[a0] < 0.35 * d[a0 - 1]
            accel = b0 + 2 < n and d[b0 + 1] < 0.35 * d[b0 + 2]
            abrupt = speed_in > v_hi and speed_out > v_hi and not decel and not accel
            if b0 == n - 1:
                if length >= min_freeze:
                    rep.add("info", "visual", f"final hold of {length / fps:.2f}s", frame=int(a0), time=t(a0))
                continue
            if abrupt and repeats >= 2 and length < min_freeze:
                stepped.append(t(a0))
                continue
            if length <= 2:
                if abrupt and (repeats >= 2 or (b0 + 1 < n and in_place(b0 + 1, back=8))):
                    # the motion around the repeat is content changing in place: stepped, not a stutter
                    stepped.append(t(a0))
                elif abrupt:
                    stats["duplicates"] += 1
                    rep.add("warning", "visual", "duplicated frame during fast motion (stutter/dropped frame)",
                            frame=int(a0), time=t(a0), speedIn=round(speed_in, 2), speedOut=round(speed_out, 2))
                    evidence.append(int(a0) + 1)
                continue
            if declared:
                rep.add("info", "visual", f"declared hold {length / fps:.2f}s", frame=int(a0), time=t(a0))
            elif abrupt:
                stats["freezes"] += 1
                rep.add("error", "visual", f"unexpected freeze: motion stops dead for {length} frames ({length / fps:.2f}s) and resumes",
                        frame=int(a0), time=t(a0), frames=[int(a0), int(b0)], speedIn=round(speed_in, 2), speedOut=round(speed_out, 2))
                evidence.append(int(a0) + 1)
            elif length >= min_freeze and speed_in > v_hi:
                stats["freezes"] += 1
                rep.add("warning", "visual", f"motion stops dead into a {length / fps:.2f}s freeze (frames {a0}-{b0}), "
                        f"no ease-out; if it is a hold, ease it, or declare it with --holds {a0 / fps:.2f}-{b0 / fps:.2f}",
                        frame=int(a0), time=t(a0))
                evidence.append(int(a0) + 1)
            elif length >= min_freeze and speed_out > v_hi:
                rep.add("info", "visual", f"hold of {length / fps:.2f}s ends on an instant change (a hit or cut?)",
                        frame=int(b0), time=t(b0))
            elif length >= min_freeze:
                rep.add("info", "visual", f"hold of {length / fps:.2f}s (eased in and out)", frame=int(a0), time=t(a0))
            # shorter eased holds are normal motion design: no finding
        if stepped:
            rep.add("info", "visual", f"stepped motion (frames repeat in a regular pattern: counter, ticker or low-fps "
                    f"animation) around {', '.join(f'{x:.2f}s' for x in stepped[:8])}")

    # --- loop seam
    if hints["loop"]:
        steps = d[1:]
        med = float(np.median(steps)) or 0.3
        seam = float(np.abs(fr[-1] - fr[0]).mean())
        vin, vout = float(np.abs(fr[-1] - fr[-2]).mean()), float(np.abs(fr[1] - fr[0]).mean())
        stats["loop"] = {"seamDiff": round(seam, 2), "medianStep": round(med, 2), "velocityIn": round(vin, 2), "velocityOut": round(vout, 2)}
        if seam > max(2 * med, 1.0):
            rep.add("error", "visual", f"loop seam jumps: last->first diff {seam:.2f} vs median step {med:.2f} "
                    "(positions at t=0 and t=T differ)", frame=n - 1, time=t(n - 1))
            evidence.append(n - 1)
        if abs(vin - vout) > max(1.0, 0.5 * max(vin, vout)):
            rep.add("error", "visual", f"loop speed break: motion into the seam {vin:.2f} vs out {vout:.2f} "
                    "(add the previous cycle's spring tails)", frame=0, time=0.0)
        if seam <= max(2 * med, 1.0) and abs(vin - vout) <= max(1.0, 0.5 * max(vin, vout)):
            rep.add("info", "visual", f"loop seam OK (position {seam:.2f}, velocity {vin:.2f}/{vout:.2f})")

    stats["evidenceFrames"] = sorted(set(evidence))[:16]
    stats["diffSeries"] = [round(float(x), 3) for x in d]
    rep.data["visual"] = stats
    return stats


# ----------------------------------------------------------------------------- audio

def decode_audio(path: Path, sr: int = 48000) -> np.ndarray | None:
    """(samples, channels) float at `sr`, channels kept as they are.

    Never `-ac 1`: ffmpeg's stereo->mono downmix sums channels at -3 dB each, so identical
    channels at 0.9 read as 1.27 and a clean master looks clipped.
    """
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                         "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        ch = max(1, int(pr.stdout.strip().split(",")[0]))
    except ValueError:
        return None
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ar", str(sr),
                        "-f", "f32le", "-"], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    x = np.frombuffer(r.stdout, dtype="<f4").astype(np.float64)
    return x[: len(x) // ch * ch].reshape(-1, ch)


def flat_tops(x: np.ndarray, sr: int, win_s: float = 0.05, min_level: float = 0.5, frac: float = 0.25) -> list[tuple[float, float, float]]:
    """Windows whose samples pile up at the window's peak: a clipped (flat-topped) waveform.

    Survives lossy encoding, where decoded clipping no longer sits at exactly full scale
    (AAC rounds the flat tops into ripple a few % below the peak). Clean sine: ~13% of
    samples within 3% of the peak; music/limited masters: < 5%; a sine driven 3.5x into
    clipping: ~50-80%. Returns (time, peak, fraction).
    """
    w = int(win_s * sr)
    out = []
    for c in range(x.shape[1]):
        y = np.abs(x[:, c])
        n = len(y) // w
        if n == 0:
            continue
        Y = y[: n * w].reshape(n, w)
        mx = Y.max(axis=1)
        fr = (Y >= 0.97 * mx[:, None]).mean(axis=1)
        for i in np.nonzero((mx >= min_level) & (fr >= frac))[0]:
            out.append((round(i * win_s, 3), float(mx[i]), float(fr[i])))
    return sorted(out)


def check_audio(path: Path, x: np.ndarray, sr: int, a: argparse.Namespace, rep: Report) -> dict:
    out: dict = {"channels": int(x.shape[1])}
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    out["samplePeakDbfs"] = round(20 * np.log10(peak + 1e-12), 2)
    # clipping 1: runs of samples at full scale, per channel (PCM / lossless)
    clip_runs = []
    for c in range(x.shape[1]):
        hot = np.abs(x[:, c]) >= CLIP_LEVEL
        if hot.any():
            clip_runs += [(s, e) for s, e in runs(hot) if e - s + 1 >= CLIP_RUN]
    clip_runs.sort()
    out["clipRuns"] = len(clip_runs)
    if clip_runs:
        times = [round(s / sr, 3) for s, _ in clip_runs[:6]]
        rep.add("error", "audio", f"clipping: {len(clip_runs)} run(s) of >= {CLIP_RUN} samples at full scale "
                f"(first at {', '.join(map(str, times))} s)", time=times[0], clipRuns=len(clip_runs))
    # clipping 2: flat-topped waveform (clipping that went through a lossy encoder)
    tops = flat_tops(x, sr)
    out["flatTopWindows"] = len(tops)
    if len(tops) >= 2 and not clip_runs:
        loud = [tp for tp in tops if tp[1] >= 0.89]
        lvl = "error" if len(loud) >= 2 else "warning"
        rep.add(lvl, "audio", f"clipping: flat-topped waveform in {len(tops)} x 50 ms window(s) from {tops[0][0]} s "
                f"(up to {max(tp[2] for tp in tops):.0%} of samples at the peak; "
                + ("clipped before encoding)" if lvl == "error" else "clipped before a gain change, or a square-wave sound)"),
                time=tops[0][0], flatTopWindows=len(tops))
    x = x.mean(axis=1)
    # silence
    win = int(0.05 * sr)
    if len(x) >= win:
        nwin = len(x) // win
        rms = np.sqrt((x[: nwin * win].reshape(nwin, win) ** 2).mean(axis=1) + 1e-12)
        silent = 20 * np.log10(rms) < -60
        if silent.all():
            rep.add("warning", "audio", "the audio track is silent")
        else:
            for s, e in runs(silent):
                secs = (e - s + 1) * 0.05
                if secs >= a.silence_seconds and s > 0 and e < nwin - 1:
                    rep.add("warning", "audio", f"{secs:.1f}s of silence mid-video", time=round(s * 0.05, 2))
    # loudness
    from qc import MIN_LOUDNESS_SECONDS, measure_loudness  # noqa: PLC0415

    m = measure_loudness(path)
    if m and m.get("lufs") is not None:
        out.update(lufs=m["lufs"], truePeak=m["true_peak"], lra=m["lra"])
        short = len(x) / sr < MIN_LOUDNESS_SECONDS
        if abs(m["lufs"] - a.lufs) > 1.0:
            rep.add("info" if short else "warning", "audio",
                    f"integrated loudness {m['lufs']:.1f} LUFS (target {a.lufs}; fix: tools/qc.py --render FILE --fix)"
                    + (" — clip shorter than 3 s, measurement unreliable" if short else ""))
        if m["true_peak"] is not None and m["true_peak"] > TP_MAX:
            rep.add("warning" if m["true_peak"] <= 0 else "error", "audio",
                    f"true peak {m['true_peak']:.2f} dBTP (ceiling {TP_MAX})")
    rep.data["audio"] = out
    return out


def onset_times(x: np.ndarray, sr: int) -> np.ndarray:
    hop, nfft = 512, 1024
    if len(x) < nfft * 2:
        return np.array([])
    n = 1 + (len(x) - nfft) // hop
    idx = np.arange(nfft)[None, :] + hop * np.arange(n)[:, None]
    mag = np.log1p(100 * np.abs(np.fft.rfft(x[idx] * np.hanning(nfft), axis=1)))
    flux = np.maximum(0, np.diff(mag, axis=0)).sum(axis=1)
    thr = flux.mean() + 2 * flux.std()
    w = max(1, int(0.05 * sr / hop))
    peaks = [i for i in range(w, len(flux) - w) if flux[i] >= thr and flux[i] == flux[i - w:i + w + 1].max()]
    return (np.array(peaks) + 1) * hop / sr


def check_sync(x: np.ndarray | None, sr: int, d: np.ndarray | None, fps: float, a: argparse.Namespace, rep: Report) -> dict:
    out: dict = {}
    if x is not None and a.audio_ref:
        ref = decode_audio(Path(a.audio_ref), sr)
        ref = ref.mean(axis=1) if ref is not None else None
        if ref is None:
            rep.add("warning", "sync", f"could not decode --audio-ref {a.audio_ref}")
        else:
            # envelope cross-correlation at 1 kHz, +-1 s
            def env(y):
                k = sr // 1000
                m = len(y) // k
                return np.abs(y[: m * k]).reshape(m, k).mean(axis=1)

            e1, e2 = env(x), env(ref)
            L = min(len(e1), len(e2))
            e1, e2 = e1[:L] - e1[:L].mean(), e2[:L] - e2[:L].mean()
            nfft = 1 << int(np.ceil(np.log2(2 * L)))
            cc = np.fft.irfft(np.fft.rfft(e1, nfft) * np.conj(np.fft.rfft(e2, nfft)), nfft)
            lags = np.concatenate([np.arange(0, 1001), np.arange(-1000, 0)])
            vals = np.concatenate([cc[:1001], cc[-1000:]])
            off_ms = int(lags[int(np.argmax(vals))])
            out["offsetVsRefMs"] = off_ms
            if abs(off_ms) > 1000.0 / fps:
                rep.add("error", "sync", f"audio is {abs(off_ms)} ms {'late' if off_ms > 0 else 'early'} vs --audio-ref "
                        f"(> 1 frame)", offsetMs=off_ms)
            else:
                rep.add("info", "sync", f"audio matches --audio-ref within {abs(off_ms)} ms")
    if x is not None and d is not None and len(d) > 4:
        med = float(np.median(d[1:])) or 0.1
        vis = [i / fps for i in range(1, len(d) - 1) if d[i] > max(4 * med, 3.0) and d[i] >= d[i - 1] and d[i] >= d[i + 1]]
        ons = onset_times(x, sr)
        pairs = []
        for v in vis:
            if len(ons):
                j = int(np.argmin(np.abs(ons - v)))
                if abs(ons[j] - v) <= 0.2:
                    pairs.append(ons[j] - v)
        out["visualEvents"] = len(vis)
        out["audioOnsets"] = int(len(ons))
        out["matchedEvents"] = len(pairs)
        if len(pairs) >= 4:
            medoff = float(np.median(pairs)) * 1000
            out["eventOffsetMs"] = round(medoff, 1)
            level = "warning" if abs(medoff) > 1.5 * 1000 / fps else "info"
            rep.add(level, "sync", f"visual hits vs audio onsets: median {medoff:+.0f} ms over {len(pairs)} events "
                    f"({'audio after picture' if medoff > 0 else 'audio before picture'})" if level == "warning" else
                    f"visual hits line up with audio onsets (median {medoff:+.0f} ms over {len(pairs)} events)")
    rep.data["sync"] = out
    return out


# ----------------------------------------------------------------------------- evidence

def contact_sheet(video: Path, out: Path, n_frames: int, count: int = 12, cols: int = 6, width: int = 180) -> None:
    step = max(1, n_frames // count)
    sel = "+".join(f"eq(n\\,{min(n_frames - 1, i * step + step // 2)})" for i in range(count))
    rows = -(-count // cols)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                    f"select='{sel}',scale={width}:-2,tile={cols}x{rows}:padding=4:color=white",
                    "-frames:v", "1", "-fps_mode", "passthrough", str(out)], check=False)


def evidence_strip(video: Path, frame: int, out: Path, width: int = 240) -> None:
    a = max(0, frame - 1)
    sel = "+".join(f"eq(n\\,{i})" for i in (a, a + 1, a + 2))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                    f"select='{sel}',scale={width}:-2,tile=3x1:padding=4:color=red",
                    "-frames:v", "1", "-fps_mode", "passthrough", str(out)], check=False)


# ----------------------------------------------------------------------------- main

def load_hints(video: Path, a: argparse.Namespace, rep: Report) -> dict:
    hints = {"cuts": parse_times(a.cuts), "holds": parse_ranges(a.holds), "flashes": parse_times(a.flashes),
             "hits": parse_times(a.hits), "loop": a.loop}
    man = Path(a.manifest) if a.manifest else video.with_suffix(".render.json")
    if man.exists():
        try:
            m = json.loads(man.read_text())
        except json.JSONDecodeError:
            m = {}
        q = m.get("qaHints", {})
        hints["cuts"] += [c for c in q.get("cuts", []) if c not in hints["cuts"]]
        hints["holds"] += [tuple(h) for h in q.get("holds", [])]
        hints["flashes"] += q.get("flashes", [])
        hints["hits"] += q.get("hits", [])
        hints["loop"] = hints["loop"] or bool(q.get("loop"))
        rep.data["manifest"] = str(man)
        errs = m.get("pageErrors") or []
        missing = [e for e in errs if "404" in e or "request failed" in e or "not found" in e.lower()]
        if missing:
            rep.add("error", "assets", f"{len(missing)} missing asset(s) during render: {missing[0]}", count=len(missing))
        if len(errs) > len(missing):
            rep.add("error", "assets", f"{len(errs) - len(missing)} page error(s) during render: "
                    f"{[e for e in errs if e not in missing][0]}")
        for w in m.get("warnings", []):
            rep.add("warning", "render", w)
    return hints


def run_qa(video: Path, a: argparse.Namespace) -> Report:
    rep = Report()
    info = ffprobe(video)
    tech = check_technical(video, info, a, rep)
    hints = load_hints(video, a, rep)
    rep.data["hints"] = {**hints, "holds": [list(h) for h in hints["holds"]]}
    fps = tech.get("fps") or 30.0
    fr = None
    if tech.get("width") and not a.skip_visual:
        fr = decode_gray(video, tech["width"], tech["height"])
        check_visual(fr, fps, a, hints, rep)
    x = None
    if tech.get("audio") and not a.skip_audio:
        xs = decode_audio(video)
        if xs is not None:
            check_audio(video, xs, 48000, a, rep)
            x = xs.mean(axis=1)
    d = None
    if fr is not None and len(fr) > 1:
        d = np.zeros(len(fr))
        d[1:] = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    check_sync(x, 48000, d, fps, a, rep)

    out_dir = Path(a.out_dir) if a.out_dir else video.parent / "qa" / video.stem
    if not a.no_images and fr is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        sheet = out_dir / "contact_sheet.png"
        contact_sheet(video, sheet, len(fr))
        rep.data["contactSheet"] = str(sheet)
        strips = []
        for i in rep.data.get("visual", {}).get("evidenceFrames", []):
            p = out_dir / f"evidence_f{i:05d}.png"
            evidence_strip(video, i, p)
            strips.append(str(p))
        rep.data["evidence"] = strips
    return rep


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Post-render QA: spec, black/flash/pop/freeze/loop, clipping/loudness, A/V sync")
    ap.add_argument("video")
    ap.add_argument("--format", help="expected delivery format from lib/motion/tokens.json (reels, landscape, draft916, ...)")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--fps", type=float)
    ap.add_argument("--duration", type=float, help="expected duration (s), ±1 frame")
    ap.add_argument("--codec", help="expected video codec (default warns if not h264)")
    ap.add_argument("--cuts", help="intentional hard cuts, seconds: 2.0,4.5")
    ap.add_argument("--holds", help="intentional holds/stills, ranges: 3-4.5,8-9")
    ap.add_argument("--flashes", help="intentional flashes, seconds")
    ap.add_argument("--hits", help="intentional one-frame jumps (beat punches, impact shakes), seconds")
    ap.add_argument("--loop", action="store_true", help="video must loop seamlessly (position + velocity)")
    ap.add_argument("--manifest", help="html_render manifest (default <video>.render.json if present)")
    ap.add_argument("--audio-ref", help="the mix the video should carry (A/V offset by cross-correlation)")
    ap.add_argument("--lufs", type=float, default=LUFS_TARGET)
    ap.add_argument("--freeze-seconds", type=float, default=0.5, help="report freezes at least this long (default 0.5)")
    ap.add_argument("--silence-seconds", type=float, default=2.0)
    ap.add_argument("--silent-ok", action="store_true", help="no audio stream is fine")
    ap.add_argument("--skip-visual", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    ap.add_argument("--out-dir", help="contact sheet + evidence strips (default <video dir>/qa/<name>/)")
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--report", help="write the JSON report here (default <out-dir>/report.json)")
    ap.add_argument("--json", action="store_true", help="print the JSON report")
    return ap


def qa_args(video: str | Path, *extra: str) -> argparse.Namespace:
    """Default arguments for run_qa() when called from another tool (qc.py --visual)."""
    return build_parser().parse_args([str(video), *extra])


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)

    video = Path(a.video)
    if not video.exists():
        print(f"Error: {video} not found", file=sys.stderr)
        return 1
    try:
        rep = run_qa(video, a)
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    result = {"video": str(video), "errors": rep.count("error"), "warnings": rep.count("warning"),
              "findings": rep.findings, **{k: v for k, v in rep.data.items() if k != "visual"},
              "visual": {k: v for k, v in rep.data.get("visual", {}).items() if k != "diffSeries"},
              "limitations": "Heuristic pixel/sample statistics: they flag abrupt changes, not taste. "
                             "Review the contact sheet and evidence strips; a clean report is not proof of quality."}
    out_dir = Path(a.out_dir) if a.out_dir else video.parent / "qa" / video.stem
    rp = Path(a.report) if a.report else out_dir / "report.json"
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(json.dumps({**result, "diffSeries": rep.data.get("visual", {}).get("diffSeries")}, indent=1))
    if a.json:
        print(json.dumps(result, indent=1))
    else:
        t = rep.data.get("technical", {})
        print(f"{video.name}: {t.get('width')}x{t.get('height')} {t.get('fps')} fps {t.get('duration')}s "
              f"{t.get('codec')}/{t.get('pixFmt')} {t.get('colorSpace') or '?'}"
              + (f", audio {t['audio']['codec']} {t['audio']['sampleRate']} Hz" if t.get("audio") else ", no audio"))
        if rep.data.get("audio"):
            au = rep.data["audio"]
            print(f"  audio: {au.get('lufs')} LUFS, {au.get('truePeak')} dBTP, peak {au.get('samplePeakDbfs')} dBFS")
        for lvl in ("error", "warning", "info"):
            for f in rep.findings:
                if f["level"] == lvl:
                    where = f" @ {f['time']}s (f{f['frame']})" if "frame" in f else (f" @ {f['time']}s" if "time" in f else "")
                    print(f"  {lvl.upper():<7} [{f['check']}] {f['message']}{where}")
        print(f"  => {rep.count('error')} error(s), {rep.count('warning')} warning(s); report {rp}")
        if rep.data.get("contactSheet"):
            print(f"  contact sheet: {rep.data['contactSheet']}")
    return 1 if rep.count("error") else 0


if __name__ == "__main__":
    sys.exit(main())
