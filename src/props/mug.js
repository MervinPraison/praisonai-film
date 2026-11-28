/* prop: mug. A mug of tea (about 10 cm tall) with a handle on its right (-v); state steam 0..1 (curls above it,
   moving with ctx.t). Anchors: handle, top. Put it on something with atop: 'table'. */
PM.define('prop', 'mug', {
  doc: 'a mug of tea that steams', params: { color: 'tomato', drink: '#8a5a3c' },
  state: { steam: 0 },
  size: [3, 4, 2.2],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), r = 1.05, h = 2;
    const A = F.ring(0, 0, 0, r * .92, r * .92, 18), B = F.ring(0, 0, h, r, r, 18);
    let s = shape(on(F.pw(.01), ellUV(.2, .1, 1.3, 1.2, 16)), PM.draw.shadowColor(), 0);
    const cup = openShell(A, B, n => tone(n, m), fill(pd(F.ring(0, 0, h - .35, r * .9, r * .9, 18)), p.drink)) + hullInk([...A, ...B], 1) + ink(pd(B), .7);
    const handle = F.rod([0, -r, 1.6], [0, -r - .8, 1.4], .2, m, .6) + F.rod([0, -r - .8, 1.4], [0, -r - .8, .6], .2, m, .6) + F.rod([0, -r - .8, .6], [0, -r, .45], .2, m, .6);
    s += F.vis(0, -1, 0) ? cup + handle : handle + cup;
    let steam = '';
    if (st.steam > .02) for (let i = 0; i < 2; i++){ const k = ((ctx.t || 0) * .6 + i / 2) % 1, pts = [];
      for (let j = 0; j <= 6; j++){ const z = h + .5 + j * .45 + k * 1.2; pts.push(F.at(Math.sin(j * 1.3 + i * 2 + k * 6) * .35, (i - .5) * .5, z)); }
      steam += `<g opacity="${(st.steam * (1 - k * .8)).toFixed(3)}">${PM.draw.ink(pd(pts, false), .55, '#ffffff')}</g>`; }
    return { parts: [F.part(null, [-r, -r - 1, 0, r, r, h], s), F.part('steam', [-r, -r, h, r, r, h + 5], steam)], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { handle: F.at(0, -1.85, 1), top: F.at(0, 0, 2) }; },
});
