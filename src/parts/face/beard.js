/* extra 'beard' (extras: [beard]): a full beard in the hair colour, over the jaw and chin (under the face's features). */
PM.define('part', 'beard', {
  socket: 'face', layer: 'beard', fits: ['human'],
  doc: 'a full beard in the hair colour',
  draw(F, look, ctx){ const r = F.s;
    return CAST.shell(ctx.sockets.head.o, F.B, r*1.07, CAST.mat(look.hair.color), n => Math.min(n[0] + .1, -.22 + .45*Math.abs(n[1]) - n[2], n[2] + .95), 1); },
});
