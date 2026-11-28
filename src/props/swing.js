/* prop: swing. An A-frame swing set with one seat on two ropes, swinging along u; state swing -1..1 (the seat's
   angle as a share of 45 degrees). Anchors: seat (moves with it), front. */
PM.define('prop', 'swing', {
  doc: 'a swing set that swings', params: { color: 'cobalt', seat: 'tomato' },
  state: { swing: 0 },
  ranges: { swing: [-1, 1] },
  size: [24, 34, 38],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), H = 36, Wd = 15, R = H - 9, it = [];
    for (const sg of [-1, 1]) it.push(F.piece([-10, sg * Wd - 1, 0, 10, sg * Wd + 1, H], F.rod([-10, sg * Wd, 0], [0, sg * Wd, H], .8, m, 1) + F.rod([10, sg * Wd, 0], [0, sg * Wd, H], .8, m, 1)));
    it.push(F.piece([-1, -Wd - 1, H - 1, 1, Wd + 1, H + 1], F.rod([0, -Wd - .8, H], [0, Wd + .8, H], .9, m, 1.1)));
    const a = st.swing * 45 * Math.PI / 180, su = R * Math.sin(a), sw = H - R * Math.cos(a);
    let s = '';
    for (const v of [-3.5, 3.5]) s += line([F.at(0, v, H - .6), F.at(su, v, sw + .5)], .9);
    s += F.box(su - 2.4, -4.2, sw, su + 2.4, 4.2, sw + .9, pkMat(p.seat), .9);
    it.push(F.piece([Math.min(0, su) - 2.4, -4.2, sw, Math.max(0, su) + 2.4, 4.2, H - 1], s));
    // rods: the four slanted legs as world segments, so the edit sees a leg running up behind a head (park 9.5 s, P61)
    const rods = [-1, 1].flatMap(sg => [-10, 10].map(u => [F.at(u, sg * Wd, 0), F.at(0, sg * Wd, H)]));
    return { parts: [F.part(null, [-10, -Wd - 1, 0, 10, Wd + 1, H + 1], pkSort(it), { rods })],
      shadowPts: [[...F.pts(-1, -Wd, H - 1, 1, Wd, H + 1), F.at(-10, -Wd), F.at(10, Wd), F.at(-10, Wd), F.at(10, -Wd)]] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), a = st.swing * 45 * Math.PI / 180;
    return { seat: F.at(27 * Math.sin(a), 0, 36 - 27 * Math.cos(a) + .9), front: F.at(12, 0, 0) }; },
});
