/* master: the whole set from one fixed, high three-quarter view (the establishing shot). */
PM.define('camera', 'master', {
  doc: 'the whole set, locked off, from a high three-quarter view (the establishing shot)',
  params: { yaw: 30, turn: 0, pitch: 32, distance: null, lift: 0 },
  types: { yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number' },
  kind: 'establish',
  keys(cfg, W){ const s = PM.film.setFrame(W);
    return [{ t: 0, yaw: cfg.yaw + (cfg.turn || 0), pitch: PM.film.camPitch(cfg, 32), c: add3(s.c, [0, 0, cfg.lift || 0]), e: cfg.distance || s.e }]; },
});
