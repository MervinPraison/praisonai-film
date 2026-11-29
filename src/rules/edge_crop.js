/* rule edge_crop (review of f13feda, gap G5): a head or a major prop cut by the frame's edge. demo-cams 6.86 s (Mira's
   head cropped at the bottom-right corner; a bench slab cutting in at the left), demo-life 17.33 s (the tree trunk cut
   by the right edge), miras-letter 7.4 s (the house roof cut by the left edge), demo-worlds 10.08 s (the lamp shade by
   the bottom edge). A head (any face-bearing actor's head box) from 15% to 85% inside the frame, or a major prop (its
   standing pieces' box at least 4% of the frame and under 90% of its width and height) from 20% to 80% inside it across
   the left, right or bottom edge (a crown or a wall running off the top is the usual framing). The shoulder of an
   over-the-shoulder shot is let off. At two of the shot's start, middle and end. */
(() => {
  const inside = (b, vb) => { const w = Math.max(0, Math.min(b[2], vb[0] + vb[2]) - Math.max(b[0], vb[0])), h = Math.max(0, Math.min(b[3], vb[1] + vb[3]) - Math.max(b[1], vb[1]));
    return w * h / Math.max(1e-6, (b[2] - b[0]) * (b[3] - b[1])); };
  function at(W, t, built, seen, c, skip){ const S = PM.film.ruleScreen, out = [];
    return PM.film.inView(c, vb => {
      for (const a of Object.values(W.actors)){ if (!PM.film.HAS_FACE.includes(a.ch.kind) || (skip || []).includes(a.id)) continue;
        const q = W.pose(a.id, t); if (q.off || (q.fade != null && q.fade < .5)) continue;
        const hb = S.headBox(W, a.id, t); if (!hb) continue; const f = inside(hb, vb);
        if (f > .15 && f < .85) out.push(`${a.id}'s head cut by the frame edge`); }
      const A = vb[2] * vb[3];
      for (const p of S.propBoxes(built)){ const b = p.box, bw = b[2] - b[0], bh = b[3] - b[1];
        if (bw * bh < .04 * A || bw > .9 * vb[2] || bh > .9 * vb[3]) continue;
        const sides = (b[0] < vb[0] ? 1 : 0) + (b[2] > vb[0] + vb[2] ? 1 : 0) + (b[3] > vb[1] + vb[3] ? 1 : 0); if (!sides) continue;
        const cut = [Math.max(b[0], vb[0]), b[1], Math.min(b[2], vb[0] + vb[2]), Math.min(b[3], vb[1] + vb[3])];   // the top edge is not judged
        const f = Math.max(0, cut[2] - cut[0]) * Math.max(0, cut[3] - Math.max(cut[1], b[1])) / (bw * bh);
        if (f > .2 && f < .8) out.push(`the ${p.type || 'prop'} ${p.id} cut by the frame edge`); }
      return out; }); }
  PM.define('rule', 'edge_crop', {
    doc: 'a head or a major prop cut by the frame edge',
    weight: 6,                // a picture fault: when nothing passes, it outweighs a style rule (src/edit.js least bad)
    at,
    when: ctx => ctx.s.idiom !== 'establish',
    judge(ctx){ const { W, cam, ts, builtAt } = ctx, hits = {}, skip = cam.preset === 'over_shoulder' ? [].concat(cam.who || [], (cam.spec || {}).over || []) : [];
      const hidden = t => new Set(typeof cam.hide === 'function' ? cam.hide(t) : (cam.hide || []));   // a prop the camera hides is not drawn: never cut by its edge (cams2)
      for (const t of PM.film.ruleScreen.judgeTimes(ctx)){ const hd = hidden(t);
        for (const w of at(W, t, builtAt(t).filter(b => !hd.has(b.inst.id)), null, cam.at(t), skip)) hits[w] = (hits[w] || 0) + 1; }
      return Object.keys(hits).filter(w => hits[w] >= 2).slice(0, 1); },
  });
})();
