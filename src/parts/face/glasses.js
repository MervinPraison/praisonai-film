/* extra 'glasses' (extras: [glasses] or {type: glasses, color: '#...'}): oval glasses. A lens is drawn only over an eye
   that is drawn (CAST.EYE_SEEN: never an eye-patch at the edge of the face, P49) and never nearly edge-on (its dark rim
   would fill it: under LENS_MIN of round on screen it is left out, tea 16.1 s, P51). */
(function(){
  const LENS_MIN = .4;
  PM.define('part', 'glasses', {
    socket: 'face', layer: 'face', fits: ['human'], excludes: ['round_glasses'], order: 20,
    params: { color: '#3a3530' },
    doc: 'oval glasses (lenses only over eyes that are drawn)',
    draw(F, look, ctx){ const r = F.s, HB = F.B, hc = ctx.sockets.head.o, gm = CAST.mat(ctx.params.color), { facesViewer, EYE_SEEN } = CAST;
      let s = '';
      for (const sg of [1, -1]){ const n = norm(add3(mul3(HB.fw, .93), mul3(HB.sd, .36*sg), mul3(HB.up, .16))), c = add3(hc, mul3(n, r*1.04));
        if (!facesViewer(n, EYE_SEEN)) continue;                                  // the lens only where its eye is drawn
        const ring = Array.from({ length: 14 }, (_, i) => { const a = i/14*2*Math.PI; return add3(c, mul3(HB.sd, .27*r*Math.cos(a)), mul3(HB.up, .22*r*Math.sin(a))); });
        if (PM.parts.lensAspect(ring) < LENS_MIN) continue;                       // nearly edge-on: its dark rim would be a blob (tea 16.1 s, P51)
        s += `<path d="${pd(ring)}" fill="#e8f4f8" fill-opacity=".35" stroke="${gm.d}" style="stroke-width:${(.09*r).toFixed(3)}px"/>`;
        s += line([add3(c, mul3(HB.sd, .27*r*sg)), add3(hc, mul3(HB.fw, .1*r), mul3(HB.sd, 1.0*r*sg), mul3(HB.up, .1*r))], .6); }
      const bridge = add3(hc, mul3(HB.fw, 1.03*r), mul3(HB.up, .08*r));
      if (facesViewer(HB.fw, .1)) s += line([add3(bridge, mul3(HB.sd, .1*r)), add3(bridge, mul3(HB.sd, -.1*r))], .6);
      return s; },
  });
})();
