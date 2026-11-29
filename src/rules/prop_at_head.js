/* rule prop_at_head (moved out of src/edit.js's judge, docs/gaps.md M5): a prop drawn at someone's head or shoulders. Runs in `order` 390 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'prop_at_head', {
  doc: 'a prop drawn at someone\'s head or shoulders',
  order: 390,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, propAtHead } = ctx, why = [];
    const pah = ts.map(t => propAtHead(cam, t)).find(Boolean); if (pah) why.push(`${pah[0]} drawn at ${pah[1]}'s head or shoulders`);
    return why;
  },
});
