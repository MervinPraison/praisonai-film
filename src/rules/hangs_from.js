/* rule hangs_from (R4-9): a prop on the ground drawn with its top on the bottom edge of a raised piece behind it (a tree's
   crown, 8 or more up) reads as hanging from it (demo-life 17.8 s: the mailbox under the crown). Its top on screen within
   0.08 of its drawn height of that edge, across a third of its width. An edit rule is one file here (docs/gaps.md M5):
   PM.define('rule', NAME, {doc, when(ctx), judge(ctx) -> [why, ...]}); ctx: W, cam, s (the shot), ts (its start, middle
   and end), ids, speaker, VW, VH, and the edit's helpers withView, viewVec, builtAt, keyTimes (src/edit.js). */
PM.define('rule', 'hangs_from', {
  doc: 'a prop on the ground drawn hanging from a crown behind it',
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { W, cam, ts, VW, VH, withView, viewVec, builtAt } = ctx;
    const at = t => { const c = cam.at(t);
      return withView(c, () => { const V = viewVec(c), vb = frameBox(c.c, c.e, VW, VH), bl = builtAt(t);
        const scr = b => { const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
          return [Math.min(...pts.map(v => v[0])), Math.min(...pts.map(v => v[1])), Math.max(...pts.map(v => v[0])), Math.max(...pts.map(v => v[1]))]; };
        const pcs = parts => parts.filter(p => p.box && !p.flat && !/steam\d*$/.test(p.id || '')).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box]);
        // a crown, not a counter's top: under half its footprint has the prop's own pieces below it (a trunk is thin)
        const openUnder = (pb, all) => { const A0 = (pb[1][0] - pb[0][0]) * (pb[1][1] - pb[0][1]) || 1e-6;
          return all.filter(o => o !== pb && o[1][2] <= pb[0][2] + .5).reduce((a, o) => a + Math.max(0, Math.min(o[1][0], pb[1][0]) - Math.max(o[0][0], pb[0][0])) * Math.max(0, Math.min(o[1][1], pb[1][1]) - Math.max(o[0][1], pb[0][1])), 0) < .5 * A0; };
        for (const { inst: a, parts: qa } of bl){ if (a.cutaway) continue; const pa = pcs(qa); if (!pa.length || Math.min(...pa.map(b => b[0][2])) > W.base + 1) continue;
          const lo = [0, 1, 2].map(k => Math.min(...pa.map(b => b[0][k]))), hi = [0, 1, 2].map(k => Math.max(...pa.map(b => b[1][k]))), A = scr([lo, hi]), ah = A[3] - A[1];
          if (A[2] < vb[0] || A[0] > vb[0] + vb[2] || A[3] < vb[1] || A[1] > vb[1] + vb[3]) continue;
          const da = dot(V, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]);
          for (const { inst: b, parts: qb } of bl){ if (b === a || b.cutaway || !(b.def && b.def.canopy)) continue; const all = pcs(qb);   // a crown (a kettle on a stove, a shelter's roof over a car: not judged)
            for (const pb of all){ if (pb[0][2] < W.base + 8 || dot(V, boxMid(pb)) >= da || !openUnder(pb, all)) continue;
              const B = scr(pb), w = Math.min(A[2], B[2]) - Math.max(A[0], B[0]);
              if (w > .33 * (A[2] - A[0]) && A[1] > B[3] - .25 * ah && A[1] < B[3] + .08 * ah) return [a.id, b.id]; } } }
        return null; }); };
    const hf = ts.map(at).find(Boolean);
    return hf ? [`${hf[0]} looks as if hanging from ${hf[1]}`] : [];
  },
});
