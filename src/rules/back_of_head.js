/* rule back_of_head (review of f13feda, gap 1): a person turned more than three-quarters away (the face not seen within
   110 degrees) whose head, as drawn, fills more than 15% of the frame, or covers a third of the speaker's head, or is drawn over twice the speaker's head: demo-chars
   2.8-5.2 s, Bo's back of head filled the frame and half hid Mira; the shoulder of an over-the-shoulder shot was let off
   whatever its size. A three-quarter back is fine. At two of the shot's start, middle and end.
   PM.get('rule', 'back_of_head').at(W, t, built, seen, c, speaker) is the same measure at one time on one camera (calib,
   docs/gaps.md "Calibration": without it the rule could not be measured per shot, so the labels caught 0 of 10); the
   speaker defaults to whoever is saying a line at t. */
const BACK_HEAD_FILL = .15, BACK_HEAD_COVER = .33, BACK_HEAD_BIG = 2;
// calib (docs/gaps.md "Calibration"): what the reviewer flagged as a back of head was a MAIN person (head drawn at least
// BACK_MAIN of the biggest head in the picture) turned away, at any size: demo-cams 2.8 s, Sam 86 degrees round from a
// lens 31 degrees up (face share 0.06) in a two-shot, 0.4% of the frame. The measure is film.faceShare (cos pitch x cos
// turn, a cap's brim): a main person who is not saying the line, with a share under BACK_SHARE, is a fault. Judged: the
// shot's subject at any time, anyone else only while a line is said (the reviewer passed a walker's back in a wide that
// follows someone else). BACK_SHARE: .089 / .128 chosen on either half of the labelled films (tools/preqa/_calibrate.py).
const BACK_SHARE = .1, BACK_MAIN = .5;
(() => {
  // one time, one camera (the view already set to it): {id: why} for every back of head that breaks a bar
  function faults(W, t, vb, castIds, speaker, headBox, faceSeen, share, skip = [], subject = []){
    const A = vb[2] * vb[3], out = {};
    const clip = b => [Math.max(b[0], vb[0]), Math.max(b[1], vb[1]), Math.min(b[2], vb[0] + vb[2]), Math.min(b[3], vb[1] + vb[3])];
    const area = b => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
    const sp = speaker && W.actors[speaker] && PM.film.HAS_FACE.includes(W.actors[speaker].ch.kind) && !W.pose(speaker, t).off ? headBox(speaker, t, W.pose(speaker, t)) : null;
    // the main people: a person over half in frame whose head is drawn at least BACK_MAIN of the biggest such head
    const inF = b => b && area(clip(b)) > .5 * area(b);
    // an animal with a face (dog, cat, bird) is judged like a person while it is the shot's subject and stands still
    // (lane stg), at any head size; on the move (a flight, a walk) it is let off as a walker is (park-day 17.5-21.5 s,
    // Pip's flight: judging it made park-day 6 -> 8 least bad, measured)
    const still = id => { const v = W.vel(id, t), q = W.pose(id, t); return Math.hypot(v[0], v[1]) < .15 * W.actors[id].H && !((q.alt || 0) > 1); };
    const beast = id => PM.film.ANIMAL_FACE.includes(W.actors[id].ch.kind) && subject.includes(id) && still(id);
    const ppl = castIds.filter(id => (W.actors[id].ch.kind === 'human' || beast(id)) && !W.pose(id, t).off && !(W.pose(id, t).fade < .5)).map(id => [id, headBox(id, t, W.pose(id, t))]).filter(([, b]) => inF(b));
    const top = Math.max(0, ...ppl.map(([, b]) => area(b)));
    // the shoulder of an over-the-shoulder shot is let off while someone else's face is seen past it (demo-cams sam_ots
    // passed by the reviewer; miras-letter's ots, only her back, flagged)
    const sk = ppl.some(([id]) => !skip.includes(id) && share(id, t) > .3) ? skip : [];
    for (const [id, b] of ppl){ if (id === speaker || sk.includes(id) || (area(b) < BACK_MAIN * top && !beast(id)) || !(subject.includes(id) || speaker)) continue;
      const f = share(id, t); if (f < BACK_SHARE) out[id] = `the back of ${id}'s head (face share ${f.toFixed(2)}, a main person at least ${BACK_SHARE})`; }
    for (const id of castIds){ if (!PM.film.HAS_FACE.includes(W.actors[id].ch.kind) || id === speaker || out[id]) continue;
      const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5) || faceSeen(id, t, 110)) continue;
      const hb = headBox(id, t, q); if (!hb) continue;
      const fill = area(clip(hb)) / A;
      const cover = sp ? area(clip([Math.max(hb[0], sp[0]), Math.max(hb[1], sp[1]), Math.min(hb[2], sp[2]), Math.min(hb[3], sp[3])])) / (area(sp) || 1) : 0;
      const big = sp ? area(hb) / (area(sp) || 1) : 0;
      if (fill > BACK_HEAD_FILL) out[id] = `the back of ${id}'s head fills ${Math.round(fill * 100)}% of the frame`;
      else if (big > BACK_HEAD_BIG) out[id] = `the back of ${id}'s head is drawn ${big.toFixed(1)}x ${speaker}'s head`;
      else if (cover > BACK_HEAD_COVER) out[id] = `the back of ${id}'s head covers ${Math.round(cover * 100)}% of ${speaker}'s head`; }
    return out; }
  const sayer = (W, t) => { const s = W.steps.find(s => s.r && s.r.do === 'say' && s.start != null && s.start <= t && t < Math.max(s.end, s.start + .3)); return s ? s.who : null; };
  function at(W, t, built, seen, c, speaker, skip, subject){ if (!c) return [];
    const sp = speaker || sayer(W, t), S = PM.film.ruleScreen;
    return Object.values(PM.film.inView(c, vb => faults(W, t, vb, Object.keys(W.actors), sp, (id, tt) => S.headBox(W, id, tt),
      (id, tt, deg) => PM.film.faceToward(W, id, tt, c.yaw, deg), (id, tt) => PM.film.faceShare(W, id, tt, c), skip || [], subject || []))); }
  PM.define('rule', 'back_of_head', {
    doc: 'a back of head filling more than 15% of the frame, or covering the speaker',
    weight: 6,                // a picture fault: when nothing passes, it outweighs a style rule (src/edit.js least bad)
    when: ctx => ctx.s.idiom !== 'establish',
    at,
    judge(ctx){
      const { W, cam, ts, VW, VH, withView, headBox, faceSeen, castIds, speaker } = ctx, hits = {};
      for (const t of ts){ const c = cam.at(t);
        withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH);
          const skip = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];   // the shoulder of an over-the-shoulder shot is meant to be a back
          const subject = [...[].concat(ctx.s.who || []), ...(cam.preset === 'over_shoulder' ? [] : [].concat(cam.who || []))];
          for (const [id, w] of Object.entries(faults(W, t, vb, castIds, speaker, headBox, (i, tt, deg) => faceSeen(cam, i, tt, deg), (i, tt) => PM.film.faceShare(W, i, tt, c), skip, subject)))
            (hits[id] = hits[id] || []).push(w); }); }
      const h = Object.values(hits).find(v => v.length >= 2);
      return h ? [h[0]] : [];
    },
  });
})();
