/* prop: tv. A flat television on a low cabinet, screen facing +u; state power 0..1 brings up a picture.
   Anchors: screen (the screen's centre), front (a viewing spot), top (the cabinet top, for things). */
PM.define('prop', 'tv', {
  doc: 'a television on a cabinet that switches on', params: { width: 26, cabinet: 'walnut' },
  state: { power: 0 },
  size: p => [10, p.width + 6, 27],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, cab = pkMat(p.cabinet, PK.walnut), k = st.power, it = [];
    let c = F.box(-5, -W - 3, 1, 5, W + 3, 8, cab, 1.1);
    for (const sg of [-1, 1]) c += F.box(-4, sg * (W + 1.5) - .5, 0, -3, sg * (W + 1.5) + .5, 1, cab, .5) + F.box(3, sg * (W + 1.5) - .5, 0, 4, sg * (W + 1.5) + .5, 1, cab, .5);
    if (F.vis(1, 0, 0)) c += line([F.at(5.05, 0, 1.5), F.at(5.05, 0, 7.5)], .8) + F.ball([5.3, -2, 4.5], .45, METAL, .5) + F.ball([5.3, 2, 4.5], .45, METAL, .5);
    it.push(F.piece([-5, -W - 3, 0, 5, W + 3, 8], c));
    let t = F.box(-1.5, -2, 8, 1.5, 2, 8.5, DARK, .7) + F.rod([0, 0, 8.5], [0, 0, 11], .6, DARK, .6);
    t += F.box(-.9, -W, 10.5, .3, W, 26, DARK, 1.2);
    if (F.vis(1, 0, 0)){
      const sc = on(F.pu(.36), rectUV(-W + 1, 11.5, W - 1, 25));
      t += fill(pd(sc), pkLit(k, PK.screenOff, '#8fd0f2'));
      if (k > .05){ const op = clamp(k * 1.4).toFixed(3);
        t += `<g opacity="${op}">${fill(pd(on(F.pu(.4), [[-W + 1, 11.5], [W - 1, 11.5], [W - 1, 15], [W * .3, 18.5], [-W * .2, 15.5], [-W + 1, 17.5]])), '#7fbf8e')}`
          + fill(pd(on(F.pu(.42), ellUV(W * .45, 21.5, 1.8, 1.8, 14))), '#f4b829') + `</g>`; }
      else t += fill(pd(on(F.pu(.4), [[-W + 2, 24], [-W + 6, 24], [-W + 2, 20]])), '#ffffff', 'opacity=".12"');
      t += ink(pd(sc), .8);
    }
    it.push(F.piece([-1.5, -W, 8, 1, W, 26], t));
    return { parts: [F.part(null, [-5, -W - 3, 0, 5, W + 3, 26], pkSort(it))], shadowPts: [F.pts(-5, -W - 3, 0, 5, W + 3, 8), F.pts(-.9, -W, 10.5, .3, W, 26)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { screen: F.at(.4, 0, 18), front: F.at(18, 0, 0), top: F.at(2.5, p.width / 2 - 1, 8) }; },
});
