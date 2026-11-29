/* standard small_animal_off_tops (docs/gaps.md Z2f): a cat, dog or bird is never drawn standing on a table, counter or
   seat unless the action puts it there (to: table.top). On the floor just behind a piece of furniture, as a camera sees
   it, its feet are drawn inside the furniture's outline and it reads as standing on the top (tea-time 2.4 s: the cat by
   the table). A stop where most of the edit's views of the animal (singleViews round its facing) draws it so moves to
   the nearest spot where none does, or is kept and noted. The edit's rule overlaps_on judges the same on a camera. */
PM.define('standard', 'small_animal_off_tops', {
  doc: 'a small animal never stops where a camera draws it on a furniture top (unless the action puts it up there)',
  order: 50,
  applies: (b, W) => !!PM.film.std.stopOf(b, W) && PM.film.std.small(W, W.who) && !((W.pose && W.pose.alt) > 1),
  hull(pts, p){ const h = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]), cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], up = []; for (const x of h){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], x) <= 0) lo.pop(); lo.push(x); }
    for (const x of [...h].reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], x) <= 0) up.pop(); up.push(x); }
    const H = lo.slice(0, -1).concat(up.slice(0, -1)); return H.length > 2 && H.every((a, k) => cr(a, H[(k + 1) % H.length], p) >= 0); },
  // 1 when most of the edit's views of an animal at q facing h draw its feet inside the outline of a top nearer the camera
  // (a table, counter or seat: under 3/4 of the tallest person) that it does not stand on
  onTops(W, q, h){
    const S = PM.film.std, me = PM.get('standard', 'small_animal_off_tops'), ft = [q[0], q[1], W.base], tall = S.tallest(W);
    const parts = S.parts(W).filter(p => p.box[1][2] - p.box[0][2] >= 1.5 && p.box[1][2] < W.base + tall * .75
      && !(q[0] > p.box[0][0] - 2 && q[0] < p.box[1][0] + 2 && q[1] > p.box[0][1] - 2 && q[1] < p.box[1][1] + 2));
    const vs = S.singleViews(W, q, h); return S.fault(vs.filter(v => { const pr = x => [S.dot(x, v.R), S.dot(x, v.U)], f = pr(ft);
      return parts.some(p => S.dot([(p.box[0][0] + p.box[1][0]) / 2, (p.box[0][1] + p.box[1][1]) / 2, ft[2]], v.V) > S.dot(ft, v.V)
        && me.hull([0, 1].flatMap(i => [0, 1].flatMap(j => [0, 1].map(k => pr([p.box[i][0], p.box[j][1], p.box[k][2]])))), f)); }).length, vs.length); },
  adjust(b, W){
    const S = PM.film.std, me = PM.get('standard', 'small_animal_off_tops'), E = S.stopOf(b, W), from = S.fromOf(b, W, E);
    const sc = q => me.onTops(W, q, S.headingAt(b, W, q, from));
    if (!sc(E)) return;
    const q = S.nearest(W, W.who, E, from, sc, { b, name: 'small_animal_off_tops', reach: S.tallest(W) * .9 });   // as far as a person would go: a cat's own height is a step
    if (!q){ b.note('small_animal_off_tops', `kept: ${W.who} is drawn on a top at [${E.map(v => v.toFixed(0))}] and no clean spot is in reach`); return; }
    b.params = Object.assign({}, b.params, { to: q });
    b.note('small_animal_off_tops', `stops at [${q.map(v => v.toFixed(0))}], not [${E.map(v => v.toFixed(0))}]: drawn on a top`); },
});
PM.film.std.checks.push({ name: 'small_animal_off_tops', applies: (b, W) => PM.get('standard', 'small_animal_off_tops').applies(b, W), score: (b, W, q) => { const S = PM.film.std, E = S.stopOf(b, W), from = S.fromOf(b, W, E); return PM.get('standard', 'small_animal_off_tops').onTops(W, q, S.headingAt(b, W, q, from)); } });
