/* prop: pond. An oval of water in a low stone rim, with lily pads; state ripple 0..1 spreads rings from the middle
   (for something dropped in). Drawn with the ground. Its footprint covers the stones (they reach 3.6 past the water). Anchors: front, edge_l, edge_r
   (on the grass, clear of the stones: docs/gaps.md S19), centre. */
PM.define('prop', 'pond', {
  doc: 'an oval pond with lily pads and ripples', params: { length: 44, width: 30, water: '#7fb4d6' },
  state: { ripple: 0 },
  size: p => [p.length + 4, p.width + 4, 1.2],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), a = p.length / 2, b = p.width / 2, n = 30;
    let s = '';
    for (let i = 0; i < n; i++){ const t = i / n * 2 * Math.PI, c = Math.cos(t), sn = Math.sin(t);
      s += F.ball([(a + 1.4) * c, (b + 1.4) * sn, .25], 1.7 + .5 * setHash(i, 7), PK.rock, .7); }
    const water = fill(pd(on(F.pw(.35), ellUV(0, 0, a, b, 36))), p.water) + ink(pd(on(F.pw(.35), ellUV(0, 0, a, b, 36))), .9);
    let pads = '';
    for (const [u, v, r] of [[-a * .45, b * .3, 3], [a * .3, -b * .45, 2.4], [-a * .1, -b * .15, 1.8]])
      pads += shape(on(F.pw(.4), arcUV(u, v, r, 25, 335, 10).concat([[u, v]])), '#7fbf8e', .7);
    pads += F.ball([-a * .45 + .6, b * .3 + .4, .9], .9, PK.flower, .6);
    let rp = '';
    if (st.ripple > .01) for (let k = 0; k < 3; k++){ const r = ((st.ripple + k / 3) % 1), rr = .15 + .8 * r;
      rp += `<g opacity="${(1 - r).toFixed(3)}">${ink(pd(on(F.pw(.42), ellUV(a * .15, b * .1, a * .5 * rr, b * .5 * rr, 28))), .7)}</g>`; }
    // the rim stones in front of the water, by depth: the far half first
    const rim = s, near = F.vis(0, 0, 1);
    return { parts: [Object.assign(F.flat(null, water + pads + rp + rim, [-a - 3.7, -b - 3.7, -.5, a + 3.7, b + 3.7, 1.2]), { blocks: true })], shadowPts: [] };   // flat, but nobody walks on the water
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), a = p.length / 2, b = p.width / 2;
    return { front: F.at(a + 18, 0, 0), centre: F.at(0, 0, .35), edge_l: F.at(0, b + 18, 0), edge_r: F.at(0, -b - 18, 0) }; },   // 14.4 past the stones (they reach 3.6 past the water): more than a grown-up's body width (12.6; docs/gaps.md P30)
});
