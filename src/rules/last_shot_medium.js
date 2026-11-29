/* rule last_shot_medium (review of f13feda, gap G9a): the last shot keeps its subject at least at a medium.
   miras-letter 17.67 s: the last shot pulled back to the wide, Mira and the letter tiny for the final 2 s, the payoff
   lost. The last shot's subject (the shot's who, or whoever acts or speaks last), at the shot's middle and end, has a
   body at least 40% of the frame height or a face (brow to chin) at least 6% of it. */
(() => {
  const BODY_MIN = .4, FACE_MIN = .06;
  function size(W, id, t, c){ return PM.film.inView(c, vb => { const r = PM.film.bodyRect(W, id, t); return Math.min(r[3], vb[1] + vb[3]) - Math.max(r[1], vb[1]); }) / PM.film.inView(c, vb => vb[3]); }
  const lastWho = W => { const st = W.steps.filter(s => s.who && s.start != null && !s.bad && !s.failed && W.actors[s.who]).sort((a, b) => b.start - a.start)[0]; return st ? st.who : null; };
  function at(W, t, built, seen, c, who){ const id = who || lastWho(W); if (!id || W.pose(id, t).off) return [];
    const b = size(W, id, t, c), f = PM.film.HAS_FACE.includes(W.actors[id].ch.kind) ? PM.film.faceSize(W, c, id, t) : 0;
    return b < BODY_MIN && f < FACE_MIN ? [`the last shot holds ${id} below a medium (body ${Math.round(b * 100)}%, face ${Math.round(f * 100)}% of the frame)`] : []; }
  PM.define('rule', 'last_shot_medium', {
    doc: 'the last shot keeps its subject at a medium or closer',
    weight: 6,                // a picture fault: when nothing passes, it outweighs a style rule (src/edit.js least bad)
    at, lastWho,
    when: ctx => ctx.s.t1 >= ctx.W.duration - .05,
    judge(ctx){ const { W, cam, s } = ctx, who = (Array.isArray(s.who) ? s.who[0] : s.who) || lastWho(W), ts = [(s.t0 + s.t1) / 2, s.t1 - .25];
      const hits = ts.flatMap(t => at(W, t, null, null, cam.at(t), who)); return hits.length >= 2 ? [hits[0]] : []; },
  });
})();
