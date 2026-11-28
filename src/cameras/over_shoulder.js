/* over_shoulder: from just behind one actor (who:), past their shoulder, toward another actor or a place (at:). */
PM.define('camera', 'over_shoulder', {
  thirds: true,   // conversation thirds (edit option thirds: true) compose this shot on a third (src/edit.js; docs/gaps.md M11)
  doc: 'past the shoulder of one actor (who:) toward another actor or a place (at:); side: 1 or -1',
  params: { who: null, at: null, side: 1, yaw: null, turn: 0, pitch: 12, distance: null, lift: 0, smooth: .5, avoid: true },
  types: { who: 'actor', at: 'place', side: 'number', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  frames: [.6, 1.02],                                   // the part of the subject this shot must keep in frame (0 feet, 1 head)
  needs: ['who', 'at'],
  kind: 'ots',
  keys(cfg, W){
    const who = PM.film.subject(cfg), A = W.actors[who], toActor = W.actors[cfg.at];
    const far = tt => toActor ? W.pos(cfg.at, tt, .78) : W.focus(cfg.at, tt);
    return PM.film.avoid(W, t => {
      const p = W.smoothBy('pos|' + who + '|0.8', tt => W.pos(who, tt, .8), t, cfg.smooth), q = W.smooth(far, t, cfg.smooth), d = Math.hypot(q[0] - p[0], q[1] - p[1]);
      const yaw = cfg.yaw != null ? cfg.yaw : Math.atan2(p[1] - q[1], p[0] - q[0]) / PM.film.DEG + 20 * (cfg.side || 1) + (cfg.turn || 0);
      return { yaw, pitch: PM.film.camPitch(cfg, 12), c: add3([0, 1, 2].map(i => p[i] + (q[i] - p[i]) * .62), [0, 0, cfg.lift || 0]),
               e: cfg.distance || Math.max(d * .48 + .32 * A.H, .75 * A.H) };
    }, t => [toActor ? W.pos(cfg.at, t, .85) : W.focus(cfg.at, t)], A.H * .12, cfg);   // the far one must be seen (the near shoulder may cover)
  },
});
