/* rule thirds_side (moved out of src/edit.js's judge, docs/gaps.md M5): conversation thirds: each of the pair keeps their side. Runs in `order` 250 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'thirds_side', {
  doc: 'conversation thirds: each of the pair keeps their side',
  order: 250,
  when: ctx => ctx.TH,
  judge(ctx){
    const { W, cam, ts, TH, VW, VH, on, withView } = ctx, why = [];
    const sw = ts.slice(1).find(t => { const c = cam.at(t); return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), q = TH.map(id => on(id, t) ? P(...PM.film.headAt(W, id, t)) : null);
        const inF = v => v && v[0] > vb[0] && v[0] < vb[0] + vb[2] && v[1] > vb[1] && v[1] < vb[1] + vb[3]; return inF(q[0]) && inF(q[1]) && q[0][0] > q[1][0]; }); });
    if (sw != null) why.push(`${TH[0]} is on the right of ${TH[1]} (thirds: ${TH[0]} keeps the left)`);
    return why;
  },
});
