/* tracking: side on to one actor's travel (who:), moving with them like a camera on rails beside the path. */
PM.define('camera', 'tracking', {
  doc: 'side on to where one actor (who:) is going, moving with them like a camera on rails; side: 1 or -1',
  params: { who: null, size: null, side: 1, yaw: null, turn: 0, pitch: 9, distance: null, lift: 0, smooth: 1, avoid: true },
  types: { who: 'actor', size: 'size', side: 'number', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'track',
  keys(cfg, W){
    const who = PM.film.subject(cfg), H = W.actors[who].H, S = cfg.size != null ? PM.film.size(cfg.size) : null;   // size: MCU
    return PM.film.avoid(W, t => {
      const c = W.smoothBy('pos|' + who + '|' + (S ? S.k : .5), tt => W.pos(who, tt, S ? S.k : .5), t, cfg.smooth);
      const v = W.smooth(tt => { const q = W.vel(who, tt), n = Math.hypot(q[0], q[1]), h = W.pose(who, tt).h;
        return n > H * .1 ? [q[0] / n, q[1] / n] : [Math.cos(h), Math.sin(h)]; }, t, 1.4);
      const yaw = cfg.yaw != null ? cfg.yaw : Math.atan2(v[1], v[0]) / PM.film.DEG + 90 * (cfg.side || 1) + (cfg.turn || 0);
      return { yaw, pitch: PM.film.camPitch(cfg, 9), c: add3(c, [0, 0, cfg.lift || 0]), e: cfg.distance || (S ? S.e : 1.6) * H };
    }, t => [W.pos(who, t, .85)], H * .16, cfg);
  },
});
