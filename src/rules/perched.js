/* rule perched (moved out of src/edit.js's judge, docs/gaps.md M5): someone looks perched on another's head. Runs in `order` 270 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'perched', {
  doc: 'someone looks perched on another\'s head',
  order: 270,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, on, keyTimes, perched } = ctx, why = [];
    const pr = [...ts, ...keyTimes(s)].map(t => perched(cam, t)).find(Boolean); if (pr) why.push(`${pr[0]} looks perched on ${pr[1]}'s head`);
    return why;
  },
});
