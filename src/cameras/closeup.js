/* closeup: head and shoulders of one actor (who:), nearly face on; with on: (a place or another actor) it frames
   their hands and that thing instead (a letter taken from a box, a cup handed over). */
PM.define('camera', 'closeup', {
  thirds: true,   // conversation thirds (edit option thirds: true) compose this shot on a third (src/edit.js; docs/gaps.md M11)
  doc: 'head and shoulders of one actor (who:), nearly face on; on: a place or actor frames the hands and that thing',
  params: { who: null, size: null, on: null, yaw: null, turn: 25, pitch: 10, distance: null, lift: 0, smooth: .35, avoid: true },
  types: { who: 'actor', size: 'size', on: 'place', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  frames: [.72, 1.02],                                   // the part of the subject this shot must keep in frame (0 feet, 1 head)
  needs: ['who'],
  kind: 'close',
  keys(cfg, W){
    if (!cfg.on) return PM.film.onActor(cfg, W, { k: .82, e: .42, turn: 25, pitch: 10, smooth: .35, hw: 1 });
    const who = PM.film.subject(cfg), H = W.actors[who].H, other = W.actors[String(cfg.on).split('.')[0]] && !String(cfg.on).includes('.');
    const thing = t => other ? W.pos(cfg.on, t, .6) : W.focus(cfg.on, t);
    const eOf = t => { const hand = W.pos(who, t, .62), q = thing(t); return cfg.distance || Math.max(.55 * H, Math.hypot(hand[0] - q[0], hand[1] - q[1]) * .7); };
    const base = PM.film.onActor(cfg, W, { k: .82, e: .42, turn: 25, pitch: 16, smooth: .35, hw: 1, eOf });
    return t => { const r = base(t), hand = W.pos(who, t, .62), q = thing(t);
      r.c = add3([0, 1, 2].map(i => (hand[i] + q[i]) / 2), [0, 0, cfg.lift || 0]); return r; };
  },
});
