/* rule head_cut (moved out of src/edit.js's judge, docs/gaps.md M5): a head cut off by the frame. Runs in `order` 130 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'head_cut', {
  doc: 'a head cut off by the frame',
  order: 130,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, headCut } = ctx, why = [];
    const hc = ts.map(t => headCut(cam, t)).find(Boolean); if (hc) why.push(`cuts ${hc}'s head off`);
    return why;
  },
});
