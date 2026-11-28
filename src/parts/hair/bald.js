/* hairstyle 'bald' (hair: {style: bald}): no hair; an elder keeps a fringe round the back of the head. */
PM.define('part', 'bald', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'no hair (an elder keeps a fringe round the back)',
  draw(F, look){ const r = F.s;
    return CAST.shell(add3(F.o, mul3(F.B.up, .02*r)), F.B, r*1.06, CAST.mat(look.hair.color),
      n => look.age === 'elder' ? Math.min(n[2] + .25, .28 - n[2], -.05 - n[0]) : -1, 1.1); },
});
