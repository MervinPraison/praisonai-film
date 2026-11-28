/* rule view_blocked (moved out of src/edit.js's judge, docs/gaps.md M5): a solid prop between the camera and a main actor in frame. Runs in `order` 110 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'view_blocked', {
  doc: 'a solid prop between the camera and a main actor in frame',
  order: 110,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, ts, ids, VW, VH, main, on, withView, blocked } = ctx, why = [];
    // every main actor whose head is in the frame must be seen, not only the subject (a pole across a face)
    const inFrame = (id, t) => { const c = cam.at(t); return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), q = P(...W.pos(id, t, .85));
      return q[0] > vb[0] && q[0] < vb[0] + vb[2] && q[1] > vb[1] && q[1] < vb[1] + vb[3]; }); };
    const who = (t, i) => [...new Set([...ids[i], ...[...main].filter(id => on(id, t) && inFrame(id, t))])];
    const b = [...new Set(ts.flatMap((t, i) => blocked(cam, who(t, i), t)))]; if (b.length) why.push(`view blocked by ${b.join(', ')}`);
    return why;
  },
});
