/* prop: desk. An office desk; the person works at its front (+u) facing -u. A pedestal of three drawers on the left
   (+v); state drawer 0..1 slides the top drawer out. Anchors: top (centre of the top), front (where the chair goes),
   drawer. */
PM.define('prop', 'desk', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'an office desk with a drawer that opens', params: { length: 34, depth: 16, height: 13.5, color: '#e9dcc4', frame: '#55504a' },
  state: { drawer: 0 },
  size: p => [p.depth + 6, p.length, p.height + 1],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, D = p.depth / 2, H = p.height, m = pkMat(p.color), fr = pkMat(p.frame), it = [];
    it.push(F.piece([-D + .5, -L + .5, 0, D - .5, -L + 1.7, H - .9], F.box(-D + .5, -L + .5, 0, D - .5, -L + 1.7, H - .9, fr, .9)));
    const pv0 = L - 11, pv1 = L - .5;
    let ped = F.box(-D + .5, pv0, 0, D - .6, pv1, H - .9, fr, 1);
    const dz = [[H - 4.4, H - 1.4], [H - 8.2, H - 4.8], [.8, H - 8.6]];
    if (F.vis(1, 0, 0)) dz.forEach(([z0, z1], i) => { if (i === 0 && st.drawer > .01){ ped += shape(on(F.pu(D - .55), rectUV(pv0 + .5, z0, pv1 - .5, z1)), '#2a2420', .7); return; }
      ped += shape(on(F.pu(D - .55), rectUV(pv0 + .5, z0, pv1 - .5, z1)), fr.l, .8) + F.box(D - .6, (pv0 + pv1) / 2 - 1.5, (z0 + z1) / 2 - .3, D - .1, (pv0 + pv1) / 2 + 1.5, (z0 + z1) / 2 + .3, METAL, .5); });
    it.push(F.piece([-D + .5, pv0, 0, D - .6, pv1, H - .9], ped));
    if (st.drawer > .01){ const o = st.drawer * 8, [z0, z1] = dz[0];
      let dr = F.box(-D + 1 + o, pv0 + .6, z0 + .2, D - .6 + o, pv1 - .6, z1 - .4, fr, .8) + F.box(D - .6 + o, (pv0 + pv1) / 2 - 1.5, (z0 + z1) / 2 - .3, D - .1 + o, (pv0 + pv1) / 2 + 1.5, (z0 + z1) / 2 + .3, METAL, .5);
      it.push(F.piece([D - .55, pv0 + .6, z0 + .2, D - .1 + o, pv1 - .6, z1 - .4], dr)); }
    it.push(F.piece([-D, -L, H - .9, D, L, H + .4], F.box(-D, -L, H - .9, D, L, H + .4, m, 1.1)));
    return { parts: [F.part(null, [-D, -L, 0, D + st.drawer * 8, L, H + .4], pkSort(it))], shadowPts: [F.pts(-D, -L, H - .9, D, L, H + .4), F.pts(-D, pv0, 0, D, pv1, H)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), D = p.depth / 2, L = p.length / 2;
    return { top: F.at(-2, 0, p.height + .4), front: F.at(D + 8, -4, 0), drawer: F.at(D + st.drawer * 8, L - 6, p.height - 3) }; },
});
