/* rule feet_on_water (moved out of src/edit.js's judge, docs/gaps.md M5): someone looks as if standing in water. Runs in `order` 370 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'feet_on_water', {
  doc: 'someone looks as if standing in water',
  order: 370,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, keyTimes, feetOnWater } = ctx, why = [];
    const fw = [...ts, ...keyTimes(s)].map(t => feetOnWater(cam, t)).find(Boolean); if (fw) why.push(`${fw[0]} looks as if standing in ${fw[1]}`);
    return why;
  },
});
