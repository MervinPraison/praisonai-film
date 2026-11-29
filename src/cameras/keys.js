/* keys: a hand-keyed camera, as in camera.js: keys: [{t, yaw, pitch, c, e, lift, ease}] where c is a point, a place
   (box.front) or follow (the actor in who:). Between keys everything eases; a key's ease: is how the camera moves INTO
   that key (src/ease.js: linear, cubic, back, spring, cubic-bezier(...)); without one it is the engine's own in-out. */
PM.define('camera', 'keys', {
  doc: 'hand-keyed: keys: [{t, yaw, pitch, c: [x,y,z] | a place | follow, e, lift, ease}] (follow = who:; ease: the move into that key)',
  params: { keys: [], who: null },
  types: { keys: 'keys', who: 'actor' },
  needs: ['keys'],
  kind: 'keys',
  keys(cfg, W){
    if (!cfg.keys.length) throw new Error('keys: give at least one {t, yaw, pitch, c, e}');
    const keys = cfg.keys.map((k, i) => {
      for (const f of ['t', 'yaw', 'pitch', 'e']) if (typeof k[f] !== 'number') throw new Error(`keys[${i}]: ${f}: must be a number`);
      if (k.c === 'follow' && !cfg.who) throw new Error(`keys[${i}]: c: follow needs who: (the actor to follow)`);
      let ez = null; if (k.ease != null) try { ez = PM.film.easeOf(k.ease); } catch (e) { throw new Error(`keys[${i}]: ${e.message}`); }
      return Object.assign({}, k, { c: k.c === 'follow' ? 'follow' : W.point(k.c, k.t) }, ez ? { ez } : {});
    }).sort((a, b) => a.t - b.t);
    if (!keys.some(k => k.ez)) return keys;
    // a key with its own ease: the camera as a function of t (camera.js eases every key the same way)
    const follow = t => W.pos(cfg.who, t, .55);
    return t => { let i = 0; while (i < keys.length - 2 && t > keys[i + 1].t) i++;
      const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)], k = b === a ? 0 : (b.ez || ease)(seg(t, a.t, b.t));
      const ca = add3(a.c === 'follow' ? follow(t) : a.c, [0, 0, a.lift || 0]), cb = add3(b.c === 'follow' ? follow(t) : b.c, [0, 0, b.lift || 0]);
      return { yaw: lerp(a.yaw, b.yaw, k), pitch: lerp(a.pitch, b.pitch, k), c: lerp3(ca, cb, k), e: lerp(a.e, b.e, k) }; };
  },
});
