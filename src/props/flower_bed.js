/* prop: flower_bed. A raised wooden bed of soil with rows of flowers; state bloom 0..1 opens the flowers.
   Anchors: front, top (the soil). */
PM.define('prop', 'flower_bed', {
  doc: 'a raised flower bed that blooms', params: { length: 30, width: 12, colors: ['#f3a6bb', '#f4b829', '#ef6a4c', '#b9a6e9'] },
  state: { bloom: 1 },
  size: p => [p.width, p.length, 9],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, D = p.width / 2, it = [];
    let b = F.box(-D, -L, 0, D, L, 3.4, WOOD, 1.1) + F.poly([[-D + .8, -L + .8, 3.2], [D - .8, -L + .8, 3.2], [D - .8, L - .8, 3.2], [-D + .8, L - .8, 3.2]], '#6b4a32', .7, [0, 0, 1]);
    it.push(F.piece([-D, -L, 0, D, L, 3.4], b));
    let i = 0;
    for (let u = -D + 3; u <= D - 2.9; u += 3) for (let v = -L + 2.5; v <= L - 2.4; v += 3.2, i++){
      const h = 5 + 2 * setHash(i, 9), c = pkMat(p.colors[i % p.colors.length]), k = st.bloom;
      let f = F.rod([u, v, 3.2], [u, v, 3.2 + h * (.6 + .4 * k)], .25, PK.leaf, .5) + F.ball([u + .5, v, 3.4 + h * .35], .8, PK.leaf, .5);
      f += F.ball([u, v, 3.2 + h * (.6 + .4 * k)], .5 + .9 * k, k > .3 ? c : PK.leaf, .7);
      it.push(F.piece([u - 1.4, v - 1.4, 3.4, u + 1.4, v + 1.4, 3.4 + h + 1.4], f));
    }
    return { parts: [F.part(null, [-D, -L, 0, D, L, 9], pkSort(it))], shadowPts: [F.pts(-D, -L, 0, D, L, 5)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(p.width / 2 + 6, 0, 0), top: F.at(0, 0, 3.2) }; },
});
