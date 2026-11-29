/* prop: office_chair. A swivel chair: five legs on castors, a gas column, a seat and a back; the top turns with state
   spin (degrees). Facing +u at spin 0. Anchors: seat (centre, seat height), front (turns with the seat). */
PM.define('prop', 'office_chair', {
  doc: 'a swivel office chair', params: { color: '#3d4a5c', seat: 8.5 },
  state: { spin: 0 },
  ranges: { spin: [-180, 180] },
  size: [12, 12, 22],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), S = p.seat, it = [];
    for (let i = 0; i < 5; i++){ const t = i / 5 * 2 * Math.PI + .3, u = 5 * Math.cos(t), v = 5 * Math.sin(t);
      it.push(F.piece([Math.min(0, u) - .5, Math.min(0, v) - .5, 0, Math.max(0, u) + .5, Math.max(0, v) + .5, 2.2], F.rod([0, 0, 1.9], [u, v, 1.2], .4, DARK, .7) + F.ball([u, v, .55], .55, DARK, .5))); }
    it.push(F.piece([-.6, -.6, 1.9, .6, .6, S - 1], F.rod([0, 0, 1.9], [0, 0, S - 1], .5, METAL, .7)));
    // the top turns about the column: a frame turned by spin
    const sp = st.spin * Math.PI / 180, G = pkFrame(Object.assign({}, p, { h: (p.h || 0) + st.spin }), ctx);
    const seatS = G.box(-4.3, -4.3, S - 1, 4.3, 4.3, S, m, 1);
    const backS = G.rod([-3.4, 0, S - .5], [-4.4, 0, S + 2.5], .5, DARK, .7) + G.box(-5.2, -3.8, S + 1.6, -4.2, 3.8, S + 12, m, 1.1);
    const sb = [G.piece([-4.3, -4.3, S - 1, 4.3, 4.3, S], seatS), G.piece([-5.2, -3.8, S, -4.2, 3.8, S + 12], backS)];
    return { parts: [F.part(null, [-5.6, -5.6, 0, 5.6, 5.6, S + 12], pkSort(it) + pkSort(sb))], shadowPts: [G.pts(-4.3, -4.3, S - 1, 4.3, 4.3, S), G.pts(-5.2, -3.8, S + 3, -4.2, 3.8, S + 12)] };
  },
  anchors(p, st, ctx){ const G = pkFrame(Object.assign({}, p, { h: (p.h || 0) + st.spin }), ctx); return { seat: G.at(.5, 0, p.seat), front: G.at(10, 0, 0) }; },
});
