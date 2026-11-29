/* prop: rock. A rounded boulder, lumpy and low (params r, height share, color). Anchors: top (to sit or stand on),
   front. */
PM.define('prop', 'rock', {
  doc: 'a boulder', params: { r: 7, flat: .62, color: '#b9b3a6', seed: 1 },
  size: p => [2 * p.r, 2 * p.r, 2 * p.r * p.flat],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), r = p.r, k = p.flat, m = pkMat(p.color), rings = [];
    for (let la = 0; la <= 90; la += 15){ const a = la * Math.PI / 180, ring = [];
      for (let i = 0; i < 14; i++){ const t = i / 14 * 2 * Math.PI, j = 1 + .14 * (setHash(i + 31 * p.seed, la) - .5);
        const rr = r * Math.cos(a) * j + .01; ring.push(F.at(rr * Math.cos(t), rr * .85 * Math.sin(t), 2 * r * k * Math.sin(a))); }
      rings.push(ring); }
    let s = ''; for (let i = 0; i < rings.length - 1; i++) s += loft(rings[i], rings[i + 1], n => tone(n, m));
    s += hullInk(rings.flat(), 1.8);
    return { parts: [F.part(null, [-r, -r * .85, 0, r, r * .85, 2 * r * k], s)], shadowPts: [rings.flat()] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { top: F.at(0, 0, 2 * p.r * p.flat), front: F.at(p.r + 10, 0, 0) }; },
});
