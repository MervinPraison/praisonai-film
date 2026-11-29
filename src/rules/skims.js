/* rule skims (moved out of src/edit.js's judge, docs/gaps.md M5): a flier skims the top of a prop. Runs in `order` 330 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'skims', {
  doc: 'a flier skims the top of a prop',
  order: 330,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, flightTimes, skims } = ctx, why = [];
    const sk = flightTimes(s).map(([a, t]) => [a, t, skims(cam, a, t)]).find(x => x[2]); if (sk) why.push(`${sk[0].who} skims the top of ${sk[2]} at ${sk[1].toFixed(1)} s`);
    return why;
  },
});
