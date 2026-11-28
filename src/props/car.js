/* prop: car. A small hatchback facing +u. State: drive (units moved forward along its heading; the wheels turn to
   match), steer (front wheels, degrees), door (the driver's door, on the right / -v side, 0..1), lights (0..1).
   Anchors (they move with the car): front (beside the driver's door), door, handle, seat (driver), top, boot. */
PM.define('prop', 'car', {
  doc: 'a hatchback that drives, steers, opens its door and lights up', params: { color: 'tomato' },
  state: { drive: 0, steer: 0, door: 0, lights: 0 },
  ranges: { drive: [0, 40], steer: [-25, 25] },
  size: [78, 34, 25],
  build(p, st, ctx){
    const a0 = (p.h || 0) * Math.PI / 180, F = pkFrame(Object.assign({}, p, { at: [p.at[0] + st.drive * Math.cos(a0), p.at[1] + st.drive * Math.sin(a0)] }), ctx);
    const m = pkMat(p.color), W = 15, R = 5.3, tyre = matOf('#33302c'), glassC = '#9fc3d3';
    const spin = st.drive / R;
    const lower = rrUV(-38, 3.2, 38, 13.5, 4, 5), cabin = [[-27, 13.5], [12, 13.5], [1.5, 23.5], [-21, 23.5]];
    const ext = (prof, v0, v1) => { const A = on(F.pv(v0), prof), B = on(F.pv(v1), prof);
      return loft(A, B, n => tone(n, m)) + [[v0, -1, A], [v1, 1, B]].map(([v, sg, Q]) => vis(F.N(0, sg, 0)) ? shape(Q, tone(F.N(0, sg, 0), m), 1.1) : '').join('') + hullInk([...A, ...B], 2); };
    const wheel = (u, sg, steer) => {
      const t = steer * Math.PI / 180, ax = [-Math.sin(t) * sg, Math.cos(t) * sg, 0], c = [u, sg * (W - 3.2), R];
      const o = add3(c, mul3(ax, 3.6)), cap = add3(c, mul3(ax, 4.1));
      let s = F.rod(c, o, R, tyre, 1.3) + F.rod(o, cap, 2.6, METAL, .8);
      const fw = [Math.cos(t), Math.sin(t) * sg, 0];
      for (let i = 0; i < 3; i++){ const an = spin + i * 2 * Math.PI / 3, d = add3(mul3(fw, Math.cos(an) * 2.3), [0, 0, Math.sin(an) * 2.3]);
        if (F.vis(...ax)) s += line([F.L3(add3(cap, [0, 0, 0], mul3(ax, .05))), F.L3(add3(cap, d, mul3(ax, .05)))], .7); }
      return s; };
    // the far wheels go first; the near ones, the body and the door sort among themselves (boxes beside the body)
    const it = [], nearS = F.vis(0, 1, 0) ? 1 : -1;
    let far = '';
    for (const [u, steer] of [[24, st.steer], [-24, 0]]){ far += wheel(u, -nearS, steer);
      it.push(F.piece([u - R, nearS > 0 ? W : -W - .9, 0, u + R, nearS > 0 ? W + .9 : -W, 2 * R], wheel(u, nearS, steer))); }
    let body = ext(lower, -W, W) + ext(cabin, -W + 2, W - 2);
    // glass: windscreen, rear window, side windows; the doors' seams
    const ws = norm([10, 0, 10.5]), rw = norm([-10, 0, 6]);
    body += F.poly([[11.1, -W + 4, 14.5], [11.1, W - 4, 14.5], [2.2, W - 4.5, 22.8], [2.2, -W + 4.5, 22.8]].map(q => add3(q, mul3(ws, .08))), glassC, 1, ws);
    body += F.poly([[-26.2, W - 4, 14.6], [-26.2, -W + 4, 14.6], [-21.2, -W + 4.5, 22.6], [-21.2, W - 4.5, 22.6]].map(q => add3(q, mul3(rw, .08))), glassC, 1, rw);
    for (const sg of [1, -1]){ const v = sg * (W - 1.95), win = [[-25, 14.6], [9.6, 14.6], [1.4, 22.6], [-20.2, 22.6]];
      if (!F.vis(0, sg, 0)) continue;
      body += shape(on(F.pv(v), win), glassC, 1) + line(on(F.pv(v + sg * .05), [[-6, 14.6], [-6, 22.6]]), 1.6);
      body += line(on(F.pv(sg * (W + .05)), [[-6, 4.5], [-6, 13.5]]), .7) + line(on(F.pv(sg * (W + .05)), [[10, 4.5], [10, 13.5]]), .7);
      body += shape(on(F.pv(sg * (W + .06)), rectUV(-4.5, 11, -1.5, 11.8)), '#3a3632', .5);
      for (const u of [24, -24]) body += fill(pd(on(F.pv(sg * (W + .05)), arcUV(u, R, R + 1.2, 0, 180, 10))), '#2a2420'); }
    const lit = st.lights;
    if (F.vis(1, 0, 0)) for (const sg of [1, -1]) body += shape(on(F.pu(38.1), ellUV(sg * (W - 4.5), 10, 2.4, 1.6, 14)), pkLit(lit, '#f4f1e4', '#fff3a0'), .9)
      + shape(on(F.pu(38.1), rectUV(-5, 5.5, 5, 7.5)), '#3a3632', .7);
    if (F.vis(-1, 0, 0)) for (const sg of [1, -1]) body += shape(on(F.pu(-38.1), rectUV(sg * (W - 6) - 2, 9, sg * (W - 6) + 2, 11.5)), pkLit(lit, '#c0392b', '#ff5a3c'), .9);
    const beam = lit > 0 ? `<g opacity="${(.3 * lit).toFixed(3)}">${fill(pd(on(F.pw(.3), [[38, -W + 1], [62, -W - 6], [62, W + 6], [38, W - 1]])), PK_GLOW)}</g>` : '';
    // the driver's door (right, -v side), hinged at its front edge
    const k = st.door, a = k * 70 * Math.PI / 180, outline = [[-6, 4], [10, 4], [10, 14.6], [2, 22.6], [-6, 22.6]];
    const swing = ([u, w]) => [10 - (10 - u) * Math.cos(a), -W - .3 - (10 - u) * Math.sin(a), w];
    let door = '';
    if (k > .01){
      if (F.vis(0, -1, 0)) body += shape(on(F.pv(-W - .1), outline.slice(0, 3).concat([[-6, 14.6]])), '#2a2420', .8);
      const Q = outline.map(swing), n = [-Math.sin(a), -Math.cos(a), 0];
      door = F.poly(Q, m, 1.1, n) + F.poly(Q.slice().reverse(), matOf('#8a847c'), 1.1, mul3(n, -1));
      door += shape([[-5, 14.8], [9.4, 14.8], [1.8, 21.8], [-5, 21.8]].map(swing).map(F.L3), glassC, .9);
      const du = Q.map(q => q[0]), dv = Q.map(q => q[1]);
      it.push(F.piece([Math.min(...du), Math.min(...dv) - .2, 4, Math.max(...du), -W - .25, 22.6], door));
    }
    it.push(F.piece([-38, -W, 3.2, 38, W, 23.5], body));
    const parts = [F.flat('beam', beam, [38, -W - 6, -.5, 62, W + 6, .3]),
      F.part(null, [-38.5, -W - 1.5 - 16 * Math.sin(a), 0, 38.5, W + 1.5, 23.6], far + pkSort(it))];
    return { parts, shadowPts: [[...F.pts(-38, -W, 0, 38, W, 13.5), ...F.pts(-21, -W + 2, 23.5, 1.5, W - 2, 23.5)]] };
  },
  anchors(p, st, ctx){
    const a0 = (p.h || 0) * Math.PI / 180, F = pkFrame(Object.assign({}, p, { at: [p.at[0] + st.drive * Math.cos(a0), p.at[1] + st.drive * Math.sin(a0)] }), ctx);
    return { front: F.at(0, -26, 0), door: F.at(2, -15, 12), handle: F.at(-3, -15.6, 11.4), seat: F.at(-4, -7, 9), top: F.at(-9, 0, 23.5), boot: F.at(-46, 0, 0) };
  },
});
