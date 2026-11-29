/* prop: bin. A round litter bin with a lid that tips open (state lid 0..1). Anchors: front, top (the opening). */
PM.define('prop', 'bin', {
  doc: 'a round litter bin with a lid', params: { color: '#4f7a5a', r: 4.2, height: 13 },
  state: { lid: 0 },
  size: p => [2 * p.r + 2, 2 * p.r + 2, p.height + 2],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), r = p.r, H = p.height, m = pkMat(p.color);
    const A = F.ring(0, 0, 0, r * .86), B = F.ring(0, 0, H, r);
    let s = openShell(A, B, n => tone(n, m), fill(pd(F.ring(0, 0, H - 1.5, r * .9)), '#2a2420'));
    s += hullInk([...A, ...B], 1.6) + ink(pd(B), 1.1);
    // lid hinged at the back (-u) edge
    const a = st.lid * 100 * Math.PI / 180;
    const lidPts = ellUV(0, 0, r + .4, r + .4, 22).map(([u, v]) => { const du = u + r; return [-r + du * Math.cos(a), v, H + .4 + du * Math.sin(a)]; });
    const lidTop = lidPts.map(q => add3(q, [-.9 * Math.sin(a), 0, .9 * Math.cos(a)]));
    const lid = loft(lidPts.map(F.L3), lidTop.map(F.L3), n => tone(n, m)) + F.poly(lidTop, m, 1.1, [-Math.sin(a), 0, Math.cos(a)])
      + F.poly(lidPts.slice().reverse(), m, 1.1, [Math.sin(a), 0, -Math.cos(a)]) + hullInk([...lidPts, ...lidTop].map(F.L3), 1.4);
    s = st.lid > .5 && F.vis(1, 0, 0) ? lid + s : s + lid;          // an open lid stands behind the bin
    return { parts: [F.part(null, [-r - 1, -r - .5, 0, r + .5, r + .5, H + 1.4 + 2 * r * st.lid], s)], shadowPts: [F.pts(-r, -r, 0, r, r, H + 1)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(p.r + 7, 0, 0), top: F.at(0, 0, p.height + 1) }; },
});
