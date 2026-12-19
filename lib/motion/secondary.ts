/**
 * Secondary motion (follow-through, overlapping action) as pre-simulated
 * damped springs. Each helper simulates the whole timeline ONCE (lazily) and then
 * reads frames from a cache, so the result is deterministic and seekable in any
 * order — required because Remotion renders frames out of order in parallel.
 *
 * Adapted from claude-remotion-skill (kids-animation-pilot `animation/secondary.ts`),
 * generalised: total frames and fps are parameters instead of episode constants.
 */

export interface SimOptions {
  totalFrames: number;
  fps: number;
}

/**
 * Damped angle/offset that reacts to the ACCELERATION of a source signal
 * (a ponytail, an antenna, a dangling badge).
 */
export function makeSpringResponse(
  source: (f: number) => number,
  opts: SimOptions & { freq: number; damping: number; gain: number; max?: number },
) {
  let cache: Float64Array | null = null;
  return (f: number) => {
    if (!cache) {
      cache = new Float64Array(opts.totalFrames + 2);
      const w = (2 * Math.PI * opts.freq) / opts.fps;
      let x = 0;
      let v = 0;
      for (let i = 0; i < cache.length; i++) {
        const acc = source(i + 1) - 2 * source(i) + source(i - 1);
        for (let k = 0; k < 4; k++) {
          const a = -w * w * x - 2 * opts.damping * w * v - opts.gain * acc;
          v += a / 4;
          x += v / 4;
        }
        cache[i] = opts.max ? Math.max(-opts.max, Math.min(opts.max, x)) : x;
      }
    }
    const i = Math.max(0, Math.min(cache.length - 1, Math.round(f)));
    return cache[i];
  };
}

/** 2D spring follower: chases a moving target with lag and overshoot. */
export function makeFollower(
  target: (f: number) => { x: number; y: number },
  params: (f: number) => { freq: number; damping: number },
  start: { x: number; y: number },
  opts: SimOptions,
) {
  let xs: Float64Array | null = null;
  let ys: Float64Array | null = null;
  let vxs: Float64Array | null = null;
  return (f: number) => {
    if (!xs || !ys || !vxs) {
      const n = opts.totalFrames + 2;
      xs = new Float64Array(n);
      ys = new Float64Array(n);
      vxs = new Float64Array(n);
      let x = start.x;
      let y = start.y;
      let vx = 0;
      let vy = 0;
      for (let i = 0; i < n; i++) {
        const t = target(i);
        const { freq, damping } = params(i);
        const w = (2 * Math.PI * freq) / opts.fps;
        for (let k = 0; k < 4; k++) {
          vx += (-w * w * (x - t.x) - 2 * damping * w * vx) / 4;
          vy += (-w * w * (y - t.y) - 2 * damping * w * vy) / 4;
          x += vx / 4;
          y += vy / 4;
        }
        xs[i] = x;
        ys[i] = y;
        vxs[i] = vx;
      }
    }
    const i = Math.max(0, Math.min(xs.length - 1, Math.floor(f)));
    return { x: xs[i], y: ys[i], vx: vxs[i] };
  };
}
