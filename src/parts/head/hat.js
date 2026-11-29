/* extra 'hat' (extras: [hat]): a round straw hat with a wide brim and a red band. */
PM.define('part', 'hat', {
  socket: 'crown', layer: 'wear', fits: ['human'], excludes: ['cap'], order: 20, presses: true,
  params: { color: '#c9a46a' },
  doc: 'a straw hat with a wide brim and a red band',
  draw(F, look, ctx){ const r = F.s, HB = F.B, hc = ctx.sockets.head.o, hm = CAST.mat(ctx.params.color), c0 = add3(hc, mul3(HB.up, .45*r));
    const brim = Array.from({ length: 20 }, (_, i) => { const a = i/20*2*Math.PI; return add3(c0, mul3(HB.fw, 1.75*r*Math.cos(a)), mul3(HB.sd, 1.75*r*Math.sin(a))); });
    return CAST.flap(brim, hm, 1.1) + rod(c0, add3(c0, mul3(HB.up, .95*r)), .88*r, hm, toneI, 1.1, .78*r) + rod(add3(c0, mul3(HB.up, .05*r)), add3(c0, mul3(HB.up, .3*r)), .9*r, PALS.tomato, toneI, .6); },
});
