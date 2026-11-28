/* hairstyle 'short' (hair: {style: short}): short hair over the crown and the back of the head. */
PM.define('part', 'short', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'short hair over the crown and the back of the head',
  draw(F, look){ const mx = Math.max, mn = Math.min, r = F.s;
    return CAST.shell(add3(F.o, mul3(F.B.up, .02*r)), F.B, r*1.06, CAST.mat(look.hair.color), n => mn(n[2] + .3, mx(.12 + .1*n[2] - n[0], n[2] - .5)), 1.1); },
});
