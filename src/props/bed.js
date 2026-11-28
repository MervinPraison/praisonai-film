/* prop: bed. A double bed, head at -u: frame, mattress, headboard, two pillows and a duvet; state cover 0..1
   (1 = pulled up, 0 = turned back). Anchors: lie (the head on the pillow), seat (the edge, right side), front
   (standing at the right side), foot. */
PM.define('prop', 'bed', {
  doc: 'a double bed with a duvet that turns back', params: { length: 38, width: 28, color: 'walnut', duvet: '#f3a6bb' },
  state: { cover: 1 },
  size: p => [p.length, p.width, 17],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, W = p.width / 2, fr = pkMat(p.color, PK.walnut), sheet = matOf('#fbfaf3'), du = pkMat(p.duvet), it = [];
    it.push(F.piece([-L, -W, 0, L, W, 5], F.box(-L + 1.5, -W, 1, L, W, 5, fr, 1.1) + F.box(L - 1.5, -W, 0, L, -W + 1.5, 1, fr, .6) + F.box(L - 1.5, W - 1.5, 0, L, W, 1, fr, .6)));
    it.push(F.piece([-L, -W, 0, -L + 1.5, W, 17], F.box(-L, -W, 0, -L + 1.5, W, 17, fr, 1.1)));
    it.push(F.piece([-L + 1.5, -W + .5, 5, L - .5, W - .5, 8.6], F.box(-L + 1.5, -W + .5, 5, L - .5, W - .5, 8.6, sheet, 1)));
    let pil = ''; for (const v of [-W / 2, W / 2]) pil += F.box(-L + 2.5, v - 5.6, 8.6, -L + 9, v + 5.6, 10.6, matOf('#fffaf0'), .9);
    it.push(F.piece([-L + 2.5, -W + 1, 8.6, -L + 9, W - 1, 10.6], pil));
    const u0 = lerp(L - 14, -L + 10, st.cover);
    let cv = F.box(u0, -W, 5.6, L, W, 9.4, du, 1.1);
    if (st.cover < .97) cv += F.box(u0 - 4, -W + .2, 9.4, u0, W - .2, 10.2, matOf(mix(du.l, '#ffffff', .35)), .8);
    it.push(F.piece([u0 - 4, -W, 8.6, L, W, 10.2], cv));
    return { parts: [F.part(null, [-L, -W, 0, L, W, 17], pkSort(it))], shadowPts: [F.pts(-L, -W, 0, L, W, 9.4), F.pts(-L, -W, 0, -L + 1.5, W, 17)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2, W = p.width / 2;
    return { lie: F.at(-L + 6, -W / 2, 10.6), seat: F.at(2, -W + 2, 9.4), front: F.at(2, -W - 8, 0), foot: F.at(L + 8, 0, 0) }; },
});
