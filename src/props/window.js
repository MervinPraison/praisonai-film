/* prop: window. A window to hang on a wall (its back at u = 0, facing +u): frame, sill, glazing bars and two
   curtains; state open 0..1 draws the curtains apart; `sill` is the height of its bottom. It goes with its wall in a
   cutaway. Anchors: front (standing in front), centre. */
PM.define('prop', 'window', {
  doc: 'a window with curtains that open', cutaway: true, params: { width: 26, height: 20, sill: 15, frame: '#fbfaf3', curtain: '#f4b829', sky: '#cfe9f0' },
  state: { open: 1 },
  size: p => [4, p.width + 8, p.sill + p.height + 6],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, z0 = p.sill, z1 = p.sill + p.height, fr = pkMat(p.frame), cu = pkMat(p.curtain);
    let s = F.box(0, -W - 1.2, z0 - 1.2, 1, W + 1.2, z1 + 1.2, fr, 1.1);
    if (F.vis(1, 0, 0)){ const g = on(F.pu(1.05), rectUV(-W, z0, W, z1));
      s += fill(pd(g), p.sky) + ink(pd(g), .9) + line(on(F.pu(1.1), [[0, z0], [0, z1]]), 1.4) + line(on(F.pu(1.1), [[-W, (z0 + z1) / 2], [W, (z0 + z1) / 2]]), 1.4)
        + fill(pd(on(F.pu(1.1), [[-W + 1.5, z1 - 1.5], [-W + 6, z1 - 1.5], [-W + 1.5, z1 - 6]])), '#ffffff', 'opacity=".45"'); }
    s += F.box(0, -W - 2.2, z0 - 2, 3, W + 2.2, z0 - 1.2, fr, .9);
    s += F.rod([2.6, -W - 4, z1 + 2.6], [2.6, W + 4, z1 + 2.6], .35, DARK, .7);
    // curtains: folded panels hanging from the rail; open 1 = gathered at the sides, 0 = drawn across
    let c = '';
    for (const sg of [-1, 1]){
      const outer = sg * (W + 3.5), inner = sg * lerp(W + 1, .3, 1 - st.open), n = 5, pts = [];
      for (let i = 0; i <= n; i++){ const v = lerp(outer, inner, i / n); pts.push([2.6 + (i % 2 ? .9 : 0), v]); }
      for (let i = 0; i < n; i++){ const [ua, va] = pts[i], [ub, vb] = pts[i + 1];
        c += F.poly([[ua, va, z0 - 3], [ub, vb, z0 - 3], [ub, vb, z1 + 2.4], [ua, va, z1 + 2.4]], cu, .7, norm([(vb - va) * (i % 2 ? -1 : 1) * .3 + 1, 0, 0])); }
    }
    // it hangs on a wall: hidden with that wall by the cutaway (its outward normal is the wall's, -u)
    return { parts: [F.part(null, [0, -W - 4, z0 - 3, 4, W + 4, z1 + 3], s + c, { normal: F.N(-1, 0, 0) })], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(10, 0, 0), centre: F.at(1, 0, p.sill + p.height / 2) }; },
});
