/* prop: bush. A round shrub with a few flowers (params: r radius, color, flowers 0..3). Anchors: front, top. */
PM.define('prop', 'bush', {
  doc: 'a round flowering bush', params: { r: 7, color: '#7fbf8e', flower: '#f3a6bb', flowers: 1 },
  size: p => [2 * p.r, 2 * p.r, 2 * p.r],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), r = p.r;
    let s = F.ball([0, 0, r * .85], r, pkMat(p.color), 1.4);
    const spots = [[.3, -.4, 1.3], [-.45, .35, 1.15], [.55, .45, .9]];
    for (let i = 0; i < Math.min(3, p.flowers); i++) s += F.ball([r * spots[i][0], r * spots[i][1], r * spots[i][2]], r * (.45 - i * .08), pkMat(p.flower), .9);
    return { parts: [F.part(null, [-r, -r, 0, r, r, 2 * r], s)], shadowPts: [[[-r, -r, r], [r, r, r], [0, 0, 2 * r], [0, 0, 0], [-r, r, r * .8], [r, -r, r * .8]].map(F.L3)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(p.r + 6, 0, 0), top: F.at(0, 0, 2 * p.r) }; },
});
