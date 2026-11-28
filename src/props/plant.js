/* prop: plant. A pot plant: a tapered pot, soil and a bushy head of leaves on stems (params height, pot colour).
   No state. Anchors: front, top. */
PM.define('prop', 'plant', {
  doc: 'a pot plant', params: { height: 20, pot: '#cf6a4c', color: 'mint' },
  size: p => [12, 12, p.height + 4],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), H = p.height, pot = pkMat(p.pot), lf = pkMat(p.color);
    const A = F.ring(0, 0, 0, 2.6), B = F.ring(0, 0, 6, 3.4);
    let s = openShell(A, B, n => tone(n, pot), fill(pd(F.ring(0, 0, 5.4, 3.2)), '#6b4a32')) + hullInk([...A, ...B], 1.4) + ink(pd(B), 1);
    const heads = [[0, 0, H - 2, 4.2], [2.6, 1.4, H - 6, 3.4], [-2.2, -2, H - 5, 3.2], [-1.2, 2.6, H - 8.5, 2.6], [2, -2.4, H - 9.5, 2.6]];
    const it = heads.map(([u, v, w, r]) => [F.aabb(u - r, v - r, w - r, u + r, v + r, w + r), F.rod([0, 0, 5.5], [u * .6, v * .6, w - r * .6], .35, WOOD, .6) + F.ball([u, v, w], r, lf, 1.2)]);
    return { parts: [F.part(null, [-5, -5, 0, 5, 5, H + 2.2], s + pkSort(it))], shadowPts: [[...F.pts(-4, -4, H - 10, 4, 4, H + 2), F.at(0, 0, 0)]] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(9, 0, 0), top: F.at(0, 0, p.height + 2) }; },
});
