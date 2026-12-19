#!/usr/bin/env node
/**
 * html_render.mjs — render an HTML/Canvas seek(t) film to MP4 with Playwright + ffmpeg.
 *
 *   node tools/html_render.mjs info   film.html                 # FILM metadata, page errors
 *   node tools/html_render.mjs serve  film.html [--port 8780]   # live preview server
 *   node tools/html_render.mjs probe  film.html --at 0.5 1.8 3  # stills + contact sheet
 *   node tools/html_render.mjs beats  film.html                 # one still per beat (needs beats)
 *   node tools/html_render.mjs frames film.html --from 0 --to 1 # PNG frames (frame-accurate)
 *   node tools/html_render.mjs draft  film.html                 # 1 capture/frame, half size, fast
 *   node tools/html_render.mjs render film.html --audio audio/mix.wav   # final: motion blur, BT.709
 *
 * The film calls Motion.film({...}) from lib/html-engine/motion.js (served at
 * /__toolkit/html-engine/motion.js by this tool) and exposes window.seek(t). Every
 * capture seeks, waits two animation frames, and screenshots the stage, so the
 * output is a pure function of time: no wall clock, no dropped frames.
 *
 * Final renders: `--subframes N` captures per frame across a `--shutter` fraction of the
 * frame interval (0.5 = 180 degrees) and blends them (ffmpeg tmix) = real motion blur.
 * Subframes never straddle a hard cut (FILM.cuts / --cuts). Adaptive: when the first and
 * last subframe are pixel-identical the frame is static and the rest are skipped.
 * Output is H.264 yuv420p, BT.709, TV range, +faststart; never overwrites (adds .v2, .v3 ...)
 * unless --overwrite. A manifest (<out>.render.json) records settings, timings and errors.
 *
 * Options: --out PATH --fps N --subframes N --shutter F --cuts 1.2,3.4 --workers N
 *          --scale F (draft, default 0.5) --crf N --preset NAME --image jpeg|png --quality N
 *          --audio FILE|none --webgl --keep --overwrite --allow-page-errors --timeout MS
 *
 * Adapted from claude-motion-design (render_template.py, cpl-reel render.mjs,
 * SKILL.md §9c determinism). MIT, see docs/unified/SOURCE_ATTRIBUTION.md.
 */
import { createRequire } from 'node:module';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const LIB = path.join(ROOT, 'lib');
const TOKENS_FILE = path.join(LIB, 'motion', 'tokens.json');

// ---------------------------------------------------------------- args
function parseArgs(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { out._.push(a); continue; }
    const key = a.slice(2);
    if (key === 'at') { // variadic
      out.at = [];
      while (i + 1 < argv.length && !argv[i + 1].startsWith('--')) out.at.push(Number(argv[++i]));
      continue;
    }
    if (i + 1 < argv.length && !argv[i + 1].startsWith('--')) out[key] = argv[++i];
    else out[key] = true;
  }
  return out;
}

const USAGE = fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('*/')[0].replace(/^#!.*\n\/\*\*?/, '').replace(/^ \* ?/gm, '');

// ---------------------------------------------------------------- playwright
function loadPlaywright() {
  const bases = [path.join(ROOT, 'playwright', 'package.json'), path.join(ROOT, 'package.json'), import.meta.url];
  for (const b of bases) {
    try { return createRequire(b)('playwright'); } catch { /* next */ }
  }
  try {
    const g = execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim();
    return createRequire(path.join(g, 'noop.js'))('playwright');
  } catch { /* fallthrough */ }
  throw new Error('playwright not found: run `cd playwright && npm install && npx playwright install chromium`');
}

// Deterministic Chromium (claude-motion-design §9c): every compositor stage before draw,
// no threaded animation, no checker-imaging, fixed font hinting, sRGB colour profile.
const BASE_ARGS = [
  '--run-all-compositor-stages-before-draw',
  '--disable-threaded-animation',
  '--disable-threaded-scrolling',
  '--disable-checker-imaging',
  '--disable-image-animation-resync',
  '--font-render-hinting=none',
  '--force-color-profile=srgb',
  '--hide-scrollbars',
  '--mute-audio',
  '--autoplay-policy=no-user-gesture-required',
];
// Headless WebGL renders black without a software GL.
const WEBGL_ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];

