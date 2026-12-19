/*
 * motion.js — deterministic seek(t) runtime for HTML / Canvas films.
 *
 * A film is a PURE function of time: `render(t)` draws the frame at t seconds, with no
 * timers, no Date, no Math.random, no CSS animations. That is what lets
 * tools/html_render.mjs capture any instant (subframes for motion blur, single frames,
 * probes) and get the same pixels every time.
 *
 *   <div id="stage"></div>
 *   <script src="/__toolkit/html-engine/motion.js"></script>
 *   <script>
 *     const M = Motion;
 *     M.film({
 *       width: 1080, height: 1920, fps: 30, duration: 5,
 *       cuts: [2.0],                      // hard cuts: subframes never straddle them
 *       audio: 'audio/mix.wav',           // preview playback + default mux for the renderer
 *       beats: { bpm: 120, offset: 0 },   // or a tools/beat_map.py JSON object
 *       async setup(stage) { ... },       // load images/fonts once
 *       render(t, stage) { ... },         // draw the frame at t (seconds)
 *     });
 *   </script>
 *
 * Open the film through `node tools/html_render.mjs serve film.html` for a live preview
 * (Space play/pause, <- -> frame step, Shift+<- -> 1 s, Home, ?t=2.5 to start there).
 * The renderer sets `?render=1`, which hides the HUD and stops the wall clock.
 *
 * Motion tokens (easing beziers, spring presets) are injected by the renderer's server
 * from lib/motion/tokens.json, the same file Remotion reads, so both engines move alike.
 *
 * Adapted from claude-motion-design (core.js / film engines, SKILL.md §9 determinism)
 * and claude-remotion-skill (motion rules, theme tokens). MIT, see
 * docs/unified/SOURCE_ATTRIBUTION.md.
 */
