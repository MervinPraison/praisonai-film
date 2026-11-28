/* rule hand_on_head (moved out of src/edit.js's judge, docs/gaps.md M5): a waving hand drawn on a head. Runs in `order` 290 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'hand_on_head', {
  doc: 'a waving hand drawn on a head',
  order: 290,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, on, handOnHead } = ctx, why = [];
    const hoh = handOnHead(cam, s); if (hoh) why.push(`${hoh}'s waving hand is drawn on the head`);
    return why;
  },
});
