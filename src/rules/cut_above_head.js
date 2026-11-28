/* rule cut_above_head (moved out of src/edit.js's judge, docs/gaps.md M5): a prop cut by the top edge hanging over a head (R4-7). Runs in `order` 450 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'cut_above_head', {
  doc: 'a prop cut by the top edge hanging over a head (R4-7)',
  order: 450,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, ids, speaker, cutAboveHead } = ctx, why = [];
    const cah = ts.map((t, i) => cutAboveHead(cam, t, [...new Set([...ids[i], ...(speaker ? [speaker] : [])])])).find(Boolean); if (cah) why.push(`${cah[0]} cut by the top edge over ${cah[1]}'s head`);
    return why;
  },
});
