/* rule feet_touch_opening (moved out of src/edit.js's judge, docs/gaps.md M5): the opening wide: feet on a nearer prop's top edge (P66). Runs in `order` 490 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'feet_touch_opening', {
  doc: 'the opening wide: feet on a nearer prop\'s top edge (P66)',
  order: 490,
  when: ctx => ctx.s.idiom === 'establish',
  judge(ctx){
    const { cam, s, ts, on, walkTimes, feetTouch } = ctx, why = [];
    // the opening wide judges feet on a nearer prop's top edge too (demo-chars 1.2 s: Bo behind the house read as standing on its roof; P66)
    const fte = [...ts, ...walkTimes(s)].map(t => feetTouch(cam, t)).find(Boolean); if (fte) why.push(`${fte[0]}'s feet touch ${fte[1]} on screen`);
    return why;
  },
});
