/* wide: a wide shot that keeps one actor (who:) in the middle of a big piece of the set. */
PM.define('camera', 'wide', {
  doc: 'a wide shot around one actor (who:), most of the set in view; the angle stays put while they move',
  params: { who: null, size: null, yaw: 35, turn: 0, pitch: 28, distance: null, lift: 0, smooth: 1.2, avoid: true },
  types: { who: 'actor', size: 'size', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'wide',
  keys(cfg, W){ const a = W.actors[PM.film.subject(cfg)];
    return PM.film.onActor(Object.assign({}, cfg, { distance: cfg.distance || (cfg.size != null ? null : Math.min(PM.film.setFrame(W).e * .55, Math.max(2.6 * a.H, PM.film.setFrame(W).e * .4))) }), W, { k: .5, e: 3.4, pitch: 28, worldYaw: true, smooth: 1.2 }); },
});
