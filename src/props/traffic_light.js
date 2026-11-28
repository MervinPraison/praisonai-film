/* prop: traffic_light. A pole with a three-lamp head facing +u. State signal: 0 red, 1 amber, 2 green (in between
   fades from one to the next; names 'red' | 'amber' | 'green' are accepted). Anchors: front (where to wait), light, top. */
PM.define('prop', 'traffic_light', {
  doc: 'a traffic light: red, amber, green', params: { height: 44, color: '#3a3632' },
  state: { signal: 0 },
  ranges: { signal: [0, 2] },
  size: p => [6, 7, p.height + 17],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), H = p.height, m = pkMat(p.color);
    const sig = typeof st.signal === 'string' ? ({ red: 0, amber: 1, yellow: 1, green: 2 }[st.signal] || 0) : st.signal;
    let s = F.cyl(0, 0, 0, 2, 2.2, m, 1) + F.rod([0, 0, 2], [0, 0, H], .9, m, 1.1);
    s += F.box(-1.6, -2.8, H, 2.2, 2.8, H + 16, m, 1.3) + F.box(-2.2, -3.4, H + 16, 2.8, 3.4, H + 16.8, m, .9);
    const cols = [['#5a2a24', '#ff4b3a'], ['#5a4a1e', '#ffc02e'], ['#1e4a2e', '#3fe07a']];
    if (F.vis(1, 0, 0)) cols.forEach(([off, onC], i) => { const w = H + 13 - i * 5, k = clamp(1 - Math.abs(sig - i));
      s += shape(on(F.pu(2.25), ellUV(0, w, 1.8, 1.8, 18)), pkLit(k, off, onC), .9);
      s += F.poly([[2.2, -2.2, w + 2.1], [2.2, 2.2, w + 2.1], [4, 2.2, w + 2.1], [4, -2.2, w + 2.1]], m, .8, [0, 0, 1]);
      if (k > .05) s += `<g opacity="${(.4 * k).toFixed(3)}">${fill(pd(on(F.pu(2.3), ellUV(0, w, 3.4, 3.4, 18))), onC)}</g>`; });
    // pieces: the pole and the lights, so the edit sees a pole through a head (docs/gaps.md P43)
    return { parts: [F.part(null, [-2.2, -3.4, 0, 4, 3.4, H + 16.8], s, { pieces: [F.aabb(-.9, -.9, 2, .9, .9, H), F.aabb(-2.2, -3.4, H, 4, 3.4, H + 16.8)] })], shadowPts: [[...F.pts(-1.6, -2.8, H, 2.2, 2.8, H + 16), F.at(0, 0, 0)]] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(6, -4, 0), light: F.at(2.3, 0, p.height + 8), top: F.at(0, 0, p.height + 17) }; },
});
