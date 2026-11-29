/* prop: tree. A trunk with a branch and a canopy of three balls (params: height scale, color). No state.
   Anchors: front (beside the trunk), top (canopy top). */
PM.define('prop', 'tree', {
  doc: 'a round leafy tree', params: { scale: 1, color: 'mint' },
  canopy: true,                    // a crown on a trunk: a prop drawn with its top at the crown's bottom edge hangs from it (edit, R4-9)
  size: p => [36 * p.scale, 36 * p.scale, 79 * p.scale],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), k = p.scale, m = pkMat(p.color);
    let s = F.rod([0, 0, 0], [0, 0, 39 * k], 2.6 * k, WOOD, 1.4) + F.rod([0, 0, 27 * k], [-6 * k, 5 * k, 37 * k], 1.2 * k, WOOD, 1);
    s += F.ball([-5 * k, 6 * k, 49 * k], 12 * k, m, 1.6) + F.ball([2 * k, -2 * k, 55 * k], 15 * k, m, 2) + F.ball([-2 * k, 2 * k, 67 * k], 10 * k, m, 1.6);
    return { parts: [F.part(null, [-18 * k, -18 * k, 0, 18 * k, 18 * k, 79 * k], s, { pieces: [F.aabb(-2.6 * k, -2.6 * k, 0, 2.6 * k, 2.6 * k, 39 * k), F.aabb(-6 * k, 0, 27 * k, 0, 5 * k, 37 * k), F.aabb(-17 * k, -17 * k, 37 * k, 17 * k, 18 * k, 77 * k)] })],   // trunk, branch, canopy: the edit sees a trunk behind a head (park 34 s, P56)
      shadowPts: [[[-14 * k, -14 * k, 57 * k], [14 * k, 14 * k, 57 * k], [-3, -3, 0], [3, 3, 0], [0, 0, 77 * k], [-14 * k, 14 * k, 50 * k], [14 * k, -14 * k, 50 * k]].map(F.L3)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), k = p.scale; return { front: F.at(9 * k, 0, 0), top: F.at(0, 0, 77 * k) }; },
});
