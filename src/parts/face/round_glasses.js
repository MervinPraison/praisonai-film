/* extra 'round_glasses' (extras: [round_glasses] or {type: round_glasses, color: '#...'}): small round wire glasses.
   Like the oval ones, a lens is drawn only over an eye that is drawn and never nearly edge-on. */
(function(){
  const LENS_MIN = .4;
  PM.define('part', 'round_glasses', {
    socket: 'face', layer: 'face', fits: ['human'], excludes: ['glasses'], order: 20,
    params: { color: '#8a6a2a' },
    doc: 'small round wire glasses',
    draw(F, look, ctx){ const r = F.s, HB = F.B, hc = ctx.sockets.head.o, gm = CAST.mat(ctx.params.color), { facesViewer, EYE_SEEN } = CAST;
      let s = '';
      for (const sg of [1, -1]){ const n = norm(add3(mul3(HB.fw, .93), mul3(HB.sd, .36*sg), mul3(HB.up, .16))), c = add3(hc, mul3(n, r*1.05));
        if (!facesViewer(n, EYE_SEEN)) continue;
        const ring = Array.from({ length: 16 }, (_, i) => { const a = i/16*2*Math.PI; return add3(c, mul3(HB.sd, .21*r*Math.cos(a)), mul3(HB.up, .21*r*Math.sin(a))); });
        if (PM.parts.lensAspect(ring) < LENS_MIN) continue;
        s += `<path d="${pd(ring)}" fill="#e8f4f8" fill-opacity=".3" stroke="${gm.d}" style="stroke-width:${(.06*r).toFixed(3)}px"/>`;
        s += line([add3(c, mul3(HB.sd, .21*r*sg)), add3(hc, mul3(HB.fw, .1*r), mul3(HB.sd, 1.0*r*sg), mul3(HB.up, .12*r))], .5); }
      const bridge = add3(hc, mul3(HB.fw, 1.04*r), mul3(HB.up, .14*r));
      if (facesViewer(HB.fw, .1)) s += `<path d="${pd([add3(bridge, mul3(HB.sd, .12*r)), add3(bridge, mul3(HB.up, .05*r)), add3(bridge, mul3(HB.sd, -.12*r))], false)}" fill="none" stroke="${gm.d}" style="stroke-width:${(.06*r).toFixed(3)}px"/>`;
      return s; },
  });
})();
