/* rule face_covered (moved out of src/edit.js's judge, docs/gaps.md M5): a face covered by another actor or crossed by a prop. Runs in `order` 190 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'face_covered', {
  doc: 'a face covered by another actor or crossed by a prop',
  order: 190,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, s, ts, ids, speaker, on, partsAt } = ctx, why = [];
    // nobody's face covered by another actor (the subject and the speaker: face and waist) or crossed by a prop (a pole)
    const shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];
    const subj = (t, i) => ids[i].filter(id => !shoulder.includes(id));
    const parts = t => partsAt(t);
    for (const [i, t] of ts.entries()){ const c = cam.at(t), main1 = [...new Set([...subj(t, i), ...(speaker && on(speaker, t) ? [speaker] : [])])];
      const faces = Object.keys(W.actors).filter(id => on(id, t) && !shoulder.includes(id) && PM.film.faceInFrame(W, c, id, t));
      const cov = faces.map(id => [id, PM.film.coveredBy(W, c, id, t, main1.includes(id))]).find(x => x[1]);
      if (cov){ why.push(`${cov[0]} hidden behind ${cov[1]}`); break; }
      const pole = faces.map(id => [id, PM.film.propOnFace(W, c, id, t, parts(t))]).find(x => x[1]);
      if (pole){ why.push(`${pole[1]} crosses ${pole[0]}'s face`); break; } }
    return why;
  },
});
