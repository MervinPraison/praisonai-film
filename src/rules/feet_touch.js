/* rule feet_touch (moved out of src/edit.js's judge, docs/gaps.md M5): feet touch a prop's outline on screen (every 0.125 s of a walk). Runs in `order` 380 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'feet_touch', {
  doc: 'feet touch a prop\'s outline on screen (every 0.125 s of a walk)',
  order: 380,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, on, keyTimes, walkTimes, feetTouch } = ctx, why = [];
    // feet are judged every 0.125 s of the shot too (walkTimes, P54)
    const ftc = [...ts, ...keyTimes(s), ...walkTimes(s)].map(t => feetTouch(cam, t)).find(Boolean); if (ftc) why.push(`${ftc[0]}'s feet touch ${ftc[1]} on screen`);
    return why;
  },
});
