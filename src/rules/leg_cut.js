/* rule leg_cut (moved out of src/edit.js's judge, docs/gaps.md M5): a frame bottom through the legs below the knee. Runs in `order` 170 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'leg_cut', {
  doc: 'a frame bottom through the legs below the knee',
  order: 170,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, ts, legCut } = ctx, why = [];
    // a person's legs run off the bottom only above the knees: never a frame bottom through the shins, ankles or shoes
    // (tea 2.5 s and 6 s, 12308966: a medium cut through Nana's shoes). Feet in with a margin, or the knees off too. P42
    const shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];
    const lc = ts.map(t => legCut(cam, t, shoulder)).find(Boolean); if (lc) why.push(`cuts ${lc} through the legs below the knee`);
    return why;
  },
});
