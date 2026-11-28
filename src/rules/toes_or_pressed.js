/* rule toes_or_pressed (moved out of src/edit.js's judge, docs/gaps.md M5): someone on another's toes or pressed into them (R4-8). Runs in `order` 410 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'toes_or_pressed', {
  doc: 'someone on another\'s toes or pressed into them (R4-8)',
  order: 410,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, keyTimes, toesOrPressed } = ctx, why = [];
    const tp = [...ts, ...keyTimes(s), ...Array.from({ length: Math.max(0, Math.floor((s.t1 - s.t0 - .2) / .25) + 1) }, (_, k) => s.t0 + .1 + .25 * k)].map(t => toesOrPressed(cam, t)).find(Boolean); if (tp) why.push(tp.join(' '));   // R4-8, every 0.25 s: someone walking up passes over the other's feet between the shot's moments
    return why;
  },
});
