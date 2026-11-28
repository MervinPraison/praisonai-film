/* cut rule blend_into_pin: a pin that blends in: the eased move from this camera to the pin's is judged by the turn
   rule too (src/cameras/_blend.js; PM.film.SWING degrees a second). Not judged on a pinned shot itself. Moved verbatim
   from src/edit.js (eng). */
PM.define('cut', 'blend_into_pin', {
  doc: 'the blend into the pinned shot after turns no faster than the swing limit',
  order: 400,
  when: ctx => !ctx.pin && !!ctx.s.nextPin && !!ctx.s.nextPin.blend && !!PM.film.blendCamera,
  judge({ cam, s }){
    const b = s.nextPin.blend, mv = PM.film.blendCamera(cam, s.nextPin.cam, s.t1, b, '_judged'), sw = PM.film.swingOf(mv.at, s.t1, s.t1 + b);
    return sw.deg > PM.film.SWING ? [`the blend into the pinned shot after turns ${Math.round(sw.deg)} degrees a second`] : [];
  },
});
