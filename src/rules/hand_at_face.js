/* rule hand_at_face (moved out of src/edit.js's judge, docs/gaps.md M5): a hand drawn at another's face. Runs in `order` 300 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'hand_at_face', {
  doc: 'a hand drawn at another\'s face',
  order: 300,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, handAtFace } = ctx, why = [];
    const haf = handAtFace(cam, s); if (haf) why.push(`${haf[0]}'s hand is drawn at ${haf[1]}'s face at ${haf[2].toFixed(1)} s`);
    return why;
  },
});
