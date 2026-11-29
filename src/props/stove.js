/* prop: stove. A cooker facing +u: four burners on a black hob, knobs, an oven with a glass door.
   State: power 0..1 (the burners glow), oven 0..1 (the oven door drops open). Anchors: top, front, burner (front left). */
PM.define('prop', 'stove', {
  doc: 'a cooker whose burners glow and whose oven opens', params: { color: '#f2f4f2' },
  state: { power: 0, oven: 0 },
  size: [13, 14, 19],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), H = 16, it = [];
    let b = F.box(-6.5, -7, 0, 6.5, 7, H, m, 1.3) + F.box(-6.5, -7, H, 6.5, 7, H + .4, DARK, .9) + F.box(-6.5, -7, H + .4, -5.5, 7, H + 3, m, .9);
    const glow = pkLit(st.power, '#2a2420', '#ff6a3c');
    for (const [u, v, r] of [[2.6, -3.3, 2], [2.6, 3.3, 1.6], [-2.2, -3.3, 1.6], [-2.2, 3.3, 2]]){
      b += shape(F.ring(u, v, H + .45, r, r, 18), '#3d3935', .8) + ink(pd(F.ring(u, v, H + .5, r * .6, r * .6, 16)), .5);
      if (st.power > .02) b += `<g opacity="${clamp(st.power * 1.3).toFixed(3)}">${PM.draw.ink(pd(F.ring(u, v, H + .55, r * .8, r * .8, 18)), .9, glow)}${PM.draw.ink(pd(F.ring(u, v, H + .55, r * .45, r * .45, 14)), .7, glow)}</g>`; }
    if (F.vis(1, 0, 0)){ for (const v of [-4.5, -1.5, 1.5, 4.5]) b += F.rod([6.5, v, H - 1.6], [7.3, v, H - 1.6], .6, DARK, .6);
      b += line([F.at(6.55, -7, H - 3.2), F.at(6.55, 7, H - 3.2)], .8); }
    it.push(F.piece([-6.5, -7, 0, 6.5, 7, H + 3], b));
    const a = st.oven * 88 * Math.PI / 180, pt = (d, v) => [6.6 + d * Math.sin(a), v, 1.4 + d * Math.cos(a)], dh = 10.5;
    if (st.oven > .01 && F.vis(1, 0, 0)) it[0][1] += shape(on(F.pu(6.56), rectUV(-6, 1.4, 6, 1.4 + dh)), '#2a2420', .9) + shape([[6.56, -5, 6], [6.56, 5, 6], [2, 5, 6], [2, -5, 6]].map(F.L3), '#8f989b', .6);
    const q = [pt(0, -6.2), pt(0, 6.2), pt(dh, 6.2), pt(dh, -6.2)];
    let d = F.slab(q, [Math.cos(a), 0, -Math.sin(a)], .6, m, 1) + F.poly([pt(2.5, -4.5), pt(2.5, 4.5), pt(dh - 2.5, 4.5), pt(dh - 2.5, -4.5)].map(x => add3(x, [Math.cos(a) * .65, 0, -Math.sin(a) * .65])), '#3a3a3a', .7, [Math.cos(a), 0, -Math.sin(a)]);
    d += F.rod(add3(pt(dh - 1.2, -4), [Math.cos(a) * 1.4, 0, -Math.sin(a) * 1.4]), add3(pt(dh - 1.2, 4), [Math.cos(a) * 1.4, 0, -Math.sin(a) * 1.4]), .35, METAL, .6);
    it.push(F.piece([6.55, -6.4, 1.2, 6.6 + dh * Math.sin(a) + 1.6, 6.4, 1.4 + dh * Math.cos(a) + .6], d));
    return { parts: [F.part(null, [-6.5, -7, 0, 6.6 + dh * Math.sin(a) + 1.6, 7, H + 3], pkSort(it))], shadowPts: [F.pts(-6.5, -7, 0, 6.5, 7, H + 3)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { top: F.at(0, 0, 16.4), front: F.at(14, 0, 0), burner: F.at(2.6, -3.3, 16.5) }; },
});
