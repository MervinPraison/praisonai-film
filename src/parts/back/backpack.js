/* extra 'backpack' (extras: [backpack]): a backpack with a front pocket, worn on the back (its own depth-sorted piece:
   behind the body from the front, over it from behind). */
PM.define('part', 'backpack', {
  socket: 'back', layer: 'back', fits: ['human'],
  params: { color: 'mustard' },
  doc: 'a backpack with a front pocket',
  draw(F, look, ctx){ const K = F.s, Bt = F.B, b = ctx.body, m = CAST.mat(ctx.params.color);
    const back = (a, k) => add3(F.o, mul3(Bt.up, a), mul3(Bt.fw, -k));
    return { at: back(b.torso*.6, b.torsoR + 4*K), svg: CAST.obox(back(b.torso*.58, b.torsoR + 1.2*K), Bt, 1.4*K, 2.8*K*b.width, 3.6*K, m, 1.3)
      + CAST.obox(back(b.torso*.45, b.torsoR + 2.8*K), Bt, .5*K, 2*K*b.width, 1.5*K, m, .9) }; },
});
