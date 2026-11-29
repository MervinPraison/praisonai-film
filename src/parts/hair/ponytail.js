/* hairstyle 'ponytail' (hair: {style: ponytail}): hair tied back into a tail that hangs behind the head. */
PM.define('part', 'ponytail', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'hair tied back in a ponytail',
  draw(F, look){ const mx = Math.max, mn = Math.min, r = F.s, m = CAST.mat(look.hair.color), HB = F.B;
    const p0 = add3(F.o, mul3(HB.fw, -1.02*r), mul3(HB.up, .25*r));
    return { hair: CAST.shell(add3(F.o, mul3(HB.up, .02*r)), HB, r*1.06, m, n => mn(n[2] + .3, mx(.1 + .1*n[2] - n[0], n[2] - .55)), 1.1),
      hairback: ball(p0, .32*r, m, .8) + rod(p0, add3(p0, mul3(HB.fw, -.55*r), [0, 0, -2.0*r]), .42*r, m, toneI, 1, .2*r) }; },
});
