/* helpers the review rules share (docs/gaps.md G): screen boxes of what a frame shows, in the projection's units. Call
   inside PM.film.inView (the view set to the camera). PM.film.ruleScreen.{headBox, propBoxes, actorBoxes} */
(() => {
  const scr = pts => { const xs = pts.map(v => v[0]), ys = pts.map(v => v[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };
  const boxPts = b => { const out = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) out.push(P(b[x][0], b[y][1], b[z][2])); return out; };
  const headBox = (W, id, t) => { const q = W.pose(id, t); let an; try { an = W.actors[id].ch.anchors(q, { base: W.base }); } catch (e) { return null; }
    const r = (an.top[2] - an.head[2]) / 1.25; return scr([[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => P(an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]))); };
  // every prop's standing pieces as one screen box each (ground decals and steam left out)
  const propBoxes = built => built.filter(b => !b.inst.cutaway).map(({ inst, parts }) => {
    const pcs = parts.filter(p => p.box && !p.flat && !/steam\d*$/.test(p.id || '')).map(p => p.box); if (!pcs.length) return null;
    return { id: inst.id, type: inst.type || '', box: scr(pcs.flatMap(boxPts)), pieces: pcs.map(b => scr(boxPts(b))) }; }).filter(Boolean);
  const actorBoxes = (W, t) => Object.keys(W.actors).filter(id => { const q = W.pose(id, t); return !q.off && !(q.fade != null && q.fade < .5); }).map(id => ({ id, box: PM.film.bodyRect(W, id, t) }));
  // the times a review rule judges a shot at: the edit's own (start + 0.05, middle, end - 0.05, the line's) and the ones the
  // review tests measure (start + 0.25, middle, end - 0.25), so a shot the edit passes is never failed at a moment it skipped (rs3)
  const judgeTimes = ctx => { const s = ctx.s; return [...new Set([...ctx.ts, s.t0 + .25, (s.t0 + s.t1) / 2, s.t1 - .25].filter(t => t >= s.t0 && t < s.t1).map(t => +t.toFixed(3)))].sort((a, b) => a - b); };
  PM.film.ruleScreen = { scr, boxPts, headBox, propBoxes, actorBoxes, judgeTimes };
})();
