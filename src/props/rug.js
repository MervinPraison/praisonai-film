/* prop: rug. A flat rug (rect or oval) with a border and a simple pattern; drawn with the floor. Anchors: centre. */
PM.define('prop', 'rug', {
  doc: 'a patterned rug', params: { length: 40, width: 26, shape: 'rect', color: '#c96a4f', border: '#f4b829' },
  size: p => [p.length, p.width, .3],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), a = p.length / 2, b = p.width / 2, pl = F.pw(.15), pl2 = F.pw(.2);
    const out = p.shape === 'oval' ? ellUV(0, 0, a, b, 36) : rrUV(-a, -b, a, b, 1.5, 3), inn = p.shape === 'oval' ? ellUV(0, 0, a - 2.5, b - 2.5, 36) : rectUV(-a + 2.5, -b + 2.5, a - 2.5, b - 2.5);
    let s = shape(on(pl, out), p.border, 1) + shape(on(pl2, inn), p.color, .8);
    for (const k of [-1, 0, 1]) s += shape(on(pl2, [[k * a * .4, -b * .35], [k * a * .4 + 3.5, 0], [k * a * .4, b * .35], [k * a * .4 - 3.5, 0]]), p.border, .6);
    if (p.shape !== 'oval') for (let v = -b + 1; v <= b - .9; v += 1.6) for (const sg of [-1, 1]) s += line([F.at(sg * a, v, .15), F.at(sg * (a + 1.2), v, .15)], .45);
    return { parts: [F.flat(null, s, [-a - 1.2, -b, -.5, a + 1.2, b, .2])], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { centre: F.at(0, 0, .2) }; },
});
