/* orbit: circles one actor (who:) or the whole set at `rate` degrees a second. */
PM.define('camera', 'orbit', {
  doc: 'circles one actor (who:) or the whole set, rate: degrees a second',
  params: { who: null, yaw: 20, rate: 12, pitch: 24, distance: null, lift: 0, smooth: 1 },
  types: { who: 'actor', yaw: 'number', rate: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number' },
  kind: 'orbit',
  keys(cfg, W){
    const s = PM.film.setFrame(W), who = PM.film.subject(cfg);
    return t => ({ yaw: cfg.yaw + cfg.rate * t, pitch: PM.film.camPitch(cfg, 24),
      c: add3(who ? W.smoothBy('pos|' + who + '|0.5', tt => W.pos(who, tt, .5), t, cfg.smooth) : s.c, [0, 0, cfg.lift || 0]),
      e: cfg.distance || (who ? 2.1 * W.actors[who].H : s.e * .8) });
  },
});
