/* two_shot: two actors (who: [a, b]) side by side in one frame, seen across the line between them. */
PM.define('camera', 'two_shot', {
  doc: 'two actors (who: [a, b]) in one frame, seen from one side of the line between them (side: 1 or -1)',
  params: { who: null, side: null, yaw: null, turn: 0, pitch: 14, distance: null, lift: 0, smooth: .6, avoid: true },
  types: { who: 'actors', side: 'number', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'two',
  keys(cfg, W){
    const [a, b] = [].concat(cfg.who);
    if (!b) throw new Error('two_shot needs two actors: who: [a, b]');
    const A = W.actors[a], B = W.actors[b];
    const side = cfg.side || (() => {                // the side both of them face more (fixed for the whole camera)
      const t = W.steps.filter(s => s.who === a || s.who === b).reduce((m, s) => Math.max(m, s.start), 0);
      const p = W.pose(a, t), q = W.pose(b, t), n = Math.atan2(q.y - p.y, q.x - p.x) + Math.PI / 2;
      const face = Math.cos(p.h - n) + Math.cos(q.h - n); return face >= 0 ? 1 : -1; })();
    return PM.film.avoid(W, t => {
      const c = W.smoothBy('two|' + a + '|' + b, tt => [0, 1, 2].map(i => (W.pos(a, tt, .62)[i] + W.pos(b, tt, .62)[i]) / 2), t, cfg.smooth);
      const p = W.pose(a, t), q = W.pose(b, t), d = Math.hypot(q.x - p.x, q.y - p.y);
      const yaw = cfg.yaw != null ? cfg.yaw : Math.atan2(q.y - p.y, q.x - p.x) / PM.film.DEG + 90 * side + (cfg.turn || 0);
      return { yaw, pitch: PM.film.camPitch(cfg, 14), c: add3(c, [0, 0, (cfg.lift || 0) + Math.max(p.jump || 0, q.jump || 0) * .5]), e: cfg.distance || Math.max(d * .75 + .5 * Math.max(A.H, B.H), 1.05 * Math.max(A.H, B.H)) };
    }, t => [a, b].filter(id => !W.pose(id, t).off).map(id => W.pos(id, t, .85)), Math.min(A.H, B.H) * .16, cfg);
  },
});
