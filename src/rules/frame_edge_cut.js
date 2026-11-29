/* rule frame_edge_cut (moved out of src/edit.js's judge, docs/gaps.md M5): somebody cut by the frame edge. Runs in `order` 160 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'frame_edge_cut', {
  doc: 'somebody cut by the frame edge',
  order: 160,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, s, ts, ids } = ctx, why = [];
    const tight = (cam.frames || [0])[0] > .05, shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];
    const subj = (t, i) => ids[i].filter(id => !shoulder.includes(id));
    // nobody cut by the frame edge (the subject of a close or medium shot may run off the bottom; the shoulder of an over-the-shoulder shot is meant to)
    const person = id => PM.film.HAS_FACE.includes(W.actors[id].ch.kind);   // a person's legs may run off the bottom of a close shot; an animal is never cut
    const ec = ts.map((t, i) => PM.film.edgeCut(W, cam.at(t), t, { bottomOK: tight ? subj(t, i).filter(person) : [], skip: shoulder })).find(x => x.length);
    if (ec) why.push(`cuts ${ec.join(', ')} by the frame edge`);
    return why;
  },
});
