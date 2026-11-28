/* top: straight down on one actor (who:), or on the whole set with no who:. */
PM.define('camera', 'top', {
  doc: 'straight down on one actor (who:) or, with no who:, the whole set (a map of where everyone is)',
  params: { who: null, yaw: 45, turn: 0, pitch: 80, distance: null, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  kind: 'top',
  keys(cfg, W){
    if (!cfg.who){ const s = PM.film.setFrame(W); return [{ t: 0, yaw: cfg.yaw + (cfg.turn || 0), pitch: PM.film.camPitch(cfg, 80), c: s.c, e: cfg.distance || s.e * .85 }]; }
    return PM.film.onActor(cfg, W, { k: .3, e: 2.1, pitch: 80, worldYaw: true, smooth: .8 });
  },
});
