/* hairstyle 'long' (hair: {style: long}): long hair over the head that falls down the back (with the body, not the
   head: it hangs from the nape along the spine). */
PM.define('part', 'long', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'long hair that falls down the back',
  draw(F, look, ctx){ const mx = Math.max, mn = Math.min, r = F.s, m = CAST.mat(look.hair.color), N = ctx.sockets.nape, HL = N.B;
    return { hair: CAST.shell(add3(F.o, mul3(F.B.up, .02*r)), F.B, r*1.06, m, n => mn(n[2] + .75, mx(.12 + .1*n[2] - n[0], n[2] - .5)), 1.1),
      hairback: CAST.blob(add3(N.o, mul3(HL.fw, -.75*r), mul3(HL.up, .05*r)), HL, .55*r, .98*r, 1.45*r, m, 1.2) }; },
});
