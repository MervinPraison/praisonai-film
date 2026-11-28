/* prop: stepping_stones. Flat stones every `gap` units along a path through world points [[x, y], ...]
   (`points`; `at` is ignored). Drawn with the ground. Anchors: start, end, mid. */
PM.define('prop', 'stepping_stones', {
  doc: 'a path of flat stepping stones', params: { points: [[0, 0], [40, 0]], gap: 9.5, color: '#e8e1cf' },
  size: [10, 10, 1],
  build(p, st, ctx){
    const path = makePath(p.points), z = (ctx.base || 0) + .25, m = pkMat(p.color);
    let s = '';
    for (let d = 4, i = 0; d < path.len - 4; d += p.gap, i++){ const [x, y] = path.at(d);
      s += shape(on(PZ(z), ellUV(x, y, 3.8 + setHash(i) * .5, 3.4, 14)), m.l, .9); }
    const xs = p.points.map(q => q[0]), ys = p.points.map(q => q[1]);
    return { parts: [{ id: p.id, prop: p.id, flat: true, svg: s, box: [[Math.min(...xs), Math.min(...ys), z - .5], [Math.max(...xs), Math.max(...ys), z]] }], shadowPts: [] };
  },
  anchors(p, st, ctx){ const path = makePath(p.points), z = ctx.base || 0, m = path.at(path.len / 2);
    return { start: [...p.points[0], z], end: [...p.points[p.points.length - 1], z], mid: [m[0], m[1], z] }; },
});
