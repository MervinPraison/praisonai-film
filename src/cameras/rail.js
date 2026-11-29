/* rail: a camera on a track. It travels a path through places and points (path: [gate.front, bench, [140, 60]])
   between from: and to: seconds (eased; before from: it waits at the start, after to: at the end), always aiming at
   look: (an actor or a place). The direction it looks from is where it stands on the track; how much it frames
   follows its distance to what it looks at, like a real lens (distance: fixes it). */
PM.define('camera', 'rail', {
  doc: 'travels a path through places and points (path:) between from: and to: seconds, aiming at look: (an actor or a place)',
  params: { path: [], look: null, who: null, from: 0, to: null, pitch: 14, distance: null, lift: 0, smooth: .5, inward: false },
  types: { path: 'places', look: 'place', who: 'actor', from: 'number', to: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', inward: 'boolean' },
  needs: ['path', 'look'],
  kind: 'rail',
  keys(cfg, W){
    const pts = [].concat(cfg.path).map((q, i) => { try { return W.point(q, 0).slice(0, 2); } catch (e) { throw new Error(`path[${i}]: ${e.message}`); } });
    if (pts.length < 2) throw new Error('path: give at least two places or points for the camera to travel between');
    try { W.focus(cfg.look, 0); } catch (e) { throw new Error(`look: ${e.message}`); }
    const to = cfg.to == null ? W.duration : cfg.to;
    if (!(to > cfg.from)) throw new Error(`to: (${to}) must come after from: (${cfg.from})`);
    const track = makePath(pts), K = t => ease(seg(t, cfg.from, to));
    const actor = typeof cfg.look === 'string' && W.actors[cfg.look] ? W.actors[cfg.look] : null;
    const H = actor ? actor.H : 30, far = PM.film.setFrame(W).e;
    return t => {
      const pos = track.at(K(t) * track.len), tg = W.smooth(tt => W.focus(cfg.look, tt), t, cfg.smooth), d = Math.hypot(pos[0] - tg[0], pos[1] - tg[1]);
      return { yaw: d > 1e-6 ? Math.atan2(pos[1] - tg[1], pos[0] - tg[0]) / PM.film.DEG : 0, pitch: PM.film.camPitch(cfg, 14),
               c: add3(tg, [0, 0, cfg.lift || 0]), e: cfg.distance || clamp(d * .5, .9 * H, far) };
    };
  },
});
