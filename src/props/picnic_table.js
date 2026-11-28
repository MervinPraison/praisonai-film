/* prop: picnic_table. A wooden table with a bench joined on each long side (benches along v). No state.
   Anchors: top, seat_f / seat_b (the bench on +u / -u, at seat height), front, back. */
PM.define('prop', 'picnic_table', {
  doc: 'a picnic table with two benches', params: { length: 32, color: 'wood' },
  size: p => [28, p.length, 14],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, m = pkMat(p.color, WOOD), it = [];
    for (const v of [-L + 4, L - 4]){
      it.push(F.piece([-11, v - .6, 0, 11, v + .6, 7], F.box(-11, v - .5, 6, 11, v + .5, 7, m, .8)));
      it.push(F.piece([-8, v - .6, 0, 8, v + .6, 13], F.rod([-8, v, 0], [-1, v, 13], .6, m, .9) + F.rod([8, v, 0], [1, v, 13], .6, m, .9)));
    }
    let top = ''; for (const u of [-6, -2, 2]) top += F.box(u, -L, 13, u + 3.8, L, 14, m, .8);
    it.push(F.piece([-6, -L, 13, 6, L, 14], top));
    for (const sg of [-1, 1]){ let bs = ''; for (const u of [8, 10.2]) bs += F.box(sg * u - (sg > 0 ? 0 : 2), -L, 7, sg * u + (sg > 0 ? 2 : 0), L, 7.9, m, .8);
      it.push(F.piece([sg > 0 ? 8 : -12.2, -L, 7, sg > 0 ? 12.2 : -8, L, 7.9], bs)); }
    return { parts: [F.part(null, [-12.2, -L, 0, 12.2, L, 14], pkSort(it))], shadowPts: [F.pts(-6, -L, 13, 6, L, 14), F.pts(-12, -L, 7, 12, L, 7.9)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx);
    return { top: F.at(0, 0, 14), seat_f: F.at(10, 0, 7.9), seat_b: F.at(-10, 0, 7.9), front: F.at(19, 0, 0), back: F.at(-19, 0, 0) }; },
});
