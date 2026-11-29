/* prop: monitor. A desktop monitor on a stand, screen facing +u; state power 0..1 lights the screen (a window or two
   on a blue desktop). Anchors: screen (its centre), front (where to look from), top. Put it on a desk with atop: 'desk'. */
PM.define('prop', 'monitor', {
  doc: 'a computer monitor that switches on', params: { width: 12, color: '#3d3935' },
  state: { power: 0 },
  size: p => [4, p.width, 9],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, m = pkMat(p.color), k = st.power;
    let s = F.box(-1.6, -2, 0, 1, 2, .3, m, .7) + F.rod([-.6, 0, .3], [-.6, 0, 2.6], .35, m, .6);
    s += F.box(-.5, -W, 1.6, .1, W, 8.6, m, 1.1);
    if (F.vis(1, 0, 0)){ const sc = on(F.pu(.15), rectUV(-W + .5, 2.1, W - .5, 8.1));
      s += fill(pd(sc), pkLit(k, PK.screenOff, '#76a0e2'));
      if (k > .05) s += `<g opacity="${clamp(k * 1.4).toFixed(3)}">` + shape(on(F.pu(.2), rectUV(-W + 1.5, 3, 1, 7.2)), '#fbfaf3', .4) + shape(on(F.pu(.2), rectUV(-W + 1.5, 6.4, 1, 7.2)), '#f4b829', .3)
        + shape(on(F.pu(.2), rectUV(1.8, 3.6, W - 1.3, 6.6)), '#fbfaf3', .4) + [4, 4.8, 5.6].map(z => line(on(F.pu(.25), [[-W + 2.3, z], [-.5, z]]), .3)).join('') + `</g>`;
      s += ink(pd(sc), .6); }
    return { parts: [F.part(null, [-1.6, -W, 0, 1, W, 8.6], s)], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { screen: F.at(.2, 0, 5.1), front: F.at(14, 0, 0), top: F.at(0, 0, 8.6) }; },
});