// ---------------------------------------------------------------- static server
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif', '.woff': 'font/woff',
  '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf', '.mp3': 'audio/mpeg', '.wav': 'audio/wav',
  '.m4a': 'audio/mp4', '.mp4': 'video/mp4', '.webm': 'video/webm',
};

function startServer(filmDir, port = 0) {
  const tokens = fs.readFileSync(TOKENS_FILE, 'utf8');
  const server = http.createServer((req, res) => {
    try {
      const url = new URL(req.url, 'http://x');
      let p = decodeURIComponent(url.pathname);
      let base = filmDir;
      if (p.startsWith('/__toolkit/')) { base = LIB; p = p.slice('/__toolkit'.length); }
      const file = path.normalize(path.join(base, p));
      if (!file.startsWith(base)) { res.writeHead(403).end(); return; }
      let target = file;
      if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target = path.join(target, 'index.html');
      // `?optional` (Motion.optional): a missing optional file is 204, not a 404 page error
      if (!fs.existsSync(target)) { res.writeHead(url.searchParams.has('optional') ? 204 : 404).end(); return; }
      let body = fs.readFileSync(target);
      if (base === LIB && p === '/html-engine/motion.js') {
        body = Buffer.from(body.toString('utf8').replace('/*__MOTION_TOKENS__*/ null', tokens.trim()));
      }
      res.writeHead(200, { 'content-type': MIME[path.extname(target).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-store' });
      res.end(body);
    } catch (e) {
      res.writeHead(500).end(String(e));
    }
  });
  return new Promise((resolve) => server.listen(port, '127.0.0.1', () => resolve(server)));
}

// ---------------------------------------------------------------- page
const FREEZE_CSS = '*,*::before,*::after{transition:none!important;animation-play-state:paused!important;caret-color:transparent!important}';

async function openFilm(browser, url, film, opts) {
  const ctx = await browser.newContext({
    viewport: { width: film ? film.width : 1080, height: film ? film.height : 1920 },
    deviceScaleFactor: 1,
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) errors.push(`console.${m.type()}: ${m.text()}`); });
  page.on('requestfailed', (r) => errors.push(`request failed: ${r.url()} (${r.failure() && r.failure().errorText})`));
  page.on('response', (r) => { if (r.status() >= 400) errors.push(`HTTP ${r.status()}: ${r.url()}`); });
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction('window.ready === true || !!window.READY_ERROR', null, { timeout: opts.timeout });
  const readyErr = await page.evaluate('window.READY_ERROR || null');
  if (readyErr) throw new Error(`film failed to start: ${readyErr}`);
  await page.addStyleTag({ content: FREEZE_CSS });
  const cssAnimations = await page.evaluate('document.getAnimations().length');
  await page.evaluate('document.getAnimations().forEach(a => a.pause())');
  const meta = await page.evaluate('window.FILM || null');
  if (!meta) throw new Error('window.FILM missing: the film must call Motion.film({...})');
  return { ctx, page, errors, meta, cssAnimations };
}

async function capture(page, t, size, image, quality) {
  await page.evaluate(async (tt) => {
    await window.seek(tt);
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  }, t);
  return page.screenshot({
    type: image, ...(image === 'jpeg' ? { quality } : {}),
    clip: { x: 0, y: 0, width: size.width, height: size.height },
  });
}

// ---------------------------------------------------------------- helpers
function ff(args) {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-v', 'error', '-y', ...args], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`ffmpeg failed: ${(r.stderr || '').slice(-800)}`);
}
function probeFrames(file) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=nb_frames,width,height,r_frame_rate,pix_fmt,color_space,color_range', '-of', 'json', file], { encoding: 'utf8' });
  try { return JSON.parse(r.stdout).streams[0]; } catch { return null; }
}
function versioned(file, overwrite) {
  if (overwrite || !fs.existsSync(file)) return file;
  const ext = path.extname(file), stem = file.slice(0, -ext.length).replace(/\.v\d+$/, '');
  for (let v = 2; ; v++) {
    const f = `${stem}.v${v}${ext}`;
    if (!fs.existsSync(f)) return f;
  }
}
function gitCommit() {
  try { return execFileSync('git', ['-C', ROOT, 'rev-parse', '--short', 'HEAD'], { encoding: 'utf8' }).trim(); } catch { return null; }
}
const pad = (n, w = 6) => String(n).padStart(w, '0');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function subOffsets(sub, shutter, fps) {
  return Array.from({ length: sub }, (_, j) => (sub === 1 ? 0 : (j - (sub - 1) / 2) * shutter / (fps * sub)));
}
/** keep a subframe on the same side of every hard cut as its frame centre */
function protectCuts(t, centre, cuts) {
  for (const c of cuts) if ((t < c) !== (centre < c)) t = centre >= c ? c : c - 1e-4;
  return t;
}
function contactSheet(files, out, cols = 4, width = 360) {
  const rows = Math.ceil(files.length / cols);
  const list = path.join(path.dirname(out), '.sheet_inputs.txt');
  // tile needs a single input stream: concat the stills as an image sequence
  const tmp = fs.mkdtempSync(path.join(path.dirname(out), '.sheet-'));
  files.forEach((f, i) => fs.copyFileSync(f, path.join(tmp, `${pad(i, 4)}.png`)));
  ff(['-i', path.join(tmp, '%04d.png'), '-vf', `scale=${width}:-1,tile=${cols}x${rows}:padding=6:color=white`, '-frames:v', '1', out]);
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.rmSync(list, { force: true });
}

// ---------------------------------------------------------------- session
async function session(filmPath, opts, fn) {
  const film = path.resolve(filmPath);
  if (!fs.existsSync(film)) throw new Error(`${filmPath} not found`);
  const server = await startServer(path.dirname(film));
  const url = `http://127.0.0.1:${server.address().port}/${encodeURIComponent(path.basename(film))}?render=1`;
  const { chromium } = loadPlaywright();
  let browser = await chromium.launch({ args: [...BASE_ARGS, ...(opts.webgl ? WEBGL_ARGS : [])] });
  try {
    let first = await openFilm(browser, url, null, opts);
    if (first.meta.webgl && !opts.webgl) { // relaunch with software GL
      await browser.close();
      opts.webgl = true;
      browser = await chromium.launch({ args: [...BASE_ARGS, ...WEBGL_ARGS] });
      first = await openFilm(browser, url, null, opts);
    }
    await first.page.setViewportSize({ width: first.meta.width, height: first.meta.height });
    return await fn({ browser, url, film, first, meta: first.meta, version: browser.version() });
  } finally {
    await browser.close();
    server.close();
  }
}

// ---------------------------------------------------------------- frame renderer (shared by draft/render/frames)
async function renderFrames(s, opts, job) {
  const { meta } = s;
  const fps = job.fps;
  const sub = job.subframes;
  const offs = subOffsets(sub, job.shutter, fps);
  const cuts = job.cuts;
  const T = meta.duration;
  const size = { width: meta.width, height: meta.height };
  const frames = [];
  for (let i = job.from; i < job.to; i++) frames.push(i);
  const workers = Math.max(1, Math.min(job.workers, frames.length));
  const pages = [s.first];
  for (let w = 1; w < workers; w++) pages.push(await openFilm(s.browser, s.url, meta, opts));
  let next = 0, captures = 0, staticFrames = 0, done = 0;
  const t0 = Date.now();
  const ext = job.image === 'png' ? 'png' : 'jpg';
  const runWorker = async (p) => {
    while (next < frames.length) {
      const i = frames[next++];
      const centre = i / fps;
      const times = offs.map((o) => protectCuts(Math.min(T - 1e-3, Math.max(0, centre + o)), centre, cuts));
      const bufs = new Array(sub);
      bufs[0] = await capture(p.page, times[0], size, job.image, job.quality); captures++;
      if (sub > 1) {
        bufs[sub - 1] = await capture(p.page, times[sub - 1], size, job.image, job.quality); captures++;
        if (job.adaptive && Buffer.compare(bufs[0], bufs[sub - 1]) === 0) {
          staticFrames++;
          for (let j = 1; j < sub - 1; j++) bufs[j] = bufs[0];
        } else {
          for (let j = 1; j < sub - 1; j++) { bufs[j] = await capture(p.page, times[j], size, job.image, job.quality); captures++; }
        }
      }
      for (let j = 0; j < sub; j++) fs.writeFileSync(path.join(job.dir, `s_${pad((i - job.from) * sub + j)}.${ext}`), bufs[j]);
      done++;
      if (!opts.quiet && (done % Math.max(1, Math.round(fps)) === 0 || done === frames.length)) {
        const el = (Date.now() - t0) / 1000;
        process.stdout.write(`\r  ${done}/${frames.length} frames  ${(done / el).toFixed(1)} fps  ${el.toFixed(1)} s   `);
      }
    }
  };
  await Promise.all(pages.map(runWorker));
  if (!opts.quiet) process.stdout.write('\n');
  const errors = pages.flatMap((p) => p.errors);
  for (const p of pages.slice(1)) await p.ctx.close();
  return { captures, staticFrames, captureSeconds: (Date.now() - t0) / 1000, errors, ext, workers };
}

function audioCodec(file) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', file], { encoding: 'utf8' });
  return (r.stdout || '').trim();
}

