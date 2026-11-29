/* prop: counter. A run of kitchen base units facing +u: plinth, cupboard doors, a drawer line and a worktop, with an
   optional sink and tap (sink: true). State door 0..1 opens the first cupboard door. Anchors: top (worktop centre),
   front, sink, cupboard. */
PM.define('prop', 'counter', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'kitchen units with a worktop, a sink and a cupboard that opens', params: { length: 40, color: '#9cc7b4', top: '#e8e1cf', sink: true, sink_at: 8 },
  state: { door: 0 },
  size: p => [13, p.length, 22],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, m = pkMat(p.color), tp = pkMat(p.top), H = 15, it = [];
    let b = F.box(-5.5, -L + .3, 0, 4.5, L - .3, 1.2, DARK, .7) + F.box(-6, -L, 1.2, 5.5, L, H, m, 1.2);   // plinth, then the carcass
    const n = Math.max(2, Math.round(p.length / 10)), dw = (2 * L) / n, a = st.door * 100 * Math.PI / 180;
    let doorLeaf = '';
    if (F.vis(1, 0, 0)) for (let i = 0; i < n; i++){
      const v0 = -L + i * dw + .3, v1 = v0 + dw - .6, pl = F.pu(5.55);
      b += shape(on(pl, rectUV(v0, H - 3.4, v1, H - .5)), m.l, .8) + F.box(5.5, (v0 + v1) / 2 - 1.5, H - 2.3, 5.9, (v0 + v1) / 2 + 1.5, H - 1.7, METAL, .5);
      if (i === 0 && st.door > .01){ b += shape(on(pl, rectUV(v0, 1.6, v1, H - 4)), '#3b302a', .8) + F.box(-5, v0 + .4, 6.5, 5, v1 - .4, 7.1, m, .5); continue; }
      b += shape(on(pl, rectUV(v0, 1.6, v1, H - 4)), m.l, .9) + F.box(5.5, i % 2 ? v0 + 1 : v1 - 1.4, H - 7.5, 5.9, i % 2 ? v0 + 1.4 : v1 - 1, H - 5, METAL, .5);
    }
    if (st.door > .01){ const v0 = -L + .3, w = dw - .6, pt = (d, z) => [5.6 + d * Math.sin(a), v0 + d * Math.cos(a), z];
      const q = [pt(0, 1.6), pt(w, 1.6), pt(w, H - 4), pt(0, H - 4)];
      doorLeaf = F.slab(q, norm(cross(sub(q[1], q[0]), [0, 0, 1])), .5, m, .9);
      const us = q.map(x => x[0]), vs = q.map(x => x[1]);
      it.push(F.piece([5.55, Math.min(...vs) - .5, 1.6, Math.max(...us) + .6, Math.max(...vs) + .5, H - 4], doorLeaf)); }
    it.push(F.piece([-6, -L, 0, 5.5, L, H], b));
    let t = F.box(-6.2, -L - .3, H, 6.4, L + .3, H + 1.1, tp, 1.1);
    if (p.sink){ const sv = p.sink_at;
      t += shape(on(F.pw(H + 1.15), rrUV(-3.4, sv - 5, 3.6, sv + 5, 1.2, 3)), '#c6ccce', .9) + shape(on(F.pw(H + 1.2), rrUV(-2.6, sv - 4.2, 2.8, sv + 4.2, 1, 3)), '#8f989b', .7);
      // the tap, a piece of its own on the worktop (the edit sees it: tea 17.3 s, drawn at Nana's chin; docs/gaps.md P43)
      it.push(F.piece([-5.5, sv - .6, H + 1.1, -1.2, sv + .6, H + 6], F.rod([-5, sv, H + 1.1], [-5, sv, H + 5.5], .5, METAL, .8) + F.rod([-5, sv, H + 5.5], [-1.6, sv, H + 5.2], .4, METAL, .8, .3))); }
    it.push(F.piece([-6.2, -L - .3, H, 6.4, L + .3, H + 1.2], t));
    return { parts: [F.part(null, [-6.2, -L - .3, 0, 6.4, L + .3, H + 6], pkSort(it))], shadowPts: [F.pts(-6.2, -L, 0, 6.4, L, H + 1.1)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2, n = Math.max(2, Math.round(p.length / 10)), dw = (2 * L) / n;
    return { top: F.at(0, -L / 2, 16.1), front: F.at(13, 0, 0), sink: F.at(0, p.sink_at, 16.1), cupboard: F.at(5.6, -L + dw / 2, 8) }; },
});
