/* crane: rises from near the ground up and back over one actor (who:) between from: and to: seconds. */
PM.define('camera', 'crane', {
  doc: 'rises from low and close to high and wide over one actor (who:) between from: and to: seconds',
  params: { who: null, from: 0, to: null, low: 6, high: 55, start: 1.3, end: 3.2, yaw: null, turn: 60, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', from: 'number', to: 'number', low: 'number', high: 'number', start: 'number', end: 'number', yaw: 'number', turn: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'rise',
  keys(cfg, W){
    const H = W.actors[PM.film.subject(cfg)].H, K = t => ease(seg(t, cfg.from, cfg.to == null ? W.duration : cfg.to));
    return PM.film.onActor(cfg, W, { k: .5, e: 1, turn: 60, pitch: 10, smooth: .8, hw: 2,
      eOf: t => H * PM.film.lerp(cfg.start, cfg.end, K(t)), pitchOf: t => PM.film.lerp(cfg.low, cfg.high, K(t)) });
  },
});
