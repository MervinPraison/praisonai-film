/* hairstyle 'afro' (hair: {style: afro}): a big round afro standing out all round the head. One file. */
PM.define('part', 'afro', {
  role: 'hair', socket: 'head', layer: 'hair', fits: ['human'],
  doc: 'a big round afro all round the head',
  draw(F, look){ const r = F.s, B = F.B, m = CAST.mat(look.hair.color);
    // the shell stands well off the head, open only over the face; a few darker curls on its surface
    const shell = CAST.shell(add3(F.o, mul3(B.up, .28*r), mul3(B.fw, -.12*r)), B, [r*1.42, r*1.48, r*1.4], m,
      n => Math.min(n[2] + .55, Math.max(.32 + .15*n[2] - n[0], n[2] - .35)), 1.2);
    let curls = '';
    for (let i = 0; i < 14; i++){ const a = i*2.4, el = -.2 + 1.1*((i*.37) % 1);
      const n = norm([-.3 + .6*Math.cos(a)*Math.cos(el), Math.sin(a)*Math.cos(el), Math.sin(el) + .2]);
      if (n[0] > .3) continue;
      curls += CAST.dotOn(add3(F.o, mul3(B.up, .28*r), mul3(B.fw, -.12*r + 1.4*r*n[0]), mul3(B.sd, 1.46*r*n[1]), mul3(B.up, 1.38*r*n[2])),
        add3(mul3(B.fw, n[0]), mul3(B.sd, n[1]), mul3(B.up, n[2])), .13*r, m.d); }
    // the shell is open over the face: from the front, the hair behind the head fills that opening (the crown layer is
    // drawn under the skin when the face is towards the camera, the same test as human.js), or paper shows through
    const c = add3(F.o, mul3(B.up, .28*r), mul3(B.fw, -.12*r)), faceOn = dot(rotV(B.fw), [1, 1, 1]) > 0;
    return { hair: shell + curls, crown: faceOn ? CAST.blob(c, B, r*1.36, r*1.42, r*1.34, m, 1.2) : '' }; },
});
