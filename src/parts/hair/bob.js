/* hairstyle 'bob' (hair: {style: bob}): a chin-length bob with a straight fringe. One file. */
PM.define('part', 'bob', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'a chin-length bob with a straight fringe',
  draw(F, look){ const r = F.s, m = CAST.mat(look.hair.color);
    // down to the jaw at the sides and back; in front, a fringe that stops above the eyes
    return CAST.shell(add3(F.o, mul3(F.B.up, .02*r)), F.B, [r*1.1, r*1.16, r*1.08], m,
      n => Math.min(n[2] + .55, Math.max(.05 + .15*n[2] - n[0], n[2] - .38), Math.max(.55 - n[0], n[2] - .3)), 1.1); },
});
