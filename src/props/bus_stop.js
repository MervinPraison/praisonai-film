/* prop: bus_stop. A shelter open to the front (+u): a glass back and side, a roof, a bench, and a sign on a pole.
   No state. Anchors: seat (the bench), front (the kerb in front), sign. */
PM.define('prop', 'bus_stop', {
  doc: 'a bus shelter with a bench and a sign', params: { color: '#3d4a5c', sign: 'BUS' },
  size: [18, 62, 46],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), W = 24, it = [];
    const pane = (q, n) => F.vis(...n) ? `<g opacity=".55">${shape(q.map(F.L3), tone(F.N(...n), CLEAR), .9)}</g>` : '';
    const post = (u, v) => F.piece([u - .7, v - .7, 0, u + .7, v + .7, 38], F.box(u - .7, v - .7, 0, u + .7, v + .7, 38, m, .9));
    it.push(post(-7, -W), post(-7, W), post(6, -W), post(6, W));
    it.push(F.piece([-7.6, -W, 2, -7, W, 36], pane([[-7.3, -W, 3], [-7.3, W, 3], [-7.3, W, 35], [-7.3, -W, 35]], [1, 0, 0]) + pane([[-7.3, W, 3], [-7.3, -W, 3], [-7.3, -W, 35], [-7.3, W, 35]], [-1, 0, 0])));
    it.push(F.piece([-7, -W - .3, 2, 6, -W + .3, 36], pane([[-7, -W, 3], [6, -W, 3], [6, -W, 35], [-7, -W, 35]], [0, 1, 0]) + pane([[6, -W, 3], [-7, -W, 3], [-7, -W, 35], [6, -W, 35]], [0, -1, 0])));
    it.push(F.piece([-6.4, -W + 3, 0, -2, W - 3, 8.4], F.box(-6.4, -W + 3, 7.4, -2.4, W - 3, 8.4, WOOD, .8) + F.box(-5, -W + 4, 0, -4, -W + 5, 7.4, m, .7) + F.box(-5, W - 5, 0, -4, W - 4, 7.4, m, .7)));
    it.push(F.piece([-9, -W - 2, 38, 9, W + 2, 40.5], F.box(-9, -W - 2, 38, 9, W + 2, 40.5, m, 1.2)));
    const sv = W + 6;
    let sign = F.rod([3, sv, 0], [3, sv, 40], .7, m, 1) + F.cyl(3, sv, 38.5, 40.5, 1.5, m, .8);
    const dn = F.vis(1, 0, 0) ? 1 : -1;
    sign += shape(on(F.pu(3 + dn * .9), ellUV(sv, 44, 4.4, 4.4, 24)), '#e2483d', 1.2) + shape(on(F.pu(3 + dn * 1), ellUV(sv, 44, 3.2, 3.2, 24)), '#fffaf0', .8);
    sign += F.text(3 + dn * 1.1, sv, 43.1, p.sign, 2.2, [dn, 0, 0]);
    it.push(F.piece([2, sv - 4.4, 0, 4, sv + 4.4, 48.4], sign));
    return { parts: [F.part(null, [-9, -W - 2, 0, 9, sv + 4.4, 48.4], pkSort(it))],
      shadowPts: [F.pts(-9, -W - 2, 38, 9, W + 2, 40.5), F.pts(-7.4, -W, 0, -7, W, 36)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { seat: F.at(-4.4, 0, 8.4), front: F.at(14, 0, 0), sign: F.at(3, 30, 44) }; },
});
