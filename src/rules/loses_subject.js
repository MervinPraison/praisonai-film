/* rule loses_subject (moved out of src/edit.js's judge, docs/gaps.md M5): the subject leaves the frame. Runs in `order` 100 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'loses_subject', {
  doc: 'the subject leaves the frame',
  order: 100,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, ts, ids, shows } = ctx, why = [];
    if (!ts.every((t, i) => !ids[i].length || shows(cam, ids[i], t))) why.push('loses the subject out of frame');
    return why;
  },
});
