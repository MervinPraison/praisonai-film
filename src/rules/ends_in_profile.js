/* rule ends_in_profile (moved out of src/edit.js's judge, docs/gaps.md M5): the closing shot ends on its person in profile. Runs in `order` 230 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'ends_in_profile', {
  doc: 'the closing shot ends on its person in profile',
  order: 230,
  when: ctx => ctx.s.t1 > ctx.D - .05 && ctx.s.idiom !== 'establish' && !ctx.s.pair,
  judge(ctx){
    const { W, cam, s, ts, speaker, on, faceSeen, shows } = ctx, why = [];
    // the closing shot shows its person's face at least three-quarter on, never in profile (park 34-36 s, 537ba0bc: Nana's
    // glasses one dark lens at the edge of a profile). A two-shot of a pair may show them in profile to each other. P56
    const en = [...new Set([s.who, speaker].filter(id => id && W.actors[id] && PM.film.HAS_FACE.includes(W.actors[id].ch.kind)))];
    const pf = en.find(id => ![ts[1], s.t1 - .25, ts[2]].every(t => W.pose(id, t).off || faceSeen(cam, id, t, 60))); if (pf) why.push(`ends on ${pf} in profile`);
    return why;
  },
});
