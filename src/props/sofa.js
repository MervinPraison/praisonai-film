/* prop: sofa. A two-seat sofa facing +u: base, two seat cushions, back cushions, arms. No state.
   Anchors: seat (middle), seat_l / seat_r (the two places), front. */
PM.define('prop', 'sofa', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'a two-seat sofa', params: { length: 38, color: '#7f9bd6', cushion: null },
  size: p => [17, p.length, 16],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, m = pkMat(p.color), cu = pkMat(p.cushion || mix(m.l, '#ffffff', .18)), it = [];
    for (const u of [-6.5, 6.5]) for (const v of [-L + 2, L - 2]) it.push(F.piece([u - .6, v - .6, 0, u + .6, v + .6, 2], F.box(u - .6, v - .6, 0, u + .6, v + .6, 2, PK.walnut, .6)));
    it.push(F.piece([-8, -L + 3, 2, 8, L - 3, 6.2], F.box(-8, -L + 3, 2, 8, L - 3, 6.2, m, 1.1)));
    it.push(F.piece([-8.2, -L + 3, 6.2, -4, L - 3, 16], F.box(-8.2, -L + 3, 2, -4, L - 3, 16, m, 1.1)));
    for (const sg of [-1, 1]) it.push(F.piece([-8.2, sg > 0 ? L - 3 : -L, 2, 8, sg > 0 ? L : -L + 3, 11], F.box(-8.2, sg > 0 ? L - 3 : -L, 2, 8, sg > 0 ? L : -L + 3, 11, m, 1.1)));
    let seats = '', backs = '';
    for (const [v0, v1] of [[-L + 3.2, -.15], [.15, L - 3.2]]){ seats += F.box(-4, v0, 6.2, 8.2, v1, 8.6, cu, .9); backs += F.box(-4, v0, 8.6, -1.6, v1, 15, cu, .9); }
    it.push(F.piece([-4, -L + 3.2, 6.2, 8.2, L - 3.2, 8.6], seats), F.piece([-4.01, -L + 3.2, 8.6, -1.6, L - 3.2, 15], backs));
    return { parts: [F.part(null, [-8.2, -L, 0, 8.2, L, 16], pkSort(it))], shadowPts: [F.pts(-8.2, -L, 0, 8, L, 11), F.pts(-8.2, -L + 3, 11, -4, L - 3, 16)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2;
    return { seat: F.at(5.2, 0, 8.6), seat_l: F.at(5.2, L / 2 - 1, 8.6), seat_r: F.at(5.2, -L / 2 + 1, 8.6), front: F.at(16, 0, 0) }; },
});
