/* cut rule jump_after_pin: no jump cut into the pinned shot after (a cut, not a blend): a new angle or a clearly
   different size at the cut. Not judged on a pinned shot itself. Moved verbatim from src/edit.js (eng). */
PM.define('cut', 'jump_after_pin', {
  doc: 'not a jump cut into the pinned shot after',
  order: 300,
  when: ctx => !ctx.pin && !!ctx.s.nextPin && !ctx.s.nextPin.blend,
  judge({ cam, s, o, angleBetween }){
    const pa = cam.at(s.t1), na = s.nextPin.cam.at(s.t1), a = angleBetween(pa, na), size = Math.max(pa.e / na.e, na.e / pa.e);
    return a < o.angle && size < (o.size_change || 1.8) ? [`only ${a.toFixed(0)} degrees and ${size.toFixed(1)}x the size of the pinned shot after`] : [];
  },
});
