/* rule flies_against_nothing (moved out of src/edit.js's judge, docs/gaps.md M5): a flier with no landmark in frame. Runs in `order` 340 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'flies_against_nothing', {
  doc: 'a flier with no landmark in frame',
  order: 340,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, s, ts, keyTimes, actionsIn, landmarkIn } = ctx, why = [];
    const fl = actionsIn(s).filter(x => x.a.do === 'fly' && !s.insert).flatMap(x => [...ts, ...keyTimes(s)].filter(t => t >= x.a.t0 + .2 && t <= x.a.t1 - .2 && (W.pose(x.a.who, t).alt || 0) > 1).map(t => [x.a, t])).find(([a, t]) => !landmarkIn(cam, t, a));
    if (fl) why.push(`${fl[0].who} flies against nothing at ${fl[1].toFixed(1)} s (no landmark in frame)`);
    return why;
  },
});
