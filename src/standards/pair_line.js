/* standard pair_line (docs/gaps.md Z2g): two people talking (paired as the edit pairs a line: its to:, else the nearest
   other within 4 heights) are never split by a prop: not on the line between their faces, and not drawn between them
   in most of the views the edit tries for a pair (pairViews: the two-shot square to their line, inward): a tall part nearer
   the camera than the farther of the two, between them on screen, over most of their height. A stop the pair talks at
   that is split moves to the nearest spot that is not, or is kept and noted (tea-time 22.44 s: the cat walked to the
   fridge and the fridge split it from Nana). The edit's rule split_by judges the same on a camera. */
PM.define('standard', 'pair_line', {
  doc: 'two people talking are never split by a prop, on the line between them or in the edit\'s pair views',
  order: 60,
  applies: (b, W) => !!PM.film.std.stopOf(b, W),
  splits(W, id, q, o, oq){
    const S = PM.film.std, a = W.actors[id], b = W.actors[o];
    const A = [q[0], q[1], W.base + a.H * .7], B = [oq.x, oq.y, W.base + b.H * .7 - (oq.sit || 0) * b.H * .25];
    const on = (p, x, y) => x > p.box[0][0] - 3 && x < p.box[1][0] + 3 && y > p.box[0][1] - 3 && y < p.box[1][1] + 3;   // the seat one sits on (its back), the thing one stands at
    const seat = new Set(S.parts(W).filter(p => on(p, oq.x, oq.y) || on(p, q[0], q[1])).map(p => p.id));
    const eye = Math.max(A[2], B[2]), parts = S.parts(W).filter(p => p.box[1][2] >= eye && !seat.has(p.id));
    const d = [B[0] - A[0], B[1] - A[1], B[2] - A[2]], n = Math.hypot(...d);
    let k = parts.some(p => { const [lo, hi] = p.box, m = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
      return S.rayHits(A, d.map(x => x / n), p.box) && S.dot([m[0] - A[0], m[1] - A[1], m[2] - A[2]], d) / n < n; }) ? 1 : 0;   // on the line between them, not past them
    if (k) return 1;                                                                         // the line between their faces is crossed
    const rA = a.H * .15, rB = b.H * .15, vs = S.pairViews(W, q, [oq.x, oq.y]);
    for (const v of vs){ const xa = S.dot(A, v.R), xb = S.dot(B, v.R), [L, R] = xa < xb ? [xa + rA, xb - rB] : [xb + rB, xa - rA];
      if (R - L < 1) continue;
      const far = Math.min(S.dot(A, v.V), S.dot(B, v.V)), y0 = Math.min(S.dot([A[0], A[1], W.base], v.U), S.dot([B[0], B[1], W.base], v.U));
      const y1 = Math.max(S.dot([A[0], A[1], W.base + a.H], v.U), S.dot([B[0], B[1], W.base + b.H], v.U));
      for (const p of parts){ const [lo, hi] = p.box, m = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
        if (S.dot(m, v.V) <= far + 2) continue;                                              // behind them both: the background
        const c = [0, 1].flatMap(i => [0, 1].flatMap(j => [0, 1].map(kk => [p.box[i][0], p.box[j][1], p.box[kk][2]])));
        const xs = c.map(x => S.dot(x, v.R)), ys = c.map(x => S.dot(x, v.U));
        if (Math.min(Math.max(...xs), R) - Math.max(Math.min(...xs), L) > 1 && (Math.min(Math.max(...ys), y1) - Math.max(Math.min(...ys), y0)) / Math.max(1e-6, y1 - y0) > .6){ k++; break; } } }
    return S.fault(k, vs.length); },
  score(W, id, q, with_){ const S = PM.film.std, t = S.knownT(W), me = PM.get('standard', 'pair_line');
    return with_.reduce((n, o) => { const oq = W.at(t).poses[o]; return oq && !oq.off ? n + me.splits(W, id, q, o, oq) : n; }, 0); },
  adjust(b, W){
    const S = PM.film.std, me = PM.get('standard', 'pair_line'), E = S.stopOf(b, W), with_ = S.talkAt(b, W, E);
    if (!with_.length) return;
    const from = S.fromOf(b, W, E), sc = q => me.score(W, W.who, q, with_);
    if (!sc(E)) return;
    const q = S.nearest(W, W.who, E, from, sc, { b, name: 'pair_line', atProp: !!S.propOf(W, b.params.to), reach: S.small(W, W.who) ? S.tallest(W) * .9 : null });
    if (!q){ b.note('pair_line', `kept: a prop splits ${W.who} from ${with_.join(', ')} at [${E.map(v => v.toFixed(0))}] and no clean spot is in reach`); return; }
    b.params = Object.assign({}, b.params, { to: q });
    b.note('pair_line', `stops at [${q.map(v => v.toFixed(0))}], not [${E.map(v => v.toFixed(0))}]: a prop split the pair`); },
});
PM.film.std.checks.push({ name: 'pair_line', applies: (b, W) => PM.get('standard', 'pair_line').applies(b, W), score: (b, W, q) => { const S = PM.film.std, w = S.talkAt(b, W, S.stopOf(b, W)); return w.length ? PM.get('standard', 'pair_line').score(W, W.who, q, w) : 0; } });
