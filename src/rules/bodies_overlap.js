/* rule bodies_overlap (moved out of src/edit.js's judge, docs/gaps.md M5): two bodies drawn over each other, every 0.25 s. Runs in `order` 310 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'bodies_overlap', {
  doc: 'two bodies drawn over each other, every 0.25 s',
  order: 310,
  weight: 6,                // a picture fault: when nothing passes, it outweighs a style rule (src/edit.js least bad)
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, keyTimes, bodiesOverlap } = ctx, why = [];
    // two bodies over each other, every 0.25 s of the shot: a passer-by crosses between the shot's own moments
    const sk = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [], bo = [...ts, ...keyTimes(s), ...Array.from({ length: Math.floor((s.t1 - s.t0) / .25) }, (_, k) => s.t0 + .125 + .25 * k)].map(t => bodiesOverlap(cam, t, sk)).find(Boolean); if (bo) why.push(`${bo[0]} and ${bo[1]} are drawn over each other`);
    return why;
  },
});
