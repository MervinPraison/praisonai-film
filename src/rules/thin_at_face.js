/* rule thin_at_face (moved out of src/edit.js's judge, docs/gaps.md M5): a thin prop drawn touching a head. Runs in `order` 420 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'thin_at_face', {
  doc: 'a thin prop drawn touching a head',
  order: 420,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, thinAtFace } = ctx, why = [];
    const taf = ts.map(t => thinAtFace(cam, t)).find(Boolean); if (taf) why.push(`${taf[0]} drawn touching ${taf[1]}'s head`);
    return why;
  },
});
