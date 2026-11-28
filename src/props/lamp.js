/* prop: lamp. A floor lamp: a round base, a pole and a drum shade; state power 0..1 lights the shade and a pool on the
   floor. Anchors: front, switch (on the pole), top. */
PM.define('prop', 'lamp', {
  doc: 'a floor lamp that switches on', params: { height: 30, color: '#3d3935', shade: '#fff4d6' },
  state: { power: 0 },
  size: p => [12, 12, p.height + 1],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), H = p.height, m = pkMat(p.color), k = st.power, sh = pkMat(p.shade);
    let s = F.cyl(0, 0, 0, .8, 3.2, m, 1) + F.rod([0, 0, .8], [0, 0, H - 5], .45, m, .8);
    const lit = { l: pkLit(k, sh.l, '#fff6c4'), m: pkLit(k, sh.m, '#ffe27a'), d: pkLit(k, sh.d, '#f4b829') };
    const A = F.ring(0, 0, H - 7, 5.4), B = F.ring(0, 0, H, 3.8);
    s += openShell(A, B, n => tone(n, lit), '') + hullInk([...A, ...B], 1.3) + ink(pd(B), .8);
    if (k > 0) s += `<g opacity="${(.3 * k).toFixed(3)}">${fill(pd(F.ring(0, 0, H - 3.5, 8, 8, 24)), PK_GLOW)}</g>`;
    return { parts: [F.flat('pool', k > 0 ? pkPool(F, 0, 0, .25, 18, k) : '', [-18, -18, -.5, 18, 18, .1]), F.part(null, [-5.4, -5.4, 0, 5.4, 5.4, H], s)],
      shadowPts: [[...F.pts(-5.4, -5.4, H - 7, 5.4, 5.4, H), F.at(0, 0, 0)]] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(9, 0, 0), switch: F.at(.5, 0, p.height * .6), top: F.at(0, 0, p.height) }; },
});
