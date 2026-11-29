/* prop: house. A cottage with a front door (state door 0 closed .. 1 open, hinged on its left, opening outward),
   two front windows, side windows, a back door and a gable roof with a chimney. Generalised from src/world.js.
   Parts: body, roof, door. Anchors: front (on the doorstep), door (the doorway centre), handle, top (roof ridge). */
PM.define('prop', 'house', {
  doc: 'a cottage with a front door that opens', params: { width: 70, depth: 50, wall: 47, door_w: 16, door_h: 32, door_at: 3,
    color: null, roof: 'cobalt', door_color: 'mustard' },
  state: { door: 0 },
  size: p => [p.depth + 12, p.width + 10, p.wall + 37],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, D = p.depth / 2, Hw = p.wall, wallM = pkMat(p.color, PK.wall), roofM = pkMat(p.roof);
    const dv0 = p.door_at - p.door_w / 2, dv1 = p.door_at + p.door_w / 2, dh = p.door_h, glass = PK.glass;
    let b = F.box(-D, -W, 0, D, W, Hw, wallM, 1.3);
    if (F.vis(1,0,0)){
      const pl = F.pu(D + .1), pl2 = F.pu(D + .2);
      b += shape(on(pl, rectUV(dv0, 0, dv1, dh)), '#3b302a', 1.4);
      for (const [ya, yb] of [[-W + 6, -W + 19], [W - 19, W - 6]]){ const za = 17, zb = 31, zm = (za + zb) / 2;
        b += shape(on(pl, rectUV(ya, za, yb, zb)), glass, 1.4) + line(on(pl2, [[(ya + yb) / 2, za], [(ya + yb) / 2, zb]]), 1)
          + line(on(pl2, [[ya, zm], [yb, zm]]), 1) + fill(pd(on(pl2, [[ya + 1.5, zb - 2], [ya + 5, zb - 2], [ya + 1.5, za + 4]])), '#ffffff', 'opacity=".4"');
        b += shape(on(pl, rectUV(ya - 1, za - 1.6, yb + 1, za)), wallM.d, .9); }
      b += shape(on(pl, rectUV(dv0 - 2, dh, dv1 + 2, dh + 2.2)), wallM.d, 1);
    }
    for (const sg of [1, -1]) if (F.vis(0, sg, 0)){ const pl = F.pv(sg * (W + .1)), u0 = -D + 12, u1 = -D + 30;
      b += shape(on(pl, rectUV(u0, 17, u1, 31)), glass, 1.4) + line(on(F.pv(sg * (W + .2)), [[(u0 + u1) / 2, 17], [(u0 + u1) / 2, 31]]), 1); }
    if (F.vis(-1,0,0)) b += shape(on(F.pu(-D - .1), rectUV(-W + 20, 0, -W + 36, 26)), pkMat(p.door_color).m, 1.3);

    // roof: gable ends, back slope, chimney, front slope with courses
    const e0 = -D - 6, e1 = D + 6, rz = Hw + 24, ez = Hw - 2;
    let r = '';
    for (const sg of [-1, 1]){ const v = sg * W, tri = [[e0, v, ez], [e1, v, ez], [0, v, rz]];
      if (F.vis(0, sg, 0)) r += F.poly(tri, wallM, 1.2, [0, sg, 0]) + shape(on(F.pv(v + sg * .1), ellUV(0, Hw + 9, 3.4, 3.4, 14)), glass, 1); }
    const back = [[e0, -W, ez], [0, -W, rz], [0, W, rz], [e0, W, ez]], front = [[e1, -W, ez], [e1, W, ez], [0, W, rz], [0, -W, rz]];
    const nB = norm([-(rz - ez), 0, -e0]), nF = norm([rz - ez, 0, e1]);
    const chim = F.box(-D + 8, W - 22, Hw + 12, -D + 16, W - 14, Hw + 34, PK.brick, 1.2) + F.box(-D + 7, W - 23, Hw + 34, -D + 17, W - 13, Hw + 36.5, DARK, 1);
    r += F.poly(back, roofM, 1.4, nB) + (F.vis(...nB) ? chim : '');
    if (F.vis(...nF)) r += F.poly(front, roofM, 1.4, nF) + [1,2,3].map(i => line([F.at(e1 - e1 * i / 4, -W, ez + (rz - ez) * i / 4), F.at(e1 - e1 * i / 4, W, ez + (rz - ez) * i / 4)], .8)).join('');
    if (!F.vis(...nB)) r += chim;
    r += hullInk([...back, ...front].map(F.L3), 2.6);

    const a = st.door * 95 * Math.PI / 180, dw = p.door_w, uu = [Math.sin(a), -Math.cos(a), 0], p0 = [D + .2, dv1, 0];
    const q = [p0, add3(p0, mul3(uu, dw)), add3(p0, mul3(uu, dw), [0, 0, dh]), add3(p0, [0, 0, dh])];
    const n = norm(cross(uu, [0, 0, 1])).map(v => -v), nW = F.N(...n);
    let dl = F.slab(q, n, 1.4, pkMat(p.door_color), 1.2);
    dl += F.ball(add3(p0, mul3(uu, dw - 2.5), [0, 0, 15], mul3(vis(nW) ? n : n.map(v => -v), 1.8)), .9, METAL, .8);
    const qu = q.map(x => x[0]), qv = q.map(x => x[1]);
    return {
      parts: [F.flat('step', shape(on(F.pw(.06), rectUV(D, dv0 - 3, D + 5, dv1 + 3)), PK.stone.m, .9)), F.part('body', [-D, -W, 0, D, W, Hw], b), F.part('roof', [e0, -W, ez, e1, W, Hw + 36.5], r, { outline: [...back, ...front].map(F.L3).concat(F.pts(-D + 7, W - 23, Hw + 12, -D + 17, W - 13, Hw + 36.5)) }),   // the gable's drawn outline (its box's top is far above the slope at the eaves): the feet rule, P66
        F.part('door', [Math.min(...qu) - .1, Math.min(...qv) - 1.5, 0, Math.max(...qu) + 1.5, Math.max(...qv) + 1.5, dh], dl)],
      shadowPts: [[[-D, -W, 0], [D, -W, 0], [D, W, 0], [-D, W, 0], [e0, -W - 5, ez], [e1, -W - 5, ez], [e1, W + 5, ez], [e0, W + 5, ez], [0, -W - 5, rz], [0, W + 5, rz]].map(F.L3)],
    };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), D = p.depth / 2, a = st.door * 95 * Math.PI / 180;
    return { front: F.at(D + 12, p.door_at, 0), door: F.at(D, p.door_at, p.door_h / 2),
      handle: F.at(D + .2 + (p.door_w - 2.5) * Math.sin(a), p.door_at + p.door_w / 2 - (p.door_w - 2.5) * Math.cos(a), 15),
      top: F.at(0, 0, p.wall + 24) }; },
});
