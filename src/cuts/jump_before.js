/* cut rule jump_before: no jump cut from the shot before: a new angle (the edit's `angle`, 30 degrees) or a clearly
   different shot size (`size_change`, 1.8 times closer or wider). A pin that blends in is the author's move: not judged.
   A cut rule is one file here (docs/gaps.md M5): PM.define('cut', NAME, {doc, order, when(ctx), judge(ctx) -> [why]});
   ctx: W, cam, s (the shot), ts, prev (the shot before: {cam, ...}), line, sides, o (the edit's options), pin (judging a
   pinned shot), angleBetween, sideOf (src/edit.js). Moved verbatim from src/edit.js (eng). */
PM.define('cut', 'jump_before', {
  doc: 'not a jump cut from the shot before (a new angle or a clearly different size)',
  order: 100,
  when: ctx => !!ctx.prev && !(ctx.pin && ctx.s.pin.blend),
  judge({ cam, s, prev, o, angleBetween }){
    const pa = prev.cam.at(s.t0), na = cam.at(s.t0), a = angleBetween(pa, na), size = Math.max(pa.e / na.e, na.e / pa.e);
    return a < o.angle && size < (o.size_change || 1.8) ? [`only ${a.toFixed(0)} degrees and ${size.toFixed(1)}x the size of the shot before`] : [];
  },
});
