/* hairstyle 'bun' (hair: {style: bun}): hair drawn up into a bun on the back of the crown; a cap or hat presses the
   bun flat (it is not drawn under headwear that `presses`). */
PM.define('part', 'bun', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'], pressable: true,
  doc: 'hair drawn up into a bun at the back of the crown',
  draw(F, look, ctx){ const mx = Math.max, mn = Math.min, r = F.s, m = CAST.mat(look.hair.color);
    return { hair: CAST.shell(add3(F.o, mul3(F.B.up, .02*r)), F.B, r*1.06, m, n => mn(n[2] + .3, mx(.1 + .1*n[2] - n[0], n[2] - .55)), 1.1),
      crown: ctx.pressed ? '' : ball(add3(F.o, mul3(F.B.fw, -1*r), mul3(F.B.up, .62*r)), .48*r, m, 1) }; },
});
