/* praisonai-motion parts (docs/architecture.md "Making characters"): every hairstyle and accessory is a plugin, one
   file each in src/parts/<folder>/, registered as type 'part'. The file name starts with '_' so it loads first.

     PM.define('part', 'beanie', {
       socket: 'crown',              // where on the body: head, crown, face, neck, back, hip, hand_r, hand_l
       layer: 'wear',                // how it is drawn there (below); a draw may also return {layer: svg, ...}
       role: 'extra',                // 'extra' (in extras: [...]) or 'hair' (hair: {style: NAME})
       fits: ['human'],              // the kinds it fits (each must have the socket)
       excludes: ['cap', 'hat'],     // parts it cannot be worn with (either side may say so)
       order: 15,                    // within one layer, lower draws first (then by name)
       presses: true,                // headwear: a pressable hairstyle's crown piece (a bun) is not drawn under it
       params: { color: 'tomato' },  // what extras: [{type: beanie, color: mint}] may set (colours: any colour name)
       doc: 'a knitted beanie with a bobble',
       draw(F, look, ctx) { return svg; },   // or {at, svg} (its own depth-sorted piece), or {layer: svg | {at, svg}}
     });

   F, the socket's frame: {o: origin, B: {fw, sd, up} axes, s: scale (the head's radius for head, crown and face; the
   body's size unit for the rest), at(a, b, c) -> o + a*s*fw + b*s*sd + c*s*up}. ctx: {params (merged), pose, t,
   sockets (every frame of the body, by name), body (the kind's measures), kind}.
   Layers of a human: head group (crown hair, skin, beard, face, hair, wear, drawn in that order facing the camera;
   from behind, crown hair goes after hair), neck (with the neck), back / hip / hand (own pieces) and hairback.

     PM.parts.names(kind, role)          the parts of that role that fit the kind (sorted): validation choices
     PM.parts.worn(kind, look)           [{name, def, params}] for look.extras, checked (fits, excludes, params)
     PM.parts.render(list, sockets, look, ctx) -> {layer: {svg: '...', items: [{at, svg}]}}  in draw order
     PM.parts.frame(o, B, s)             a socket frame */

(function(){
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const frame = (o, B, s) => ({ o, B, s, at: (a, b, c) => add3(o, mul3(B.fw, a*s), mul3(B.sd, b*s), mul3(B.up, c*s)) });
  const nameOf = e => typeof e === 'string' ? e : e && e.type;
  const fitsKind = (d, kind) => !d.fits || d.fits.includes(kind);

  function names(kind, role){ return PM.list('part').filter(n => { const d = PM.get('part', n); return (d.role || 'extra') === role && fitsKind(d, kind); }); }

  function worn(kind, look, who = ''){
    const out = [], list = Array.isArray(look.extras) ? look.extras : [];
    for (const e of list){
      const n = nameOf(e);
      if (!PM.has('part', n)) throw new Error(`character '${who}': extras '${n}' is not one of ${names(kind, 'extra').join(', ')}`);
      const def = PM.get('part', n);
      if ((def.role || 'extra') !== 'extra') throw new Error(`character '${who}': '${n}' is a hairstyle: give it as hair: {style: ${n}}`);
      if (!fitsKind(def, kind)) throw new Error(`character '${who}': extras '${n}' does not fit a ${kind} (it fits: ${(def.fits || []).join(', ')})`);
      const given = isObj(e) ? Object.fromEntries(Object.entries(e).filter(([k]) => k !== 'type')) : {};
      for (const k of Object.keys(given)) if (!(k in (def.params || {})))
        throw new Error(`character '${who}': extras ${n} has no '${k}' (keys: ${['type', ...Object.keys(def.params || {})].join(', ')})`);
      out.push({ name: n, def, params: PM.params(def, given) });
    }
    for (const a of out) for (const b of out) if (a !== b && ((a.def.excludes || []).includes(b.name)))
      throw new Error(`character '${who}': extras ${a.name} and ${b.name} do not go together (${a.name} excludes ${b.name})`);
    return out;
  }

  // draw every part on its socket; -> {layer: {svg, items}} (strings joined in order, own pieces kept apart)
  function render(list, sockets, look, ctx){
    const out = {}, put = (layer, v) => { const L = out[layer] || (out[layer] = { svg: '', items: [] });
      if (v == null || v === '') return; if (typeof v === 'string') L.svg += v; else L.items.push(v); };
    const sorted = [...list].sort((a, b) => ((a.def.order == null ? 50 : a.def.order) - (b.def.order == null ? 50 : b.def.order)) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    const pressed = list.some(p => p.def.presses);
    for (const p of sorted){
      const F = sockets[p.def.socket];
      if (!F) continue;                                    // this body has no such socket (checked by fits)
      const r = p.def.draw(F, look, Object.assign({}, ctx, { params: p.params, sockets, pressed }));
      if (r == null) continue;
      if (typeof r === 'string' || (isObj(r) && 'svg' in r)) put(p.def.layer, r);
      else for (const [layer, v] of Object.entries(r)) put(layer, v);
    }
    return out;
  }

  // shared by the glasses: how round a lens ring looks on screen (short axis over long, 0..1)
  const lensAspect = pts => { const s = pts.map(v => P(...v)), n = s.length, mx = s.reduce((a, q) => a + q[0], 0) / n, my = s.reduce((a, q) => a + q[1], 0) / n;
    let xx = 0, yy = 0, xy = 0; for (const q of s){ xx += (q[0] - mx) ** 2; yy += (q[1] - my) ** 2; xy += (q[0] - mx) * (q[1] - my); }
    const h = (xx + yy) / 2, d = Math.sqrt(Math.max(0, h * h - (xx * yy - xy * xy))); return h + d > 0 ? Math.sqrt(Math.max(0, h - d) / (h + d)) : 0; };

  PM.parts = { names, worn, render, frame, nameOf, lensAspect };
})();
