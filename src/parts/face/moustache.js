/* extra 'moustache' (extras: [moustache]): a moustache in the hair colour, drawn only when the upper lip faces us. */
PM.define('part', 'moustache', {
  socket: 'face', layer: 'face', fits: ['human'], order: 10,
  doc: 'a moustache in the hair colour',
  draw(F, look, ctx){ const r = F.s, HB = F.B, hc = ctx.sockets.head.o;
    if (!CAST.facesViewer(norm(add3(HB.fw, mul3(HB.up, -.25))), .1)) return '';
    const mc = add3(hc, mul3(HB.fw, .96*r), mul3(HB.up, -.2*r));
    return rod(add3(mc, mul3(HB.sd, .32*r)), add3(mc, mul3(HB.sd, -.32*r)), .11*r, CAST.mat(look.hair.color), toneI, .7, .11*r, 8); },
});
