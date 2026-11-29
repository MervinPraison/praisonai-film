/* extra 'cap' (extras: [cap] or {type: cap, color: cobalt}): a baseball cap with a brim to the front. */
PM.define('part', 'cap', {
  socket: 'crown', layer: 'wear', fits: ['human'], excludes: ['hat'], order: 10, presses: true,
  hidesFaceAbove: 30,           // the brim hides the eyes from a lens more than 30 degrees above the face's way (film.faceShare; rs3)
  params: { color: 'tomato' },
  doc: 'a baseball cap with a brim to the front',
  draw(F, look, ctx){ const r = F.s, HB = F.B, hc = ctx.sockets.head.o, cm = CAST.mat(ctx.params.color), c0 = add3(hc, mul3(HB.up, .26*r));
    const brim = Array.from({ length: 9 }, (_, i) => { const a = -Math.PI/2 + Math.PI*i/8; return add3(c0, mul3(HB.fw, .85*r + .55*r*Math.cos(a)), mul3(HB.sd, .8*r*Math.sin(a)), mul3(HB.up, .02*r)); });
    return CAST.dome(c0, HB, 1.04*r, 1.04*r, .9*r, cm, 1.2) + CAST.flap(brim, cm, 1); },
});
