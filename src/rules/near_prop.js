/* rule near_prop (moved out of src/edit.js's judge, docs/gaps.md M5): a near prop covers more than a quarter of the frame. Runs in `order` 240 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'near_prop', {
  doc: 'a near prop covers more than a quarter of the frame',
  order: 240,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, ts, ids, foreground } = ctx, why = [];
    const fg = Math.max(...ts.map((t, i) => foreground(cam, ids[i], t))); if (fg > .25) why.push(`a near prop covers ${Math.round(fg * 100)}% of the frame`);
    return why;
  },
});
