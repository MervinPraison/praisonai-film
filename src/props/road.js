/* prop: road. A strip of tarmac running along its heading (length along u, width across v) with edge lines and a
   dashed centre line. Drawn with the ground. Anchors: start, end, centre, left_lane, right_lane (lane middles). */
PM.define('prop', 'road', {
  doc: 'a two-lane road with painted lines', params: { length: 200, width: 64, color: '#5f6267', dash: 12 },
  size: p => [p.length, p.width, .4],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, W = p.width / 2, z = .15, pl = F.pw(z), pl2 = F.pw(z + .05);
    let s = fill(pd(on(pl, rectUV(-L, -W, L, W))), p.color);
    for (const v of [-W + 2.5, W - 2.5]) s += fill(pd(on(pl2, rectUV(-L, v - .5, L, v + .5))), '#f2efe7');
    for (let u = -L + 3; u < L - p.dash / 2; u += p.dash) s += fill(pd(on(pl2, rectUV(u, -.6, Math.min(L, u + p.dash / 2), .6))), '#f4e6a6');
    return { parts: [F.flat(null, s, [-L, -W, -.5, L, W, z])], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2, W = p.width / 2;
    return { start: F.at(-L + 4, 0), end: F.at(L - 4, 0), centre: F.at(0, 0), left_lane: F.at(0, W / 2), right_lane: F.at(0, -W / 2) }; },
});
