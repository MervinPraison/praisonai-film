/* rule interpenetration (review of f13feda, gap G2): a body drawn through another body or through furniture. tea-time
   21.14 s (Nana's legs through the table's near leg), demo-worlds 5.46 s (her hand sunk into the counter top),
   street-corner 8.57 s (Priya pressed into Sam; Rex's snout in the bench end), demo-street 14.07 s (Sam's knees through
   the bench). Measured in the world, at the shot's start, middle and end, for whoever is in the frame:
   - two bodies: their footprints (film.extent, turned with the body), each shrunk to 70%, overlap;
   - a body and furniture (a prop defined with furniture: true: bench, table, chair, counter, mailbox, sofa, desk, shelf): a joint of the body (head,
     chest, hip, knees, ankles, hands) more than 0.04 of its height inside a piece of it. The seat someone sits in keeps
     their hip and thighs; a hand is let off up to 0.012 of the height (resting on a top: demo-worlds 5.46 s, Nana's hand 0.44 into the counter, 0.013).
   PM.get('rule', 'interpenetration').at(W, t, built) -> [why] is the world measure (the tests call it on the measured cut).
   Drawn in (fk1, round 9's fault kind 1: 25 lines, most of them a body clear of the prop in the world but drawn into
   it by the camera): someone standing whose BOTH feet are drawn behind one piece of a prop that stands nearer the
   camera, while their head is not, reads as standing in it (demo-worlds 6.5 s: the plant's leaves over Nana's shins and
   feet, "standing in the plant pot"; park-day 3.5 s: Nana behind the fence pickets, "the fence cutting her knees").
   Measured on the drawn pieces in screen space (each piece's projected box), not the prop's bounding box, and only on a
   camera: PM.get('rule', 'interpenetration').drawnIn(W, t, built, ids, c, hidden, vb) -> [why], called inside the camera's view
   (hidden: the ids of the props the camera hides at t, which are not drawn; vb: the frame, a foot outside it is not judged).
   A seated body is left out (legs under a table are the table's), as is the piece of the seat they sit on. */