function encode(job, meta, out, audio) {
  const sub = job.subframes;
  const fps = job.fps;
  const vf = [];
  if (sub > 1) vf.push(`tmix=frames=${sub}`, `select='eq(mod(n\\,${sub})\\,${sub - 1})'`, `setpts=N/${fps}/TB`);
  if (job.scale && job.scale !== 1) vf.push(`scale=trunc(iw*${job.scale}/2)*2:-2:flags=lanczos`);
  vf.push('scale=out_color_matrix=bt709:out_range=tv', 'format=yuv420p');
  const args = ['-framerate', String(fps * sub), '-i', path.join(job.dir, `s_%06d.${job.ext}`)];
  if (audio) args.push('-i', audio);
  args.push('-vf', vf.join(','), '-r', String(fps), '-map', '0:v:0');
  // An AAC mix (audio_mix.py's .m4a) is copied: a second AAC pass loses quality and lifts the
  // true peak over the master's ceiling; ffmpeg keeps its encoder-delay edit list, so it stays in sync.
  if (audio) args.push('-map', '1:a:0', ...(audioCodec(audio) === 'aac' ? ['-c:a', 'copy'] : ['-c:a', 'aac', '-b:a', '256k']),
    '-t', String((job.to - job.from) / fps));
  args.push('-c:v', 'libx264', '-crf', String(job.crf), '-preset', job.preset, '-pix_fmt', 'yuv420p',
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
    '-movflags', '+faststart', out);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  ff(args);
}

