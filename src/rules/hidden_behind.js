/* rule hidden_behind (moved out of src/edit.js's judge, docs/gaps.md M5): the shot's subject hidden behind something. Runs in `order` 120 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'hidden_behind', {
  doc: 'the shot\'s subject hidden behind something',
  order: 120,
  when: ctx => ctx.s.who && ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, s, hiddenBy } = ctx, why = [];
    const hb = [s.t0 + .25, (s.t0 + s.t1) / 2, s.t1 - .25].map(t => !W.pose(s.who, t).off && hiddenBy(cam, s.who, t)).find(Boolean); if (hb) why.push(`${s.who} hidden behind ${hb}`);
    return why;
  },
});
