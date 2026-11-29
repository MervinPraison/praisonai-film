/* rule tall_behind (moved out of src/edit.js's judge, docs/gaps.md M5): something tall straight up behind a head (P56, R4-1). Runs in `order` 440 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'tall_behind', {
  doc: 'something tall straight up behind a head (P56, R4-1)',
  order: 440,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, ids, speaker, tallBehind, walkTimes } = ctx, why = [];
    const who0 = [...new Set([...(s.pair || (s.who ? [s.who] : [])), ...(speaker ? [speaker] : [])])];
    const tbh = ts.map((t, i) => tallBehind(cam, t, [...new Set([...ids[i], ...(speaker ? [speaker] : [])])])).find(Boolean)
      || (['moving', 'arriving'].includes(s.idiom) && who0.length ? walkTimes(s).map(t => tallBehind(cam, t, who0)).find(Boolean) : null);
    if (tbh) why.push(`${tbh[0]} stands straight up behind ${tbh[1]}'s head`);
    return why;
  },
});
