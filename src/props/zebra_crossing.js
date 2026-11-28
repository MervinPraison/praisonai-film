/* prop: zebra_crossing. White bars across a road; people cross along u (length = the road's width), the bars repeat
   along v. Drawn with the ground. Anchors: start (the -u kerb), end (the +u kerb), centre. */
PM.define('prop', 'zebra_crossing', {
  doc: 'a zebra crossing (white bars across a road)', params: { length: 64, width: 26, bar: 3.2 },
  size: p => [p.length, p.width, .4],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, W = p.width / 2, pl = F.pw(.25);
    let s = '';
    for (let v = -W; v + p.bar <= W + .01; v += 2 * p.bar) s += shape(on(pl, rectUV(-L + 3.5, v, L - 3.5, v + p.bar)), '#f6f3ea', .5);
    return { parts: [F.flat(null, s, [-L, -W, -.5, L, W, .3])], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2; return { start: F.at(-L - 4, 0), end: F.at(L + 4, 0), centre: F.at(0, 0) }; },
});
