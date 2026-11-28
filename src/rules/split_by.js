/* rule split_by (moved out of src/edit.js's judge, docs/gaps.md M5): a prop splits the frame between two subjects. Runs in `order` 350 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'split_by', {
  doc: 'a prop splits the frame between two subjects',
  order: 350,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, ts, ids, splitBy } = ctx, why = [];
    const sp = ts.map((t, i) => splitBy(cam, ids[i], t)).find(Boolean); if (sp) why.push(`${sp[0]} splits the frame between ${sp[1]} and ${sp[2]}`);   // over a shoulder too
    return why;
  },
});
