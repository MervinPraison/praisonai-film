/* extra 'umbrella' (extras: [umbrella] or {type: umbrella, color: mint}): an open umbrella held up in the left hand
   (the hand rides at the chest: `grip` asks the body to carry it there), its canopy over the head. */
PM.define('part', 'umbrella', {
  socket: 'hand_l', layer: 'hand', fits: ['human'], grip: true,
  params: { color: 'tomato', handle: '#3d3935' },
  doc: 'an open umbrella held up in the left hand',
  draw(F, look, ctx){ const K = F.s, m = CAST.mat(ctx.params.color), hm = CAST.mat(ctx.params.handle), b = ctx.body;
    // the shaft stands straight up from the hand (held beside the body); the canopy opens well above the head
    const hand = F.o, head = ctx.sockets.head.o, R = 8*K, top = [hand[0], hand[1], head[2] + b.headR + 7.5*K];
    const ax = norm(sub(top, hand)), side = norm(cross(ax, Math.abs(ax[2]) < .9 ? [0, 0, 1] : [1, 0, 0])), up2 = cross(side, ax);
    const A = { fw: up2, sd: side, up: ax }, rib = 8, cone = [];
    for (let i = 0; i < rib; i++){ const a = i/rib*2*Math.PI; cone.push(add3(top, mul3(up2, R*Math.cos(a)), mul3(side, R*Math.sin(a)), mul3(ax, -.36*R))); }
    let can = '';
    const panels = cone.map((p, i) => [p, cone[(i + 1) % rib], add3(top, mul3(ax, .02*R))]);
    for (const [i, q] of panels.entries()) can += CAST.flap(q, i % 2 ? m : { l: m.m, m: m.d, d: m.d }, .9);
    const shaft = rod(add3(hand, mul3(ax, -1.6*K)), add3(top, mul3(ax, .9*K)), .22*K, hm, toneI, .7);
    const crook = rod(add3(hand, mul3(ax, -1.6*K)), add3(hand, mul3(ax, -2.3*K), mul3(up2, 1*K)), .3*K, hm, toneI, .7);
    return { at: add3(top, mul3(ax, -.2*R)), svg: shaft + crook + can }; },
});