/**
 * Audio to mux: --audio FILE (must exist), --audio none, or the film's declared
 * FILM.audio. A declared track that does not exist yet (the mix comes later in the
 * pipeline) renders silent with a warning instead of failing the render.
 */
function resolveAudio(opts, meta, film, warnings) {
  if (opts.audio === 'none') return null;
  const explicit = typeof opts.audio === 'string';
  const a = explicit ? opts.audio : meta.audio;
  if (!a) return null;
  const p = path.isAbsolute(a) ? a : (explicit ? path.resolve(a) : path.join(path.dirname(film), a));
  if (fs.existsSync(p)) return p;
  if (explicit) throw new Error(`audio ${a} not found`);
  warnings.push(`film audio ${a} not found: rendered silent (mix it with tools/audio_mix.py, or pass --audio none)`);
  return null;
}

// ---------------------------------------------------------------- commands
async function cmdVideo(mode, filmPath, opts) {
  const T0 = Date.now();
  return session(filmPath, opts, async (s) => {
    const { meta, film } = s;
    const fps = Number(opts.fps || meta.fps);
    const draft = mode === 'draft';
    const job = {
      fps,
      subframes: draft ? 1 : Math.max(1, Number(opts.subframes || 6)),
      shutter: Number(opts.shutter ?? 0.5),
      cuts: [...(meta.cuts || []), ...String(opts.cuts || '').split(',').filter(Boolean).map(Number)].sort((a, b) => a - b),
      from: 0,
      to: Math.round(meta.duration * fps),
      workers: Number(opts.workers || Math.min(4, os.cpus().length)),
      image: opts.image || (draft ? 'jpeg' : 'jpeg'),
      quality: Number(opts.quality || (draft ? 85 : 95)),
      crf: Number(opts.crf || (draft ? 23 : 16)),
      preset: opts.preset || (draft ? 'veryfast' : 'slow'),
      scale: draft ? Number(opts.scale || 0.5) : Number(opts.scale || 1),
      adaptive: !opts['no-adaptive'],
    };
    const stem = path.basename(film, path.extname(film));
    const outDefault = path.join(path.dirname(film), 'out', `${stem}${draft ? '.draft' : ''}.mp4`);
    const out = versioned(path.resolve(opts.out || outDefault), !!opts.overwrite);
    fs.mkdirSync(path.dirname(out), { recursive: true });
    job.dir = fs.mkdtempSync(path.join(path.dirname(out), `.${path.basename(out)}.frames-`));
    const audioWarnings = [];
    const audio = resolveAudio(opts, meta, film, audioWarnings);
    for (const w of audioWarnings) console.log(`  warning: ${w}`);
    console.log(`${mode}: ${path.basename(film)} ${meta.width}x${meta.height} ${fps} fps ${meta.duration}s, ` +
      `${job.subframes} subframe(s)${job.subframes > 1 ? ` on a ${job.shutter * 360}deg shutter` : ''}, ${job.workers} worker(s)` +
      `${job.cuts.length ? `, cuts ${job.cuts.join(', ')}` : ''}`);
    const r = await renderFrames(s, opts, job);
    job.ext = r.ext;
    const tEnc = Date.now();
    encode(job, meta, out, audio);
    const encodeSeconds = (Date.now() - tEnc) / 1000;
    // poster = FILM.poster seconds (default frame 0: what autoplay grids and thumbnails
    // show before playback, so design that frame or point the poster at a better one)
    const poster = out.replace(/\.mp4$/, '.poster.png');
    if (!draft) fs.writeFileSync(poster, await capture(s.first.page, Number(meta.poster) || 0, meta, 'png'));
    if (!opts.keep) fs.rmSync(job.dir, { recursive: true, force: true });
    const info = probeFrames(out);
    const expected = job.to - job.from;
    const warnings = [...audioWarnings];
    if (!info || Number(info.nb_frames) !== expected) warnings.push(`frame count ${info && info.nb_frames} != expected ${expected}`);
    if (s.first.cssAnimations) warnings.push(`${s.first.cssAnimations} CSS animation(s) found and paused: drive all motion from seek(t)`);
    const manifest = {
      tool: 'tools/html_render.mjs', mode, film: path.relative(process.cwd(), film), title: meta.title,
      output: path.relative(process.cwd(), out), poster: draft ? null : path.relative(process.cwd(), poster),
      width: draft ? Math.round(meta.width * job.scale / 2) * 2 : meta.width,
      height: draft ? Math.round(meta.height * job.scale / 2) * 2 : meta.height,
      fps, duration: meta.duration, frames: expected, frameCountVerified: !!info && Number(info.nb_frames) === expected,
      subframes: job.subframes, shutter: job.shutter, adaptiveSubframes: job.adaptive, staticFrames: r.staticFrames,
      captures: r.captures, cuts: job.cuts, workers: r.workers, image: job.image, crf: job.crf, preset: job.preset,
      color: 'bt709 / tv range / yuv420p', audio: audio ? path.relative(process.cwd(), audio) : null,
      captureSeconds: +r.captureSeconds.toFixed(2), encodeSeconds: +encodeSeconds.toFixed(2),
      elapsedSeconds: +((Date.now() - T0) / 1000).toFixed(2),
      chromium: s.version, node: process.version, chromiumArgs: [...BASE_ARGS, ...(opts.webgl ? WEBGL_ARGS : [])],
      toolkitCommit: gitCommit(), pageErrors: r.errors, warnings,
      qaHints: { cuts: job.cuts, holds: meta.holds || [], flashes: meta.flashes || [], hits: meta.hits || [], loop: !!meta.loop },
    };
    fs.writeFileSync(out.replace(/\.mp4$/, '.render.json'), JSON.stringify(manifest, null, 1));
    console.log(`  -> ${manifest.output}  (${manifest.elapsedSeconds}s: capture ${manifest.captureSeconds}s, encode ${manifest.encodeSeconds}s; ` +
      `${r.captures} captures, ${r.staticFrames} static frames)`);
    for (const w of warnings) console.log(`  warning: ${w}`);
    if (r.errors.length) {
      console.log(`  PAGE ERRORS (${r.errors.length}):\n    ${[...new Set(r.errors)].slice(0, 8).join('\n    ')}`);
      if (!opts['allow-page-errors']) return 2;
    }
    return warnings.some((w) => w.startsWith('frame count')) ? 3 : 0;
  });
}