(() => {
  const SHRINK = .7, DEEP = .04;
  const NAMES = { hip_l: 'left thigh', hip_r: 'right thigh', knee_l: 'left knee', knee_r: 'right knee', elbow_l: 'left arm', elbow_r: 'right arm', hand_l: 'left hand', hand_r: 'right hand' };
  const on = (W, id, t) => { const q = W.pose(id, t); return !q.off && !(q.fade != null && q.fade < .5); };
  const foot = (W, id, t, k) => { const q = W.pose(id, t), e = PM.film.extent(W, id), c = Math.cos(q.h || 0), s = Math.sin(q.h || 0);
    return { q, c, s, F: e.F * k, B: e.B * k, Wd: e.W * k }; };
  const inFoot = (f, x, y) => { const dx = x - f.q.x, dy = y - f.q.y, u = dx * f.c + dy * f.s, v = -dx * f.s + dy * f.c; return u <= f.F && u >= -f.B && Math.abs(v) <= f.Wd; };
  const ptsOf = f => { const out = []; for (const a of [-1, 0, 1]) for (const b of [-1, 0, 1]){ const u = a < 0 ? -f.B : a > 0 ? f.F : (f.F - f.B) / 2, v = b * f.Wd;
    out.push([f.q.x + u * f.c - v * f.s, f.q.y + u * f.s + v * f.c]); } return out; };
  const seatOf = (W, id, t) => { const s = W.steps.find(s => s.who === id && s.r.do === 'sit' && s.start <= t + .5 && !W.steps.some(x => x.who === id && x.r.do === 'stand' && x.start > s.start && x.start <= t));
    return s ? String((s.params || {}).on || '').split('.')[0] : null; };
  const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
  const lerp = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
  // the points judged on a person: the joints, and along every bone (upper arm, forearm, thigh, shin) at a quarter, half
  // and three quarters (calib: an arm through a chair post or a counter top, knees through a bench's back, passed between
  // the joints; the knee was the hip-ankle midpoint, which for a seated person is under the seat, not over its front).
  // Forearm points count as the hand (the hand's tolerance: a hand rests on a top); thigh points as the hip (the seat).
  // A kind without the limb joints (knee_l, elbow_l, shoulder_l) keeps the old joint set.
  function bodyPoints(an){
    const out = { head: an.head, chest: an.chest, hip: an.hip, ankle_l: an.foot_l, ankle_r: an.foot_r, hand_l: an.hand_l, hand_r: an.hand_r };
    for (const s of ['l', 'r']){
      const kn = an['knee_' + s] || mid(an.hip, an['foot_' + s]); out['knee_' + s] = kn;
      for (const k of [.25, .5, .75]){ out[`hip_${s}${k}`] = lerp(an.hip, kn, k); out[`knee_${s}${k}`] = lerp(kn, an['foot_' + s], k); }
      if (an['elbow_' + s] && an['shoulder_' + s]){ const sh = an['shoulder_' + s], el = an['elbow_' + s], hd = an['hand_' + s];
        out['elbow_' + s] = el;
        for (const k of [.25, .5, .75]){ out[`elbow_${s}${k}`] = lerp(sh, el, k); out[`hand_${s}${k}`] = lerp(el, hd, k); } } }
    return out; }
  const depthIn = (b, p) => Math.min(p[0] - b[0][0], b[1][0] - p[0], p[1] - b[0][1], b[1][1] - p[1], p[2] - b[0][2], b[1][2] - p[2]);
  function at(W, t, built, only){
    const ids = Object.keys(W.actors).filter(id => on(W, id, t) && (!only || only.includes(id))), out = [];
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++){
      const a = foot(W, ids[i], t, SHRINK), b = foot(W, ids[j], t, SHRINK);
      const za = W.pose(ids[i], t), zb = W.pose(ids[j], t); if (Math.abs((za.z || 0) - (zb.z || 0)) > .5 * Math.min(W.actors[ids[i]].H, W.actors[ids[j]].H)) continue;   // one up a ladder, the other below
      if (ptsOf(a).some(p => inFoot(b, ...p)) || ptsOf(b).some(p => inFoot(a, ...p))) out.push(`${ids[i]} and ${ids[j]} drawn through each other`); }
    for (const id of ids){ const A = W.actors[id]; if (A.ch.kind !== 'human') continue;
      let an; try { an = A.ch.anchors(W.pose(id, t), { base: W.base }); } catch (e) { continue; }
      const seat = seatOf(W, id, t), d = DEEP * A.H;
      const joints = bodyPoints(an);
      for (const { inst, parts } of built){ if (inst.cutaway || !(inst.def && inst.def.furniture)) continue;   // a prop defined with furniture: true (bench, table, chair, ...)
        const pcs = parts.filter(p => p.box && !p.flat).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box]);
        for (const [j, p] of Object.entries(joints)){ if (!p) continue;
          if (inst.id === seat && (j === 'hip' || j.startsWith('hip_'))) continue;   // sitting on it: the hip and thighs (the knees and shins are judged: through the back or the slats)
          const dd = pcs.reduce((m, b) => Math.max(m, depthIn(b, p)), -1e9);
          if (dd > d * (j.startsWith('hand') ? .3 : 1)) { out.push(`${id}'s ${NAMES[j.replace(/[\d.]+$/, '')] || j.replace('_', ' ')} drawn inside the ${inst.type} ${inst.id}`); break; } } } }
    return out; }
  // someone standing with both feet drawn behind nearer pieces of a prop, none of which also covers the head
  // (that is a body hidden behind it: hidden_behind / view_blocked judge it). Call inside the camera's view (P set).
  function drawnIn(W, t, built, ids, c, hidden, vb){
    const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, near = p => p[0] * V[0] + p[1] * V[1] + p[2] * V[2], out = [];
    // a piece as drawn: the convex outline of its eight corners on screen (a long rail seen at an angle is a thin slanted
    // band, not the big box round it)
    const hull = b => { const pts = []; for (const i of [0, 1]) for (const j of [0, 1]) for (const k of [0, 1]) pts.push(P(b[i][0], b[j][1], b[k][2]));
      const h = pts.sort((a, c) => a[0] - c[0] || a[1] - c[1]), cr = (o, a, c) => (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0]), lo = [], up = [];
      for (const x of h){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], x) <= 0) lo.pop(); lo.push(x); }
      for (const x of [...h].reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], x) <= 0) up.pop(); up.push(x); }
      return lo.slice(0, -1).concat(up.slice(0, -1)); };
    const inH = (v, H) => { if (H.length < 3) return false; const s = H.map((a, k) => { const c = H[(k + 1) % H.length]; return (c[0] - a[0]) * (v[1] - a[1]) - (c[1] - a[1]) * (v[0] - a[0]); });
      return s.every(x => x >= 0) || s.every(x => x <= 0); };
    for (const id of ids){ const A = W.actors[id], q = W.pose(id, t); if (!A || q.off || (q.sit || 0) > .5 || (q.alt || 0) > 1) continue;
      let an; try { an = A.ch.anchors(q, { base: W.base }); } catch (e) { continue; }
      const feet = [an.foot_l, an.foot_r].filter(Boolean); if (feet.length < 2 || !an.head) continue;
      const seat = seatOf(W, id, t), fs = feet.map(f => P(...f)), hd = P(...an.head);
      if (vb && fs.some(v => v[0] < vb[0] || v[0] > vb[0] + vb[2] || v[1] < vb[1] || v[1] > vb[1] + vb[3])) continue;   // a foot out of the frame is not drawn in anything
      for (const { inst, parts } of built){ if (inst.cutaway || inst.id === seat || (hidden && hidden.has(inst.id))) continue;   // a prop the camera hides is not drawn
        const pcs = parts.filter(p => p.box && !p.flat && !/steam\d*$/.test(p.id || '')).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box])
          .filter(b => b[1][2] - b[0][2] >= .05 * A.H);                                                            // a mat, a rug: not a thing to stand in
        if (feet.some(f => pcs.some(b => [0, 1, 2].every(k => f[k] >= b[0][k] && f[k] <= b[1][k])))) continue;     // standing on it / in it: the world measure's
        // nearer the camera than the foot, and drawn over it: every foot covered by some piece, the head by none
        const front = pcs.map(b => ({ b, H: hull(b), m: near([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2]) }));
        const hit = !front.some(x => inH(hd, x.H) && x.m > near(an.head))
          && feet.every((f, i) => front.some(x => x.m > near(f) && inH(fs[i], x.H)));
        if (hit){ out.push(`${id} drawn standing in the ${inst.type} ${inst.id}`); break; } } }
    return out; }
  // Drawn over (lane scr, round 9's screen-only lines): per person in the frame and per prop, on the camera (inside its
  // view): cover = share of the body's points (bodyPoints; an animal: points up its middle) under a NEARER piece's convex
  // screen outline; head = the head's own points (head, eye, mouth, top) under one; perch = how far the person's lowest
  // drawn point sits from the TOP edge of a FARTHER piece's outline (share of the body's height on screen; small = drawn
  // standing on it). The seat, a prop the camera hides, one in a hand and what they stand on in the world are left out.
  // -> [{id, kind, H, prop, type, cover, head, perch}] (raw numbers; drawnOver below turns them into reasons)
  function overMeasure(W, t, built, ids, c, hidden, vb){
    const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, near = p => p[0] * V[0] + p[1] * V[1] + p[2] * V[2], out = [], F = W.at ? W.at(t) : { taken: {}, moved: {} };
    for (const id of ids){ const A = W.actors[id], q = W.pose(id, t); if (!A || q.off || (q.fade != null && q.fade < .5)) continue;
      let an = null; try { an = A.ch.anchors(q, { base: W.base }); } catch (e) { an = null; }
      let pts, head;
      if (an && an.hip && an.foot_l){ pts = Object.values(bodyPoints(an)).filter(Boolean); head = [an.head, an.eye, an.mouth, an.top].filter(Boolean); }
      else { pts = [.05, .2, .35, .5, .65, .8].map(k => W.pos(id, t, k)); head = [W.pos(id, t, .9), W.pos(id, t, 1)]; }
      const sp = pts.map(p => P(...p)), sh = head.map(p => P(...p)), r = PM.film.bodyRect(W, id, t), bh = Math.max(1e-6, r[3] - r[1]);
      const low = an && an.foot_l ? [an.foot_l, an.foot_r].filter(Boolean) : [W.pos(id, t, 0)], lowS = low.map(p => P(...p)), dLow = Math.max(...low.map(near));
      const fy = Math.max(r[3], ...lowS.map(v => v[1])), fx = (r[0] + r[2]) / 2, seat = seatOf(W, id, t);
      for (const { inst, parts } of built){ if (inst.cutaway || inst.id === seat || (hidden && hidden.has(inst.id)) || (F.taken && F.taken[inst.id] && !(F.moved || {})[inst.id])) continue;
        const pcs = parts.filter(p => p.box && !p.flat && !/steam\d*$/.test(p.id || '')).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box])
          .filter(b => b[1][2] - b[0][2] >= .05 * A.H);
        if (!pcs.length) continue;
        if (low.some(f => pcs.some(b => [0, 1, 2].every(k => f[k] >= b[0][k] - .02 * A.H && f[k] <= b[1][k] + .02 * A.H)))) continue;   // standing on it (or in it: the world measure's)
        const fr = pcs.map(b => ({ b, H: hullOf(b), m: near([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2]) }));
        // a post: a standing piece at least half the person's height and three times as tall as it is wide (a lamp post, a
        // traffic light's pole). Only posts count for cover and head: a chair or a counter in front is normal staging
        // (least bad rose by 4 shots when every piece counted: demo-street 0 s "bakery across ada's head" as she came out
        // of its door, tea-time 4.78 s chair2, docs/gaps.md SCR)
        const post = x => { const d = [0, 1, 2].map(k => x.b[1][k] - x.b[0][k]); return d[2] >= .5 * A.H && d[2] >= 3 * Math.max(d[0], d[1]); };
        const fp = fr.filter(post);
        let cov = 0, cross = -1e9; const hitP = pts.map((p, i) => fp.some(x => x.m > near(p) && inHull(sp[i], x.H))); hitP.forEach(h => { if (h) cov++; });
        // crossing, not behind: a covered point higher than an uncovered one (a post across the body; a counter or a fence
        // in front covers everything below a line). Share of the height; > 0 = a covered point stands that much higher
        if (cov) { const zc = Math.max(...pts.filter((_, i) => hitP[i]).map(p => p[2])), un = pts.filter((_, i) => !hitP[i]).map(p => p[2]); if (un.length) cross = (zc - Math.min(...un)) / A.H; }
        const hd = head.some((p, i) => fp.some(x => x.m > near(p) && inHull(sh[i], x.H)));
        let perch = null;
        for (const x of fr){ if (x.m >= dLow) continue; const top = hullTopAt(x.H, fx); if (top == null) continue;
          const g = (fy - top) / bh; if (perch == null || Math.abs(g) < Math.abs(perch)) perch = g; }
        if (cov || hd || perch != null) out.push({ id, kind: A.ch.kind, H: A.H, prop: inst.id, type: inst.type || '', cover: cov / pts.length, cross: cross > -1e8 ? cross : null, head: hd, perch }); } }
    return out; }
  // the convex outline of a box's eight corners on screen, a point inside one, and its top edge (smallest y) at x
  function hullOf(b){ const pts = []; for (const i of [0, 1]) for (const j of [0, 1]) for (const k of [0, 1]) pts.push(P(b[i][0], b[j][1], b[k][2]));
    const h = pts.sort((a, c) => a[0] - c[0] || a[1] - c[1]), cr = (o, a, c) => (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0]), lo = [], up = [];
    for (const x of h){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], x) <= 0) lo.pop(); lo.push(x); }
    for (const x of [...h].reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], x) <= 0) up.pop(); up.push(x); }
    return lo.slice(0, -1).concat(up.slice(0, -1)); }
  function inHull(v, H){ if (H.length < 3) return false; const s = H.map((a, k) => { const c = H[(k + 1) % H.length]; return (c[0] - a[0]) * (v[1] - a[1]) - (c[1] - a[1]) * (v[0] - a[0]); });
    return s.every(x => x >= 0) || s.every(x => x <= 0); }
  function hullTopAt(H, x){ let top = null;
    for (let k = 0; k < H.length; k++){ const a = H[k], b = H[(k + 1) % H.length]; if ((a[0] - x) * (b[0] - x) > 0 || a[0] === b[0]) continue;
      const y = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]); if (top == null || y < top) top = y; }
    return top; }
  // the bars (lane scr, from round 9's screen-only lines vs the labelled ok frames: docs/gaps.md SCR): a nearer post
  // over a person's head, or over more than OVER_COVER of their body points while CROSSING it (a covered point
  // OVER_CROSS of their height above an uncovered one: a post through the body, not a counter in front of the legs)
  const OVER_COVER = .12, OVER_CROSS = .15;   // street-corner's traffic light 0.17 caught; ok frames reach 0.09
  function drawnOver(W, t, built, ids, c, hidden, vb){
    return overMeasure(W, t, built, ids, c, hidden, vb).filter(r => r.head || (r.cover > OVER_COVER && r.cross != null && r.cross > OVER_CROSS))
      .map(r => `${r.prop} drawn across ${r.id}${r.head ? "'s head" : ''}`); }
  PM.define('rule', 'interpenetration', {
    doc: 'a body drawn through another body or through furniture',
    weight: 6,                // a picture fault: when nothing passes, it outweighs a style rule (src/edit.js least bad)
    at, drawnIn, overMeasure, drawnOver,
    judge(ctx){
      const { W, cam, ts, VW, VH, builtAt, withView } = ctx, hits = {};
      for (const t of PM.film.ruleScreen.judgeTimes(ctx)){ const c = cam.at(t);
        const seen = withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH);
          return Object.keys(W.actors).filter(id => { const r = PM.film.bodyRect(W, id, t); return r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3]; }); });
        for (const w of at(W, t, builtAt(t), seen)) (hits[w] = hits[w] || 0), hits[w]++;
        const hid = new Set(typeof cam.hide === 'function' ? cam.hide(t) : (cam.hide || []));
        for (const w of withView(c, () => drawnIn(W, t, builtAt(t), seen, c, hid, frameBox(c.c, c.e, VW, VH)))) (hits[w] = hits[w] || 0), hits[w]++;
        for (const w of withView(c, () => drawnOver(W, t, builtAt(t), seen, c, hid, frameBox(c.c, c.e, VW, VH)))) (hits[w] = hits[w] || 0), hits[w]++; }
      return Object.keys(hits).slice(0, 1);
    },
  });
})();
