/* extra 'scarf' (extras: [scarf]): a scarf round the neck with one end hanging down the front. */
PM.define('part', 'scarf', {
  socket: 'neck', layer: 'neck', fits: ['human'],
  params: { color: 'tomato' },
  doc: 'a scarf round the neck, one end down the front',
  draw(F, look, ctx){ const K = F.s, B = F.B, b = ctx.body, m = CAST.mat(ctx.params.color), neck = F.o;
    return rod(add3(neck, mul3(B.up, -.3*K)), add3(neck, mul3(B.up, 1.3*K)), 2.1*K*b.width, m, toneI, 1.1)
      + rod(add3(neck, mul3(B.fw, 1.6*K), mul3(B.sd, -.9*K)), add3(neck, mul3(B.fw, b.torsoR + .3*K), mul3(B.sd, -1.2*K), mul3(B.up, -4.2*K)), .75*K, m, toneI, .9); },
});
