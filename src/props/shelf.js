/* prop: shelf. A bookcase open to the front (+u) with three shelves of books (a seeded mix of colours and heights).
   No state. Anchors: front, top, book (a book on the middle shelf). */
PM.define('prop', 'shelf', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'a bookcase full of books', params: { width: 26, height: 34, depth: 8, color: 'walnut', seed: 3 },
  size: p => [p.depth, p.width, p.height],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, H = p.height, D = p.depth / 2, m = pkMat(p.color, PK.walnut), t = .9;
    const cols = ['#ef6a4c', '#76a0e2', '#f4b829', '#93d3b0', '#f3a6bb', '#fbfaf3', '#55504a'], it = [];
    const boards = [0, H * .34, H * .66, H - t];                       // bottom of each board
    it.push(F.piece([-D, -W, 0, -D + t, W, H], F.box(-D, -W, 0, -D + t, W, H, m, 1)));
    for (const sg of [-1, 1]) it.push(F.piece([-D, sg > 0 ? W - t : -W, 0, D, sg > 0 ? W : -W + t, H], F.box(-D, sg > 0 ? W - t : -W, 0, D, sg > 0 ? W : -W + t, H, m, 1)));
    boards.forEach(w => it.push(F.piece([-D + t, -W + t, w, D, W - t, w + t], F.box(-D + t, -W + t, w, D, W - t, w + t, m, .8))));
    let i = 0;
    for (let r = 0; r < 3; r++){
      const w0 = boards[r] + t, room = boards[r + 1] - w0; let v = -W + t + .2, books = '';
      while (v < W - t - 1.2){
        const bw = .9 + setHash(i, p.seed) * .9, bh = room * (.62 + .3 * setHash(i, p.seed + 1)), c = pkMat(cols[Math.floor(setHash(i, p.seed + 2) * cols.length)]);
        if (setHash(i, 11) > .88){ v += .8; i++; continue; }
        books += F.box(-D + t + .3, v, w0, D - 1, Math.min(v + bw, W - t), w0 + bh, c, .6); v += bw + .05; i++;
      }
      it.push(F.piece([-D + t + .3, -W + t, w0, D - 1, W - t, boards[r + 1]], books));
    }
    return { parts: [F.part(null, [-D, -W, 0, D, W, H], pkSort(it))], shadowPts: [F.pts(-D, -W, 0, D, W, H)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), D = p.depth / 2;
    return { front: F.at(D + 11, 0, 0), top: F.at(0, 0, p.height), book: F.at(D - 1, 0, p.height * .34 + 3) }; },
});
