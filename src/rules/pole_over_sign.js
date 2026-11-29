/* rule pole_over_sign (moved out of src/edit.js's judge, docs/gaps.md M5): a pole drawn across a shop's sign in a wide (R4-6). Runs in `order` 460 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'pole_over_sign', {
  doc: 'a pole drawn across a shop\'s sign in a wide (R4-6)',
  order: 460,
  when: ctx => ctx.s.idiom === 'establish' || ['master', 'wide'].includes(ctx.cam.preset),
  judge(ctx){
    const { cam, ts, poleOverSign } = ctx, why = [];
    const pos = ts.map(t => poleOverSign(cam, t)).find(Boolean); if (pos) why.push(`${pos[0]} drawn across the ${pos[1]} sign`);   // the wides, the opening too, where a street is read (R4-6; in a tracking shot the signs slide past)
    return why;
  },
});
