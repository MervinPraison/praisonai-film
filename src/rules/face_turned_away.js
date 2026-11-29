/* rule face_turned_away (moved out of src/edit.js's judge, docs/gaps.md M5): the subject or the speaker shows the back of the head. Runs in `order` 200 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'face_turned_away', {
  doc: 'the subject or the speaker shows the back of the head',
  order: 200,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, s, ts, speaker, faceSeen, shows, whole } = ctx, why = [];
    // no back of the head filling a close or medium shot of a person (an over-the-shoulder shot shows the other face instead)
    // in every kind of shot: the subject and the speaker, when they are people, show their face by the middle of the shot (a turn too)
    // (the shoulder of an over-the-shoulder shot is let off only when the shot looks at someone's face: over her shoulder
    // onto a kettle is the back of her head for the whole shot)
    const shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];
    const onFace = (a => typeof a === 'string' && W.actors[a.split('.')[0]] && PM.film.HAS_FACE.includes(W.actors[a.split('.')[0]].ch.kind))((cam.params || {}).at);
    for (const id of [...new Set([s.who, speaker].filter(Boolean))]) if (W.actors[id] && PM.film.HAS_FACE.includes(W.actors[id].ch.kind) && !(onFace && shoulder.includes(id))
        && ![ts[1], s.t1 - .25, ts[2]].every(t => W.pose(id, t).off || faceSeen(cam, id, t, 95))){ why.push(`shows the back of ${id}'s head`); break; }   // the moments the measured test looks at too
    return why;
  },
});
