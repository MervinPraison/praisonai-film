/* dolly_in: moves in on one actor (who:) from a wide framing to a close one between from: and to: (seconds); size: (MCU, CU, ...)
   names the framing it ends on. */
PM.define('camera', 'dolly_in', {
  doc: 'moves in on one actor (who:) from wide to close between from: and to: seconds (default: the whole film)',
  params: { who: null, size: null, from: 0, to: null, start: 3.2, end: 1, yaw: null, turn: 40, pitch: 18, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', size: 'size', from: 'number', to: 'number', start: 'number', end: 'number', yaw: 'number', turn: 'number', pitch: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'push',
  keys(cfg, W){
    const H = W.actors[PM.film.subject(cfg)].H, end = cfg.size != null ? PM.film.size(cfg.size).e : cfg.end, K = t => ease(seg(t, cfg.from, cfg.to == null ? W.duration : cfg.to));
    const base = PM.film.onActor(cfg, W, { k: .6, e: 1, turn: 40, pitch: 18, smooth: .8, hw: 1.6, eOf: t => H * PM.film.lerp(cfg.start, end, K(t)) });
    return t => { const r = base(t); r.c[2] += H * .2 * K(t); return r; };
  },
});
