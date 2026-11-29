/* prop: fence. A white picket fence along v (length), facing +u, with an optional gate in the middle (gate: true)
   that swings (state gate 0..1). Parts: fence, gate. Anchors: gate (the gateway), front, back. */
PM.define('prop', 'fence', {
  doc: 'a picket fence with a gate', params: { length: 80, height: 12, gate: true, color: '#fbfaf3', gate_w: 12 },
  state: { gate: 0 },
  size: p => [3, p.length, p.height + 1],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, H = p.height, m = pkMat(p.color), g = p.gate ? p.gate_w / 2 : 0;
    const picket = (u0, v, w) => F.box(u0, v - .7, 0, u0 + .6, v + .7, w, m, .7) + F.poly([[u0 + .6, v - .7, w], [u0 + .6, v + .7, w], [u0 + .6, v, w + 1.2]], m, .7, [1, 0, 0]) + F.poly([[u0, v + .7, w], [u0, v - .7, w], [u0, v, w + 1.2]], m, .7, [-1, 0, 0]);
    const run = (v0, v1) => { const it = [];
      for (const w of [3, H - 3]) it.push(F.piece([-1, v0, w, -.2, v1, w + 1.2], F.box(-1, v0, w, -.2, v1, w + 1.2, m, .7, false)));
      for (let v = v0 + 1; v <= v1 - .9; v += 3.2) it.push(F.piece([0, v - .7, 0, .6, v + .7, H + 1.2], picket(0, v, H)));
      return it; };
    let fs = pkSort([...run(-L, -g), ...(g ? run(g, L) : [])]);
    const parts = [F.part('fence', [-1, -L, 0, .6, L, H + 1.2], fs)];
    if (g){
      const a = st.gate * 100 * Math.PI / 180, W = 2 * g - .6, hv = -g + .3;            // hinged at -g, opens toward +u
      const at2 = (d, w) => [d * Math.sin(a), hv + d * Math.cos(a), w];
      let gs = '';
      for (let d = 1; d < W; d += 3.2){ const [u, v] = at2(d, 0); gs += F.rod([u, v, .6], [u, v, H - 1], .6, m, .7); }
      for (const w of [3, H - 3]) gs += F.rod(at2(0, w + .6), at2(W, w + .6), .55, m, .7);
      gs += F.rod(at2(1, 3.6), at2(W - 1, H - 2.4), .45, m, .6);
      const pu = [0, W].map(d => at2(d, 0)[0]), pv = [0, W].map(d => at2(d, 0)[1]);
      parts.push(F.part('gate', [Math.min(...pu) - .6, Math.min(...pv) - .6, 0, Math.max(...pu) + .6, Math.max(...pv) + .6, H], gs));
    }
    return { parts, shadowPts: [F.pts(-1, -L, 0, .6, L, H)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { gate: F.at(0, 0, 0), front: F.at(8, 0, 0), back: F.at(-8, 0, 0) }; },
});
