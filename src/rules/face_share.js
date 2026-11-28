/* rule face_share (moved out of src/edit.js's judge, docs/gaps.md M5): a shot of one person over 1.5 s shows their face under half of it. Runs in `order` 220 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'face_share', {
  doc: 'a shot of one person over 1.5 s shows their face under half of it',
  order: 220,
  when: ctx => ctx.s.idiom !== 'establish' && ctx.s.t1 - ctx.s.t0 > 1.5,
  judge(ctx){
    const { W, cam, s, ids, speaker, on, shows, faceShare } = ctx, why = [];
    // a shot of one person longer than 1.5 s shows their face (as much of it as a speaker's) for most of it, every 0.25 s,
    // unless they are walking away from us then (tea 9.9-13 s, ad7e3e5c: 3.1 s on the back of Nana's head at the counter;
    // an action at a counter is not walking away). P50
    const shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];
    const people = [...new Set(ids.flat())].filter(id => PM.film.HAS_FACE.includes(W.actors[id].ch.kind) && !shoulder.includes(id));
    if (people.length === 1){ const fs = faceShare(cam, people[0], s.t0, s.t1); if (fs < .5) why.push(`shows ${people[0]}'s face for only ${Math.round(fs * 100)}% of the shot`); }
    return why;
  },
});
