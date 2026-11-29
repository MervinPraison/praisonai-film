/* rule small_hand (moved out of src/edit.js's judge, docs/gaps.md M5): an insert's hand drawn too small to read. Runs in `order` 320 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'small_hand', {
  doc: 'an insert\'s hand drawn too small to read',
  order: 320,
  when: ctx => ctx.s.idiom !== 'establish' && ctx.s.insert,
  judge(ctx){
    const { cam, s, smallHand } = ctx, why = [];
    if (smallHand(cam, s)) why.push(`${s.who}'s hand is drawn too small to read`);
    return why;
  },
});