async function cmdStills(filmPath, opts, kind) {
  return session(filmPath, opts, async (s) => {
    const { meta, film } = s;
    let times = opts.at;
    if (kind === 'beats') {
      const beats = await s.first.page.evaluate(() => (window.BEATS ? window.BEATS.beatsIn(0, window.FILM.duration) : null));
      if (!beats) throw new Error('the film has no beats: pass beats to Motion.film({beats})');
      const off = Number(opts['beat-offset'] || 0);
      times = beats.map((b) => b + off).filter((t) => t >= 0 && t < meta.duration);
    }
    if (!times || !times.length) {
      const n = Number(opts.count || 8);
      times = Array.from({ length: n }, (_, i) => +(((i + 0.5) * meta.duration) / n).toFixed(3));
    }
    const stem = path.basename(film, path.extname(film));
    const dir = path.resolve(opts.out || path.join(path.dirname(film), 'out', kind === 'beats' ? `${stem}.beats` : `${stem}.probe`));
    fs.mkdirSync(dir, { recursive: true });
    const files = [];
    for (let i = 0; i < times.length; i++) {
      const f = path.join(dir, `p_${pad(i, 2)}_${times[i].toFixed(3)}s.png`);
      fs.writeFileSync(f, await capture(s.first.page, times[i], meta, 'png'));
      files.push(f);
    }
    const sheet = path.join(dir, 'sheet.png');
    contactSheet(files, sheet, Number(opts.cols || Math.min(4, files.length)), Number(opts['sheet-width'] || 300));
    fs.writeFileSync(path.join(dir, 'probe.json'), JSON.stringify({ times, files: files.map((f) => path.basename(f)), errors: s.first.errors }, null, 1));
    console.log(`${kind}: ${times.length} stills -> ${path.relative(process.cwd(), sheet)}`);
    console.log(`  times: ${times.map((t) => t.toFixed(3)).join(' ')}`);
    if (s.first.errors.length) { console.log(`  PAGE ERRORS:\n    ${s.first.errors.slice(0, 8).join('\n    ')}`); return 2; }
    return 0;
  });
}

