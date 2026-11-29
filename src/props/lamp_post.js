/* prop: lamp_post. A street lamp: a tall pole, an arm reaching forward (+u) and a lantern; state power 0..1 lights the
   lantern and a pool of light on the ground. Anchors: front, base, light, top. */
PM.define('prop', 'lamp_post', {
  doc: 'a street lamp that lights up', params: { height: 78, color: '#3d4a5c' },
  state: { power: 0 },
  size: p => [16, 8, p.height + 4],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), H = p.height, m = pkMat(p.color), k = st.power;
    let s = F.cyl(0, 0, 0, 3, 2.6, m, 1.2) + F.rod([0, 0, 3], [0, 0, H], 1.1, m, 1.2, .8);
    s += F.rod([0, 0, H - 2], [9, 0, H + 1], .6, m, 1) + F.ball([0, 0, H], 1.3, m, 1);
    const glass = { l: pkLit(k, '#e8eef0', '#fff6c4'), m: pkLit(k, '#c9d4d8', '#ffe27a'), d: pkLit(k, '#9aa9b0', '#f4b829') };
    s += F.rod([10, 0, H - 3.2], [10, 0, H + .8], 1.9, glass, 1.1, 1.3) + F.rod([10, 0, H + .8], [10, 0, H + 2.4], 2.4, m, 1, .5);
    const pool = k > 0 ? pkPool(F, 10, 0, .2, 16, k) : '';
    const glow = k > 0 ? `<g opacity="${(.35 * k).toFixed(3)}">${fill(pd(on(F.pu(10), ellUV(0, H - 1, 7, 6, 20))), PK_GLOW)}</g>` : '';
    return { parts: [F.flat('pool', pool, [-6, -16, -.5, 26, 16, .1]), F.part(null, [-3, -3, 0, 13, 3, H + 2.6], s + glow, { pieces: [F.aabb(-1.1, -1.1, 3, 1.1, 1.1, H), F.aabb(0, -.6, H - 2, 9, .6, H + 1), F.aabb(8, -2.4, H - 3.2, 12, 2.4, H + 2.4)] })],   // pole, arm, lantern: the edit sees a pole through a head (park 20 s, P48)
      shadowPts: [[[0, -1, 0], [0, 1, 0], [0, 0, H], [10, 0, H + 2], [10, -2, H - 3], [10, 2, H - 3]].map(F.L3)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(0, -7, 0), base: F.at(0, 0, 0), light: F.at(10, 0, p.height - 2), top: F.at(0, 0, p.height) }; },
});
