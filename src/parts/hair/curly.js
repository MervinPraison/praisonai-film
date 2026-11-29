/* hairstyle 'curly' (hair: {style: curly}): a fuller shell with ten curls over the crown. */
PM.define('part', 'curly', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'curly hair: a fuller shell and curls over the crown',
  draw(F, look){ const mx = Math.max, mn = Math.min, r = F.s, m = CAST.mat(look.hair.color), HB = F.B, hc = F.o;
    let top = '';
    for (let i = 0; i < 10; i++){ const a = i/10*2*Math.PI, el = .3 + .35*(i % 2);
      const n = [-.25 + .75*Math.cos(a)*Math.cos(el), .85*Math.sin(a)*Math.cos(el), .3 + .7*Math.sin(el)];
      if (n[0] < .35) { const c = add3(hc, mul3(HB.fw, r*n[0]), mul3(HB.sd, r*n[1]), mul3(HB.up, r*n[2]*.95));
        top += ball(c, .42*r, m, .8); } }
    return { hair: CAST.shell(add3(hc, mul3(HB.up, .02*r)), HB, r*1.1, m, n => mn(n[2] + .35, mx(.25 + .1*n[2] - n[0], n[2] - .42)), 1.1), crown: top }; },
});