(function (root) {
  'use strict';

  // Replaced by the renderer's server with lib/motion/tokens.json.
  const TOKENS = /*__MOTION_TOKENS__*/ null;

  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
  const lerp = (a, b, t) => a + (b - a) * t;
  const invLerp = (a, b, v) => (b === a ? (v >= b ? 1 : 0) : clamp((v - a) / (b - a)));

  // ---- easing ------------------------------------------------------------
  function cubicBezier(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
    const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const sx = (t) => ((ax * t + bx) * t + cx) * t;
    const sy = (t) => ((ay * t + by) * t + cy) * t;
    const dx = (t) => (3 * ax * t + 2 * bx) * t + cx;
    const solve = (x) => {
      let t = x;
      for (let i = 0; i < 8; i++) {
        const err = sx(t) - x;
        if (Math.abs(err) < 1e-7) return t;
        const d = dx(t);
        if (Math.abs(d) < 1e-6) break;
        t -= err / d;
      }
      let lo = 0, hi = 1;
      t = x;
      for (let i = 0; i < 40; i++) {
        const v = sx(t);
        if (Math.abs(v - x) < 1e-7) return t;
        if (v < x) lo = t; else hi = t;
        t = (lo + hi) / 2;
      }
      return t;
    };
    return (t) => (t <= 0 ? 0 : t >= 1 ? 1 : sy(solve(t)));
  }

  const BEZ = (TOKENS && TOKENS.easing) || {
    out: [0.16, 1, 0.3, 1], inOut: [0.83, 0, 0.17, 1], in: [0.7, 0, 0.84, 0],
    soft: [0.25, 0.1, 0.25, 1], standard: [0.65, 0, 0.35, 1], loopIn: [0.6, 0, 0.2, 1], loopOut: [0.2, 0.8, 0.2, 1],
  };
  const tok = (n) => cubicBezier(...BEZ[n]);
  const c1 = 1.70158, c3 = c1 + 1;
  const ease = {
    /** Only for constant-velocity motion: marquees, gears, timers. */
    linear: (t) => t,
    // token curves (tokens.json): entrances decelerate, exits accelerate, moves ease both ends
    entrance: tok('out'), move: tok('inOut'), exit: tok('in'), soft: tok('soft'), standard: tok('standard'),
    loopIn: tok('loopIn'), loopOut: tok('loopOut'),
    // classic set (character animation, keyframes)
    inOut: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    in: (t) => t * t * t,
    out: (t) => 1 - Math.pow(1 - t, 3),
    outQuint: (t) => 1 - Math.pow(1 - t, 5),
    outExpo: (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t)),
    inOutSine: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
    outBack: (t) => 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2),
    inBack: (t) => c3 * t * t * t - c1 * t * t,
    hold: (t) => (t >= 1 ? 1 : 0),
    smooth: (t) => t * t * t * (t * (t * 6 - 15) + 10),
  };
  const resolveEase = (e) => (typeof e === 'function' ? e : ease[e || 'move'] || ease.move);
  /** eased progress of t through [a, b] */
  const progress = (t, a, b, e = 'move') => resolveEase(e)(invLerp(a, b, t));

  // ---- springs (closed form, seconds) -------------------------------------
  const fromConfig = (c) => ({
    freq: Math.sqrt(c.stiffness / c.mass) / (2 * Math.PI),
    zeta: c.damping / (2 * Math.sqrt(c.stiffness * c.mass)),
  });
  const SPRING_CFG = (TOKENS && TOKENS.spring) || {
    snappy: { damping: 14, stiffness: 160, mass: 0.6 }, ui: { damping: 30, stiffness: 320, mass: 1 },
    smooth: { damping: 20, stiffness: 90, mass: 1 }, container: { damping: 26, stiffness: 170, mass: 1 },
    heavy: { damping: 24, stiffness: 120, mass: 1 }, settle: { damping: 15, stiffness: 120, mass: 0.9 },
    playful: { damping: 11, stiffness: 170, mass: 0.7 },
  };
  const SPRING = {};
  for (const k of Object.keys(SPRING_CFG)) if (k[0] !== '$') SPRING[k] = fromConfig(SPRING_CFG[k]);

  /** Exact step response 0 -> 1 after t seconds. p: preset name or {freq, zeta}. */
  function spring(t, p = 'smooth') {
    if (t <= 0) return 0;
    const { freq, zeta } = typeof p === 'string' ? SPRING[p] : p;
    const w0 = 2 * Math.PI * freq;
    if (zeta < 1 - 1e-6) {
      const wd = w0 * Math.sqrt(1 - zeta * zeta);
      return 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + ((zeta * w0) / wd) * Math.sin(wd * t));
    }
    if (zeta <= 1 + 1e-6) return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
    const s = Math.sqrt(zeta * zeta - 1), r1 = -w0 * (zeta - s), r2 = -w0 * (zeta + s);
    return 1 + (r2 * Math.exp(r1 * t) - r1 * Math.exp(r2 * t)) / (r1 - r2);
  }
  /** One value, many targets: continuous in position AND velocity when redirected. */
  function springTrack(t, initial, changes, p = 'container') {
    let v = initial, prev = initial;
    for (const [t0, target] of changes) { v += (target - prev) * spring(t - t0, p); prev = target; }
    return v;
  }

  // ---- keyframes / camera -------------------------------------------------
  /** keys: [[t, value, ease?], ...] — ease applies to the segment ENDING at that key. */
  function track(t, keys) {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 1; i < keys.length; i++) {
      const [t1, v1, e] = keys[i];
      if (t < t1) {
        const [t0, v0] = keys[i - 1];
        return lerp(v0, v1, resolveEase(e)(clamp((t - t0) / (t1 - t0))));
      }
    }
    return keys[keys.length - 1][1];
  }
  /** keys: [{t, zoom, x, y, ease?}] — zoom eased in LOG space (constant perceived speed). */
  function camera(t, keys) {
    if (t <= keys[0].t) return { zoom: keys[0].zoom, x: keys[0].x, y: keys[0].y };
    for (let i = 1; i < keys.length; i++) {
      const b = keys[i];
      if (t < b.t) {
        const a = keys[i - 1], k = resolveEase(b.ease || 'move')(clamp((t - a.t) / (b.t - a.t)));
        return { zoom: Math.exp(lerp(Math.log(a.zoom), Math.log(b.zoom), k)), x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k) };
      }
    }
    const z = keys[keys.length - 1];
    return { zoom: z.zoom, x: z.x, y: z.y };
  }
  /**
   * Decaying punch on each hit time (beat punches): amount per hit, decay seconds to ~37%.
   * `attack` seconds (default 0.05) ramp each hit in on an ease-out: a zero-length attack
   * jumps the whole picture in one frame, which reads as a glitch rather than a hit.
   */
  function punch(t, hits, amount, decay = 0.2, attack = 0.05) {
    let v = 0;
    for (const h of hits) {
      const x = t - h;
      if (x < 0) continue;
      if (attack > 0 && x < attack) { const u = x / attack; v += amount * (1 - (1 - u) * (1 - u)); }
      else v += amount * Math.exp(-(x - attack) / decay);
    }
    return v;
  }
  /** Entrance progress for item i of a staggered group (token spring, starts at start + i*step). */
  const stagger = (t, i, start = 0, step = 0.14, p = 'container') => spring(t - start - i * step, p);

  // ---- randomness (seeded only) --------------------------------------------
  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const hash = (n, seed = 1) => { const x = Math.sin(n * 127.1 + seed * 311.7) * 43758.5453; return x - Math.floor(x); };
  function noise1(x, seed = 1) {
    const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
    return lerp(hash(i, seed), hash(i + 1, seed), u) * 2 - 1;
  }

  // ---- beats ----------------------------------------------------------------
  /** {bpm, offset?, beatsPerBar?} or a tools/beat_map.py JSON (shifted to film time). */
  function beatGrid(src) {
    let bpm = src.bpm, offset = src.offset || 0, beats = null, drop = null;
    const bpb = src.beatsPerBar || 4;
    if (Array.isArray(src.beats)) {
      const a = src.alignment || {};
      const shift = (a.songStart || 0) - (a.musicDelay || 0);
      beats = src.beats.map((b) => b - shift);
      const period = src.beatPeriod || 60 / bpm;
      const first = beats.find((b) => b >= 0);
      offset = first === undefined ? 0 : first - Math.round(first / period) * period;
      drop = src.drop ? src.drop.time - shift : null;
    }
    const period = 60 / bpm;
    const beatTime = (n) => offset + n * period;
    const nearest = (t) => Math.round((t - offset) / period);
    return {
      bpm, period, beatsPerBar: bpb, offset, beats, drop,
      beatTime,
      barTime: (n) => beatTime(n * bpb),
      nearest,
      /** snap t to the nearest beat if within tolerance (reveals <= 0.15 s, small entrances <= 0.10 s) */
      snap: (t, tol = 0.15) => { const b = beatTime(nearest(t)); return Math.abs(b - t) <= tol ? b : t; },
      phase: (t) => { const x = (t - offset) / period; return x - Math.floor(x); },
      beatsIn: (t0, t1) => { const out = []; for (let n = Math.ceil((t0 - offset) / period); beatTime(n) < t1; n++) out.push(beatTime(n)); return out; },
      /** 1 just after each beat (ease-out attack, seconds), decaying (seconds); for pulses locked to the music */
      pulse: (t, decay = 0.12, attack = 0.04) => {
        const x = (t - offset) / period;
        if (x < 0) return 0;
        const ph = (x - Math.floor(x)) * period;
        return ph < attack ? 1 - (1 - ph / attack) ** 2 : Math.exp(-(ph - attack) / decay);
      },
    };
  }

  // ---- text -----------------------------------------------------------------
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  /**
   * Word-by-word reveal as HTML. mode: 'rise' (fade + rise + blur), 'mask' (slides up out
   * of a clip box, the premium headline reveal) or 'blur'. t is seconds since the reveal began.
   */
  function words(text, t, opt = {}) {
    const { stagger: st = 0.1, dur = 0.65, rise = 30, blur = 8, mode = 'rise', hero = [], heroStyle = '', gap = '0.26em' } = opt;
    return String(text).split(/\s+/).filter(Boolean).map((w, i) => {
      const k = ease.entrance(clamp((t - i * st) / dur));
      const style = hero.includes(i) ? heroStyle : '';
      if (mode === 'mask') {
        return `<span style="display:inline-block;overflow:hidden;vertical-align:top;padding-bottom:0.08em;margin-right:${gap}"><span style="display:inline-block;transform:translateY(${((1 - k) * 110).toFixed(2)}%);${style}">${esc(w)}</span></span>`;
      }
      const y = mode === 'blur' ? 0 : (1 - k) * rise;
      return `<span style="display:inline-block;margin-right:${gap};opacity:${k.toFixed(4)};transform:translateY(${y.toFixed(2)}px);filter:blur(${((1 - k) * blur).toFixed(2)}px);${style}">${esc(w)}</span>`;
    }).join('');
  }

  // ---- transitions ------------------------------------------------------------
  /** Radius (px) of a colour flood growing from (x, y) to cover a w x h frame, k in 0..1. */
  const floodRadius = (k, x, y, w, h) => ease.move(clamp(k)) * Math.hypot(Math.max(x, w - x), Math.max(y, h - y)) * 1.05;

  // ---- optional assets ----------------------------------------------------------
  /**
   * Fetch a JSON file that may not exist yet (brand.json, beatmap.json): resolves to
   * null when it is missing. The renderer's server answers `?optional` misses with 204,
   * so an absent optional file is not reported as a page error.
   */
  async function optional(url) {
    try {
      const r = await fetch(url + (url.includes('?') ? '&' : '?') + 'optional=1', { cache: 'no-store' });
      if (r.status !== 200) return null;
      return await r.json();
    } catch (e) {
      return null;
    }
  }

  // ---- film registry / seek ---------------------------------------------------
  const params = new URLSearchParams((root.location && root.location.search) || '');
  const RENDER = params.has('render');
  let FILM = null;
  let stage = null;
  let lastT = 0;

  function film(def) {
    if (FILM) throw new Error('Motion.film() called twice');
    const d = Object.assign({ width: 1080, height: 1920, fps: 30, duration: 5, cuts: [], stage: '#stage', background: '#000' }, def);
    FILM = d;
    const beats = d.beats ? beatGrid(d.beats) : null;
    root.FILM = {
      width: d.width, height: d.height, fps: d.fps, duration: d.duration, cuts: d.cuts.slice().sort((a, b) => a - b),
      audio: d.audio || null, webgl: !!d.webgl, title: d.title || (root.document && document.title) || 'film',
      holds: d.holds || [], flashes: d.flashes || [], hits: d.hits || [], loop: !!d.loop, poster: d.poster || 0,
    };
    root.BEATS = beats;
    const boot = async () => {
      stage = typeof d.stage === 'string' ? document.querySelector(d.stage) : d.stage;
      if (!stage) throw new Error(`stage ${d.stage} not found`);
      Object.assign(stage.style, { position: 'relative', width: d.width + 'px', height: d.height + 'px', overflow: 'hidden', background: d.background });
      if (RENDER) {
        Object.assign(document.documentElement.style, { margin: 0, padding: 0, overflow: 'hidden', background: d.background });
        Object.assign(document.body.style, { margin: 0, padding: 0, overflow: 'hidden' });
      }
      if (d.setup) await d.setup(stage, { beats });
      if (document.fonts && document.fonts.ready) await document.fonts.ready;
      await Promise.all(Array.from(document.images).map((im) => (im.decode ? im.decode().catch(() => {}) : null)));
      root.seek = (t) => {
        const tt = clamp(+t, 0, d.duration - 1e-6);
        lastT = tt;
        return d.render(tt, stage, { beats, fps: d.fps, frame: Math.floor(tt * d.fps + 1e-6) });
      };
      const t0 = params.has('t') ? +params.get('t') : 0;
      await root.seek(t0);
      root.ready = true;
      if (!RENDER) preview(d, t0);
    };
    if (root.document && document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => boot().catch(fail));
    else boot().catch(fail);
  }
  function fail(e) {
    root.READY_ERROR = String((e && e.stack) || e);
    console.error(e);
  }

  // ---- live preview (not used by the renderer) -------------------------------
  function preview(d, t0) {
    let playing = false, start = 0, from = t0, raf = 0;
    const audio = d.audio ? new Audio(d.audio) : null;
    const hud = document.createElement('div');
    Object.assign(hud.style, { position: 'fixed', left: '8px', bottom: '8px', font: '12px/1.4 ui-monospace,monospace', color: '#fff', background: 'rgba(0,0,0,.6)', padding: '4px 8px', borderRadius: '4px', zIndex: 99999 });
    document.body.appendChild(hud);
    const show = (t) => {
      const f = Math.floor(t * d.fps + 1e-6);
      const b = root.BEATS ? `  beat ${root.BEATS.nearest(t)}` : '';
      hud.textContent = `${t.toFixed(3)}s  f${f}/${Math.round(d.duration * d.fps)}${b}  ${playing ? '>' : '||'}  [space, <- ->, shift, home]`;
    };
    const go = (t) => { from = clamp(t, 0, d.duration - 1e-6); root.seek(from); show(from); if (audio) audio.currentTime = from; };
    const tick = (now) => {
      const t = from + (now - start) / 1000;
      if (t >= d.duration) { playing = false; go(0); if (audio) audio.pause(); return; }
      root.seek(t); show(t); raf = requestAnimationFrame(tick);
    };
    const toggle = () => {
      playing = !playing;
      if (playing) { start = performance.now(); if (audio) { audio.currentTime = from; audio.play().catch(() => {}); } raf = requestAnimationFrame(tick); }
      else { cancelAnimationFrame(raf); from = lastT; if (audio) audio.pause(); show(from); }
    };
    addEventListener('keydown', (e) => {
      if (e.code === 'Space') { e.preventDefault(); toggle(); }
      else if (e.code === 'ArrowRight' || e.code === 'ArrowLeft') {
        if (playing) toggle();
        const step = e.shiftKey ? 1 : 1 / d.fps;
        go(lastT + (e.code === 'ArrowRight' ? step : -step));
      } else if (e.code === 'Home') { if (playing) toggle(); go(0); }
    });
    show(t0);
  }

  root.Motion = {
    TOKENS, RENDER, clamp, lerp, invLerp, cubicBezier, ease, progress,
    SPRING, fromConfig, spring, springTrack, track, camera, punch, stagger,
    mulberry32, hash, noise1, beatGrid, words, esc, floodRadius, optional, film,
  };
})(typeof window !== 'undefined' ? window : globalThis);
