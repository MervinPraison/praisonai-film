/* rule back_fill (moved out of src/edit.js's judge, docs/gaps.md M5): someone's back fills more than 10% of the frame. Runs in `order` 360 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'back_fill', {
  doc: 'someone\'s back fills more than 10% of the frame',
  order: 360,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, s, ts, on, castIds, faceSeen, backFill } = ctx, why = [];
    const shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [], backs = {};
    for (const t of ts) for (const id of castIds) if (on(id, t) && !shoulder.includes(id) && PM.film.HAS_FACE.includes(W.actors[id].ch.kind) && !(W.pose(id, t).fade < .5) && !faceSeen(cam, id, t, 110)){
      const f = backFill(cam, id, t); if (f > .1) (backs[id] = backs[id] || []).push(f); }
    const bk = Object.entries(backs).find(([, v]) => v.length >= 2); if (bk) why.push(`${bk[0]}'s back fills ${Math.round(Math.max(...bk[1]) * 100)}% of the frame`);
    return why;
  },
});
