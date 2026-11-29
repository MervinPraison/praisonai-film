/* shake: a handheld camera. Seeded smooth noise on the yaw, the pitch and the centre (a hash of t and the camera's
   name, never Math.random): shake: 1 is about a degree either way at a slow walk's pace. */
PM.define('camfx', 'shake', {
  doc: 'handheld: a seeded wobble of the yaw, pitch and centre (shake: 1 = about a degree; {amp, rate, seed})',
  params: { amp: 1, rate: .7, seed: 1 },
  value: 'amp',
  apply(c, t, p, ctx){
    const n = k => PM.film.noise(`${p.seed}:${ctx.seed}:${k}`, t * p.rate) + .35 * PM.film.noise(`${p.seed}:${ctx.seed}:${k}2`, t * p.rate * 2.3);
    const B = ctx.basis(c), m = p.amp * .012 * c.e;
    return Object.assign({}, c, { yaw: c.yaw + p.amp * 1.1 * n('y'), pitch: c.pitch + p.amp * .6 * n('p'),
      c: add3(c.c, mul3(B.R, m * n('x')), mul3(B.U, m * n('u'))) });
  },
});
