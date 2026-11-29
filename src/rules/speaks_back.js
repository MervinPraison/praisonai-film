/* rule speaks_back (moved out of src/edit.js's judge, docs/gaps.md M5): the speaker speaks with their back to us. Runs in `order` 140 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'speaks_back', {
  doc: 'the speaker speaks with their back to us',
  order: 140,
  when: ctx => ctx.speaker,
  judge(ctx){
    const { cam, s, ts, speaker, lineTs, faceShown } = ctx, why = [];
    // and every 0.25 s of the line inside the shot (fk2: the reviewer looks at one still a second; a speaker turned away
    // between the line's two moments said it with their back to us)
    const dense = []; if (s.beat && s.beat.do === 'say' && s.beat.who === speaker)
      for (let t = Math.max(s.t0 + .1, s.beat.t0 + .3); t < Math.min(s.t1 - .05, s.beat.t1 - .1); t += .25) dense.push(t);
    if (![...ts.slice(1), ...lineTs, ...dense].every(t => faceShown(cam, speaker, t))) why.push(`${speaker} speaks with their back to us`);   // the face itself seen, from above too
    return why;
  },
});
