/* prop: fridge. A tall fridge-freezer facing +u; the fridge door (lower) is hinged on its right (-v) side and opens
   with state door 0..1 to show lit shelves with food. Anchors: front, handle, inside (a shelf), top. */
PM.define('prop', 'fridge', {
  doc: 'a fridge-freezer whose door opens', params: { color: '#f2f4f2', width: 16, height: 34 },
  state: { door: 0 },
  size: p => [16, p.width, p.height],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, H = p.height, m = pkMat(p.color), sp = H * .68, a = st.door * 105 * Math.PI / 180, it = [];
    let b = F.box(-7, -W, 0, 7, W, H, m, 1.3);
    if (st.door > .01 && F.vis(1, 0, 0)){
      b += shape(on(F.pu(7.06), rectUV(-W + .9, .9, W - .9, sp - .6)), '#fffbe8', 1);
      for (const w of [6, 12, 18]) b += shape([[7.07, -W + .9, w], [7.07, W - .9, w], [3, W - .9, w], [3, -W + .9, w]].map(F.L3), '#e8eef0', .6);
      b += F.box(2, -W + 2, 6, 6, -W + 5, 9, PALS.tomato, .7) + F.cyl(4.5, 2, 12, 16.5, 1.4, PALS.mint, .7) + F.box(2.5, W - 6, 18, 6.4, W - 2, 19.6, PALS.mustard, .7);
    }
    it.push(F.piece([-7, -W, 0, 7, W, H], b));
    // freezer door (fixed) above, fridge door (swinging) below; both stand proud of the body by 1.6
    let fz = F.box(7, -W, sp + .3, 8.6, W, H, m, 1.1) + F.box(8.6, W - 2.4, sp + 2, 9.4, W - 1.6, sp + 7, METAL, .6);
    it.push(F.piece([7, -W, sp + .3, 9.4, W, H], fz));
    const w = 2 * W, pt = (d, z) => [7.05 + d * Math.sin(a), -W + d * Math.cos(a), z];
    const q = [pt(0, .3), pt(w, .3), pt(w, sp - .3), pt(0, sp - .3)], nn = norm(cross(sub(q[1], q[0]), [0, 0, 1]));
    let d = F.slab(q, nn, 1.6, m, 1.1) + F.rod(add3(pt(w - 1.6, sp - 10), mul3(nn, 2.3)), add3(pt(w - 1.6, sp - 3), mul3(nn, 2.3)), .45, METAL, .6);
    const ps = [...q, ...q.map(x => add3(x, mul3(nn, 2.6)))], us = ps.map(x => x[0]), vs = ps.map(x => x[1]);
    it.push(F.piece([Math.max(7.02, Math.min(...us)), Math.min(...vs), 0, Math.max(...us), Math.max(...vs), sp], d));
    return { parts: [F.part(null, [-7, -W, 0, Math.max(9.4, ...us), Math.max(W, ...vs), H], pkSort(it))], shadowPts: [F.pts(-7, -W, 0, 8.6, W, H)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), W = p.width / 2, sp = p.height * .68, a = st.door * 105 * Math.PI / 180, d = 2 * W - 1.6;
    return { front: F.at(17, -2, 0), handle: F.at(7.05 + d * Math.sin(a) + 2.3 * Math.cos(a), -W + d * Math.cos(a) - 2.3 * Math.sin(a), sp - 6.5),
      inside: F.at(4, 0, 13), top: F.at(0, 0, p.height) }; },
});
