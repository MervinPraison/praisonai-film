/* prop: chair. A dining chair facing +u (a person sits facing +u). No state.
   Anchors: seat (centre of the seat, at seat height), front (where to stand before sitting). */
PM.define('prop', 'chair', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'a dining chair', params: { color: 'oak', cushion: 'blush', seat: 8 },
  size: [10, 10, 23],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color, PK.oak), S = p.seat, it = [];
    for (const u of [-3.8, 3.8]) for (const v of [-3.8, 3.8]) {
      const top = u < 0 ? 23 : S;
      it.push(F.piece([u - .55, v - .55, 0, u + .55, v + .55, top], F.box(u - .55, v - .55, 0, u + .55, v + .55, top, m, .7))); }
    it.push(F.piece([-4.4, -4.4, S - .8, 4.4, 4.4, S + .5], F.box(-4.4, -4.4, S - .8, 4.4, 4.4, S, m, .9) + F.box(-3.6, -3.6, S, 3.8, 3.6, S + .5, pkMat(p.cushion), .7)));
    let back = ''; for (const w of [16, 20.6]) back += F.box(-4.2, -3.3, w, -3.4, 3.3, w + 2, m, .8);
    it.push(F.piece([-4.3, -3.3, 16, -3.3, 3.3, 22.6], back));
    return { parts: [F.part(null, [-4.4, -4.4, 0, 4.4, 4.4, 23], pkSort(it))], shadowPts: [F.pts(-4.4, -4.4, S - .8, 4.4, 4.4, S), F.pts(-4.4, -4, 0, -3.4, 4, 23)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { seat: F.at(.5, 0, p.seat + .5), front: F.at(10, 0, 0) }; },
});
