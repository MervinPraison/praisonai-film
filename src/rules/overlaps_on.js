/* rule overlaps_on (moved out of src/edit.js's judge, docs/gaps.md M5): someone drawn on another. Runs in `order` 280 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'overlaps_on', {
  doc: 'someone drawn on another',
  order: 280,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, on, keyTimes, overlapsOn } = ctx, why = [];
    const ov = [...ts, ...keyTimes(s)].map(t => overlapsOn(cam, t)).find(Boolean); if (ov) why.push(`${ov[0]} is drawn on ${ov[1]}`);
    return why;
  },
});
