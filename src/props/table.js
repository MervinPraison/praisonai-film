/* prop: table. A four-legged table (length along v, depth along u). No state.
   Anchors: top (centre of the top), front (+u side, where to stand or put a chair), back, side_l, side_r. */
PM.define('prop', 'table', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'a four-legged table', params: { length: 30, depth: 18, height: 13.5, color: 'oak', round: false },
  size: p => [p.depth, p.length, p.height + 1],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, D = p.depth / 2, H = p.height, m = pkMat(p.color, PK.oak), it = [];
    for (const u of [-D + 1.8, D - 1.8]) for (const v of [-L + 1.8, L - 1.8])
      it.push(F.piece([u - .7, v - .7, 0, u + .7, v + .7, H - .9], F.box(u - .7, v - .7, 0, u + .7, v + .7, H - .9, m, .8)));
    it.push(F.piece([-D, -L, H - .9, D, L, H + .4], F.box(-D, -L, H - .9, D, L, H + .4, m, 1.1)));
    return { parts: [F.part(null, [-D, -L, 0, D, L, H + .4], pkSort(it))], shadowPts: [F.pts(-D, -L, H - .9, D, L, H + .4)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2, D = p.depth / 2, H = p.height + .4;
    return { top: F.at(0, 0, H), front: F.at(D + 7, 0, 0), back: F.at(-D - 7, 0, 0), side_l: F.at(0, L + 7, 0), side_r: F.at(0, -L - 7, 0) }; },
});