async function cmdFrames(filmPath, opts) {
  return session(filmPath, opts, async (s) => {
    const { meta, film } = s;
    const fps = Number(opts.fps || meta.fps);
    const from = Math.round(Number(opts.from || 0) * fps);
    const to = Math.min(Math.round(meta.duration * fps), Math.round(Number(opts.to ?? meta.duration) * fps));
    const stem = path.basename(film, path.extname(film));
    const dir = path.resolve(opts.out || path.join(path.dirname(film), 'out', `${stem}.frames`));
    fs.mkdirSync(dir, { recursive: true });
    const sub = Math.max(1, Number(opts.subframes || 1));
    const job = { fps, subframes: sub, shutter: Number(opts.shutter ?? 0.5), cuts: meta.cuts || [], from, to,
      workers: Number(opts.workers || 2), image: 'png', quality: 100, adaptive: true, dir: fs.mkdtempSync(path.join(dir, '.sub-')) };
    const r = await renderFrames(s, opts, job);
    for (let i = from; i < to; i++) {
      const dst = path.join(dir, `f_${pad(i)}.png`);
      if (sub === 1) fs.renameSync(path.join(job.dir, `s_${pad(i - from)}.png`), dst);
      else ff(['-framerate', String(sub), '-start_number', String((i - from) * sub), '-i', path.join(job.dir, 's_%06d.png'),
        '-vf', `tmix=frames=${sub},select='eq(n\\,${sub - 1})'`, '-frames:v', '1', dst]);
    }
    fs.rmSync(job.dir, { recursive: true, force: true });
    console.log(`frames ${from}..${to - 1} -> ${path.relative(process.cwd(), dir)}`);
    return r.errors.length ? 2 : 0;
  });
}

