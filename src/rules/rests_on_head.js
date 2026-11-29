/* rule rests_on_head (moved out of src/edit.js's judge, docs/gaps.md M5): a prop drawn resting on a head. Runs in `order` 430 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'rests_on_head', {
  doc: 'a prop drawn resting on a head',
  order: 430,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, on, restsOnHead } = ctx, why = [];
    const roh = ts.map(t => restsOnHead(cam, t)).find(Boolean); if (roh) why.push(`${roh[0]} drawn resting on ${roh[1]}'s head`);
    return why;
  },
});
