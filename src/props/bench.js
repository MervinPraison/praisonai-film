/* prop: bench. A park bench facing +u: slatted seat, slatted back, iron ends. No state.
   Anchors: seat (middle of the seat, at seat height), seat_l / seat_r (two places), front (where to stand). */
PM.define('prop', 'bench', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'a slatted park bench', params: { length: 30, color: 'wood', frame: '#3d3935' },
  size: p => [10, p.length, 16],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.length / 2, wood = pkMat(p.color, WOOD), fr = pkMat(p.frame), it = [];
    for (const v of [-W + 2, W - 2]){
      it.push(F.piece([-4, v - .6, 0, 4, v + .6, 8], F.box(-3.6, v - .5, 0, -2.6, v + .5, 7.6, fr, .8) + F.box(2.6, v - .5, 0, 3.6, v + .5, 7.6, fr, .8)
        + F.box(-4, v - .5, 7, 4, v + .5, 7.8, fr, .8)));
      it.push(F.piece([-4.6, v - .6, 7.8, -3.2, v + .6, 16], F.rod([-3.8, v, 7.8], [-4.6, v, 16], .5, fr, .8)));
    }
    let seat = ''; for (const u of [-3.2, -.9, 1.4]) seat += F.box(u, -W, 7.8, u + 1.9, W, 8.6, wood, .8);
    it.push(F.piece([-4, -W, 7.8, 3.4, W, 8.6], seat));
    let back = ''; for (const w of [10.2, 12.6, 15]) back += F.box(-4.9, -W, w, -4.1, W, w + 1.8, wood, .8);
    it.push(F.piece([-5, -W, 10, -4, W, 16.8], back));
    return { parts: [F.part(null, [-5, -W, 0, 4, W, 16.8], pkSort(it))],
      shadowPts: [F.pts(-4, -W, 0, 4, W, 8.6), F.pts(-5, -W, 10, -4, W, 16.8)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), W = p.length / 2;
    return { seat: F.at(.5, 0, 8.6), seat_l: F.at(.5, W / 2, 8.6), seat_r: F.at(.5, -W / 2, 8.6), front: F.at(11, 0, 0) }; },
});