async function cmdInfo(filmPath, opts) {
  return session(filmPath, opts, async (s) => {
    const beats = await s.first.page.evaluate(() => (window.BEATS ? { bpm: window.BEATS.bpm, offset: window.BEATS.offset, drop: window.BEATS.drop } : null));
    const out = { ...s.meta, beats, cssAnimations: s.first.cssAnimations, pageErrors: s.first.errors, chromium: s.version };
    console.log(JSON.stringify(out, null, 1));
    return s.first.errors.length ? 2 : 0;
  });
}

async function cmdServe(filmPath, opts) {
  const film = path.resolve(filmPath);
  const server = await startServer(path.dirname(film), Number(opts.port || 8780));
  console.log(`preview: http://127.0.0.1:${server.address().port}/${encodeURIComponent(path.basename(film))}`);
  console.log('  Space play/pause, <- -> frame, Shift 1 s, Home; ?t=2.5 starts there. Ctrl+C to stop.');
  await new Promise(() => {});
}

// ---------------------------------------------------------------- main
const args = parseArgs(process.argv.slice(2));
const [cmd, film] = args._;
if (!cmd || args.help || !film) {
  console.log(USAGE);
  process.exit(cmd && !args.help ? 1 : 0);
}
args.timeout = Number(args.timeout || 120000);
const run = {
  info: () => cmdInfo(film, args),
  serve: () => cmdServe(film, args),
  probe: () => cmdStills(film, args, 'probe'),
  beats: () => cmdStills(film, args, 'beats'),
  frames: () => cmdFrames(film, args),
  draft: () => cmdVideo('draft', film, args),
  render: () => cmdVideo('render', film, args),
}[cmd];
if (!run) { console.error(`unknown command ${cmd}\n${USAGE}`); process.exit(1); }
try {
  const code = await run();
  await sleep(0);
  process.exit(code || 0);
} catch (e) {
  console.error(`Error: ${e.message}`);
  process.exit(1);
}
