/* prop: laptop. A laptop facing +u: a base with keys and a lid hinged at the back. State lid 0..1 (1 = open at about
   105 degrees) and power 0..1 (the screen lights). Anchors: screen, keys. Put it on something with atop: 'desk'. */
PM.define('prop', 'laptop', {
  doc: 'a laptop whose lid opens and screen lights', params: { color: '#c6ccce' },
  state: { lid: 1, power: 0 },
  size: [7, 9.5, 6],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), U = 3.2, V = 4.6, a = st.lid * 105 * Math.PI / 180;
    let base = F.box(-U, -V, 0, U, V, .45, m, .9);
    if (F.vis(0, 0, 1)){ base += shape(on(F.pw(.47), rectUV(-U + .8, -V + .6, U - 2.2, V - .6)), '#55504a', .5);
      for (let u = -U + 1.4; u < U - 2.3; u += .9) base += line(on(F.pw(.5), [[u, -V + .7], [u, V - .7]]), .25, '#8f989b');
      base += shape(on(F.pw(.47), rectUV(U - 1.8, -1.4, U - .5, 1.4)), m.m, .4); }
    // the lid: hinged along u = -U at the top of the base; lid 0 lies closed over the base, 1 stands open at 105 deg
    const pt = (d, v) => [-U + d * Math.cos(a), v, .45 + d * Math.sin(a)], L = 2 * U;
    const q = [pt(0, -V), pt(0, V), pt(L, V), pt(L, -V)], sn = [Math.sin(a), 0, -Math.cos(a)];     // sn: the screen side
    let lid = F.slab(q.map(x => add3(x, [0, 0, .02])), sn.map(x => -x), .3, m, .9);
    if (F.vis(...sn) && st.lid > .3){ const inset = (d, v) => add3(pt(d, v), mul3(sn, .05));
      lid += shape([inset(.5, -V + .5), inset(.5, V - .5), inset(L - .5, V - .5), inset(L - .5, -V + .5)].map(F.L3), pkLit(st.power, PK.screenOff, '#9ad0ec'), .5);
      if (st.power > .05) lid += `<g opacity="${clamp(st.power * 1.4).toFixed(3)}">${shape([inset(1.5, -V + 1.2), inset(1.5, 0), inset(L - 1.2, 0), inset(L - 1.2, -V + 1.2)].map(x => add3(x, mul3(sn, .03))).map(F.L3), '#fbfaf3', .3)}</g>`; }
    const ps = [...q, ...q.map(x => add3(x, mul3(sn, -.3)))], us = ps.map(x => x[0]), ws = ps.map(x => x[2]);
    const svg = st.lid < .15 ? base + lid : pkSort([F.piece([-U, -V, 0, U, V, .45], base), F.piece([Math.min(...us), -V, .45, Math.max(...us), V, Math.max(...ws)], lid)]);
    return { parts: [F.part(null, [Math.min(-U, ...us), -V, 0, U, V, Math.max(.8, ...ws)], svg)], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), a = st.lid * 105 * Math.PI / 180;
    return { screen: F.at(-3.2 + 3.2 * Math.cos(a), 0, .45 + 3.2 * Math.sin(a)), keys: F.at(0, 0, .5) }; },
});
