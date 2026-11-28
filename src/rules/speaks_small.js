/* rule speaks_small (moved out of src/edit.js's judge, docs/gaps.md M5): the speaker's face too small to see. Runs in `order` 150 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'speaks_small', {
  doc: 'the speaker\'s face too small to see',
  order: 150,
  when: ctx => ctx.speaker && PM.film.HAS_FACE.includes(ctx.W.actors[ctx.speaker].ch.kind),
  judge(ctx){
    const { W, cam, ts, speaker, FACE_MIN } = ctx, why = [];
    const fs = Math.min(...ts.slice(1).map(t => PM.film.faceSize(W, cam.at(t), speaker, t)));
    if (fs < FACE_MIN) why.push(`${speaker} speaks too small to see (face ${(fs * 100).toFixed(1)}% of the frame height)`);
    return why;
  },
});
