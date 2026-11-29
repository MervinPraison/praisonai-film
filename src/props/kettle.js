/* prop: kettle. An electric kettle (about 25 cm tall): a rounded body, a spout to the front (+u), a handle at the
   back, a lid and a base. State: power 0..1 (a little light), steam 0..1 (puffs from the spout, moving with ctx.t).
   Anchors: handle, spout, top. Put it on something with atop: 'counter'. */
PM.define('prop', 'kettle', {
  doc: 'an electric kettle that boils and steams', params: { color: 'cobalt' },
  state: { power: 0, steam: 0 },
  size: [7, 6, 6],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), prof = [[1.9, .35], [2.4, .9], [2.5, 2.2], [2.2, 3.6], [1.6, 4.4], [1.2, 4.6]];
    let s = F.cyl(0, 0, 0, .35, 2.3, DARK, .8) + shape(on(F.pw(.01), ellUV(0, 0, 2.6, 2.4, 20)), PM.draw.shadowColor(), 0);
    const rings = prof.map(([r, w]) => F.ring(0, 0, w, r, r, 20));
    let body = ''; for (let i = 0; i < rings.length - 1; i++) body += loft(rings[i], rings[i + 1], n => tone(n, m));
    body += fill(pd(rings[rings.length - 1]), tone([0, 0, 1], m)) + F.cyl(0, 0, 4.6, 5.1, .6, DARK, .7) + hullInk(rings.flat(), 1.4);
    body += F.ball([-.2, 2.35, 1.2], .3, { l: pkLit(st.power, '#55504a', '#ff7a5c'), m: pkLit(st.power, '#3d3935', '#ef4a3c'), d: '#272421' }, .4);
    const spout = F.rod([1.9, 0, 2.6], [3.4, 0, 3.9], .55, m, .9, .35);
    const handle = F.rod([-2.3, 0, 1.4], [-3.4, 0, 2.2], .45, DARK, .8) + F.rod([-3.4, 0, 2.2], [-3.2, 0, 4.1], .45, DARK, .8) + F.rod([-3.2, 0, 4.1], [-1.6, 0, 4.4], .45, DARK, .8);
    const front = F.vis(1, 0, 0);
    s += (front ? handle : spout) + body + (front ? spout : handle);
    // each puff is its own part, sorted in depth like anything else: someone in front of the steam covers it
    const puffs = [];
    if (st.steam > .02) for (let i = 0; i < 4; i++){ const k = ((ctx.t || 0) * .9 + i / 4) % 1, c = [3.6 + k * 1.2, Math.sin(i * 2.1) * .5 * k, 4.3 + k * 6], r = .5 + k * .9;
      puffs.push(F.part('steam' + i, [c[0] - r, c[1] - r, c[2] - r, c[0] + r, c[1] + r, c[2] + r],
        `<g opacity="${(st.steam * (1 - k) * .9).toFixed(3)}">${F.ball(c, r, matOf('#ffffff'), .5)}</g>`)); }
    return { parts: [F.part(null, [-3.5, -2.5, 0, 3.6, 2.5, 5.2], s), ...puffs], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { handle: F.at(-3.3, 0, 3.2), spout: F.at(3.4, 0, 3.9), top: F.at(0, 0, 5.1) }; },
});
