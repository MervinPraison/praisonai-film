/* prop: shop_front. A corner-shop facade facing +u: a big display window, a glass door, a sign band with short text
   (param sign), and a striped awning that rolls out (state awning 0..1). Anchors: front (outside the door), door,
   sign, window. */
PM.define('prop', 'shop_front', {
  doc: 'a shop front with a sign and an awning that rolls out', params: { sign: 'BAKERY', color: '#f3e3c3', trim: 'cobalt', stripe: 'tomato', width: 70 },
  state: { awning: 1 },
  size: p => [24 + 16, p.width, 62],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, m = pkMat(p.color), trim = pkMat(p.trim), H = 60, D = 24;
    let b = F.box(-D, -W, 0, 0, W, H, m, 1.4) + F.box(-D - .5, -W - .5, H, .5, W + .5, H + 2, trim, 1.1);
    if (F.vis(1, 0, 0)){
      const pl = F.pu(.08), pl2 = F.pu(.16);
      b += shape(on(pl, rectUV(-W + 3, 0, W - 3, 4)), trim.m, .9);                                   // stall riser
      b += shape(on(pl, rectUV(-W + 4, 5, 7, 28)), PK.glass, 1.4);                                     // display window
      for (const [v0, c] of [[-W + 8, '#d9a86c'], [-W + 16, '#f3a6bb'], [-W + 24, '#f4b829'], [-3, '#d9a86c']])
        b += shape(on(pl2, ellUV(v0 + 2, 8, 2.8, 1.6, 14)), c, .8);
      b += line(on(pl2, [[-W + 4, 7], [7, 7]]), .9);
      b += shape(on(pl, rectUV(12, 0, 26, 30)), trim.l, 1.4) + shape(on(pl2, rectUV(14, 13, 24, 28)), PK.glass, 1) + F.ball([.6, 15.5, 14], .7, METAL, .6);
      b += shape(on(pl, rectUV(-W + 2, 34, W - 2, 44)), trim.m, 1.4) + F.text(.3, 0, 36.6, p.sign, 7, [1, 0, 0], '#fff4d6');
      for (const v of [-W + 10, W - 10]) b += shape(on(pl, rectUV(v - 6, 48, v + 6, 57)), PK.glass, 1.2) + line(on(pl2, [[v, 48], [v, 57]]), .9);
    }
    // awning: a slope from the wall at height 32 out to k * 14, in stripes
    const k = st.awning, out = 2 + 12 * k, drop = 2 + 6 * k, n = 10, sw = (2 * W - 4) / n;
    let aw = '';
    for (let i = 0; i < n; i++){ const v0 = -W + 2 + i * sw, v1 = v0 + sw, col = pkMat(i % 2 ? '#fff4d6' : p.stripe);
      aw += F.poly([[0, v0, 32.5], [out, v0, 32.5 - drop], [out, v1, 32.5 - drop], [0, v1, 32.5]], col, .7, norm([drop, 0, out])); }
    for (let i = 0; i < n; i++){ const v0 = -W + 2 + i * sw, v1 = v0 + sw, col = pkMat(i % 2 ? '#fff4d6' : p.stripe);
      aw += F.poly([[out, v0, 32.5 - drop], [out, v1, 32.5 - drop], [out, v1, 30 - drop], [out, v0, 30 - drop]], col, .7, [1, 0, 0]); }
    aw += hullInk([[0, -W + 2, 32.5], [0, W - 2, 32.5], [out, -W + 2, 30 - drop], [out, W - 2, 30 - drop], [out, W - 2, 32.5 - drop], [out, -W + 2, 32.5 - drop]].map(F.L3), 1.6);
    return { parts: [F.part('building', [-D - .5, -W - .5, 0, 0, W + .5, H + 2], b), F.part('awning', [0, -W + 2, 29 - drop, out, W - 2, 32.5], aw)],
      shadowPts: [F.pts(-D, -W, 0, 0, W, H + 2), F.pts(0, -W + 2, 32.5 - drop, out, W - 2, 32.5)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), W = p.width / 2;
    return { front: F.at(12, 19, 0), door: F.at(0, 19, 15), sign: F.at(0, 0, 39), window: F.at(0, -W / 2 + 4, 16) }; },
});
