/* rule steam_on_body (moved out of src/edit.js's judge, docs/gaps.md M5): steam lined up with someone on screen. Runs in `order` 180 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'steam_on_body', {
  doc: 'steam lined up with someone on screen',
  order: 180,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, on, steamOnBody } = ctx, why = [];
    // a thin effect (steam) lined up with someone on screen reads as coming out of them (tea 20 s: the steam column
    // on the cat's chest): a tangency, so this angle is turned down for that moment (the steam itself is not hidden)
    const fxOn = steamOnBody(cam, ts); if (fxOn) why.push(`steam lines up with ${fxOn} on screen`);
    return why;
  },
});
