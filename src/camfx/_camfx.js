/* Camera effects (camera lane): one file each in src/camfx/, PM.define('camfx', NAME, {doc, params, value, apply}).
   A camera that names an effect as a key gets it: `shake: 1`, `roll: 8`, `impulse: [{on: rex.jump}]`. The key is the
   effect's name; a bare number sets its `value` param (shake: 1 = amp 1), true takes the defaults, a map sets params,
   a list (impulse) is several of them. Another effect is one more file in src/camfx/.

     apply(c, t, p, ctx) -> c'   c = {yaw, pitch, c, e, roll?} at time t; p = the effect's params (merged); ctx = {W,
                                 name (the camera), seed (a number from the camera's name), basis(c) -> {R, U, V}}
     prepare(p, W, ctx) -> p'    optional: once, when the camera is made (resolve event names into times)

   Every effect is a pure function of t: seeded hashes (PM.film.noise), never Math.random or the clock.

     PM.film.noise(key, x)       smooth value noise in -1..1 at x (one knot per unit), the same for the same key
     PM.film.fxAt(W, name, p, at) -> at'   the camera with every effect it names, in name order (stage.js makeCamera) */
(function(){
  const film = PM.film;
  const hash = s => { let h = 2166136261; for (const ch of String(s)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return h >>> 0; };
  const knot = (key, i) => (hash(key + '#' + i) / 4294967295) * 2 - 1;
  film.hash = hash;
  film.noise = (key, x) => { const i = Math.floor(x), f = x - i, s = f * f * (3 - 2 * f);
    return knot(key, i) * (1 - s) + knot(key, i + 1) * s; };
  const basis = c => camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch)));

  // the params of one use of an effect: a number sets `value`, true the defaults, a map its keys (unknown ones named)
  film.fxParams = (def, v, where) => {
    if (v === true) return PM.params(def, {});
    if ((typeof v === 'number' || typeof v === 'string') && def.value) return PM.params(def, { [def.value]: v });
    if (v && typeof v === 'object' && !Array.isArray(v)){
      const bad = Object.keys(v).filter(k => !(k in (def.params || {})));
      if (bad.length) throw new Error(`${where}: no ${def.__name} setting '${bad[0]}'${film.closest(bad[0], Object.keys(def.params || {}))} (settings: ${Object.keys(def.params || {}).join(', ')})`);
      return PM.params(def, v); }
    throw new Error(`${where}: give a number${def.value ? ` (its ${def.value})` : ''}, true, or a map of ${Object.keys(def.params || {}).join(', ')}`);
  };

  film.fxAt = (W, name, p, at) => {
    const used = PM.list('camfx').filter(n => p[n] != null && p[n] !== false);
    if (!used.length) return at;
    const ctx = { W, name, seed: hash(name) % 9973, basis };
    const fx = used.flatMap(n => { const def = PM.get('camfx', n), v = p[n];
      const list = Array.isArray(v) ? (def.list ? v : null) : [v];
      if (!list) throw new Error(`${n}: give one setting, not a list`);
      return list.map((x, i) => { const where = Array.isArray(v) ? `${n}[${i}]` : n; let q = film.fxParams(def, x, where);
        if (def.prepare){ try { q = def.prepare(q, W, ctx) || q; } catch (e) { throw new Error(`${where}: ${e.message}`); } }
        return { def, q }; }); });
    return t => { let c = at(t); for (const { def, q } of fx) c = def.apply(c, t, q, ctx) || c; return c; };
  };

  // roll: the picture turned round the frame centre and scaled up just enough that its corners never show the page
  film.rollScale = (deg, VW, VH) => { const a = Math.abs(deg) * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
    return Math.max(c + s * VH / VW, c + s * VW / VH); };
  film.rollTransform = (deg, vb, VW, VH) => { const cx = vb[0] + vb[2] / 2, cy = vb[1] + vb[3] / 2, k = film.rollScale(deg, VW, VH);
    return `translate(${cx.toFixed(3)} ${cy.toFixed(3)}) rotate(${(+deg).toFixed(3)}) scale(${k.toFixed(5)}) translate(${(-cx).toFixed(3)} ${(-cy).toFixed(3)})`; };
  // a point on the unrolled frame (pixels) where the rolled picture shows it
  film.rollPx = (deg, VW, VH, q) => { if (!deg) return q; const a = deg * Math.PI / 180, k = film.rollScale(deg, VW, VH), cx = VW / 2, cy = VH / 2, x = q[0] - cx, y = q[1] - cy;
    return [cx + k * (x * Math.cos(a) - y * Math.sin(a)), cy + k * (x * Math.sin(a) + y * Math.cos(a))]; };
})();
