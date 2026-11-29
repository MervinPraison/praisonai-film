/* rule too_far_out (moved out of src/edit.js's judge, docs/gaps.md M5): a small picture in an empty frame. Runs in `order` 500 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'too_far_out', {
  doc: 'a small picture in an empty frame',
  order: 500,
  judge(ctx){
    const { cam, s, ts, ids, FILL, fillOf } = ctx, why = [];
    const fl = fillOf(cam, ids[1], ts[1]);                      // never a small picture in an empty frame
    if (s.idiom === 'establish' ? fl.set < FILL.establish : (ids[1].length && fl.subj < FILL.subject && fl.set < FILL.full))
      why.push(`too far out (set ${Math.round(fl.set * 100)}% of the width, subject ${Math.round(fl.subj * 100)}% of the height)`);
    return why;
  },
});
