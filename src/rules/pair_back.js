/* rule pair_back (moved out of src/edit.js's judge, docs/gaps.md M5): a two-shot shows one of the pair's back. Runs in `order` 210 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'pair_back', {
  doc: 'a two-shot shows one of the pair\'s back',
  order: 210,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, shows, pairBack } = ctx, why = [];
    // the shot's start, middle and end, and every 0.25 s between (fk2: the reviewer looks at one still a second; a pair
    // that turns away between the three moments read as a back on screen)
    const at = [s.t0 + .25, ts[1], s.t1 - .25]; for (let t = s.t0 + .5; t < s.t1 - .25; t += .25) at.push(t);
    const pb = pairBack(cam, s, at); if (pb) why.push(`shows ${pb[0]}'s back in a two-shot (face share ${pb[1].toFixed(2)})`);
    return why;
  },
});
