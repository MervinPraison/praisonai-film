/* rule prop_on_edge (moved out of src/edit.js's judge, docs/gaps.md M5): a prop looks as if standing on another's edge. Runs in `order` 400 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'prop_on_edge', {
  doc: 'a prop looks as if standing on another\'s edge',
  order: 400,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, ts, on, propOnEdge } = ctx, why = [];
    const poe = ts.map(t => propOnEdge(cam, t)).find(Boolean); if (poe) why.push(`${poe[0]} looks as if standing on ${poe[1]}`);
    return why;
  },
});
