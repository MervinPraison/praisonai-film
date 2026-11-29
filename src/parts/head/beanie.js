/* extra 'beanie' (extras: [beanie] or {type: beanie, color: mint, bobble: cream}): a knitted hat pulled down over the
   crown, with a turned-up rim and a bobble on top. One file: nothing else in the engine knows about it. */
PM.define('part', 'beanie', {
  socket: 'crown', layer: 'wear', fits: ['human'], excludes: ['cap', 'hat'], order: 15, presses: true,
  params: { color: 'cobalt', bobble: '#fbfaf3' },
  doc: 'a knitted beanie with a turned-up rim and a bobble',
  draw(F, look, ctx){ const r = F.s, B = F.B, m = CAST.mat(ctx.params.color), c0 = F.at(0, 0, -.62);
    const rim = rod(F.at(0, 0, -.72), F.at(0, 0, -.42), 1.06*r, m, toneI, 1.1, 1.05*r, 20);
    const ribs = [-.6, -.48].map(w => { const pts = []; for (let i = 0; i <= 16; i++){ const a = -Math.PI*.55 + Math.PI*1.1*i/16;
      const n = add3(mul3(B.fw, Math.cos(a)), mul3(B.sd, Math.sin(a))); if (CAST.facesViewer(n, .05)) pts.push(add3(F.at(0, 0, w), mul3(n, 1.075*r))); }
      return pts.length > 1 ? `<path d="${pd(pts, false)}" fill="none" stroke="${m.d}" style="stroke-width:${(.06*r).toFixed(3)}px" stroke-linecap="round"/>` : ''; }).join('');
    return CAST.dome(c0, B, 1.06*r, 1.06*r, 1.12*r, m, 1.2) + rim + ribs + ball(F.at(-.05, 0, .55), .3*r, CAST.mat(ctx.params.bobble), .9); },
});
