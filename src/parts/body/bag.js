/* extra 'bag' (extras: [bag]): a shoulder bag on a strap from the right shoulder, at the hip. */
PM.define('part', 'bag', {
  socket: 'hip', layer: 'hip', fits: ['human'],
  params: { color: '#8a5a3a' },
  doc: 'a shoulder bag at the hip',
  draw(F, look, ctx){ const K = F.s, B = F.B, b = ctx.body, m = CAST.mat(ctx.params.color);
    const bc = add3(F.o, mul3(B.sd, b.hipW + 2.4*K), [0, 0, 1*K]), shR = ctx.sockets.shoulder_r.o;
    return { at: add3(bc, mul3(B.sd, 1.5*K)), svg: line([add3(shR, [0, 0, .6*K]), add3(bc, [0, 0, 1.6*K])], 1.1) + CAST.obox(bc, B, 1*K, .8*K, 1.6*K, m, 1.1) }; },
});
