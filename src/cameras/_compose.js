/* The screen composer (camera lane): where the subject sits in the frame, for any preset.

     screen: [x, y]     the subject's place on screen, -1..1 each way (x right, y up); the thirds are ±0.33
     lead: true | 0.3   room ahead: the subject is put to the side it comes from, by this much (true = a third), from
                        where it moves (its velocity), or where it faces when it stands still
     deadzone: 0.2 | [x, y]   the camera holds still while the subject stays this far (a share of the half frame) from
                        its place, and moves only by as much as it leaves the zone (a pure function of t: worked out
                        every 0.1 s from the start, then read between the samples)
     headroom: 0.08     the top of the head this share of the frame height below the frame's top

   The subject is the preset's own centre (an over-the-shoulder shot: the face of the one looked at), before the camera
   slid to keep its view over the board. The shift goes
   through the camera's basis: right R and up U in the world, solved so the subject's projection moves by exactly the
   screen offset. A camera with none of these keys is returned unchanged (old films frame exactly as before).

     PM.film.composeAt(W, p, at, preset, raw) -> at'  (stage.js makeCamera, after the camera aims inward: the author's
                                                       framing wins; raw = the preset's own camera, whose centre is the subject)
     PM.film.placeOnScreen(c, S, sx, sy, top, headroom) -> c'   one camera moved so world point S shows at (sx, sy) */
(function(){
  const film = PM.film, DEG = Math.PI / 180;
  const isNum = v => typeof v === 'number' && isFinite(v);
  film.COMPOSE_KEYS = ['screen', 'lead', 'deadzone', 'headroom'];

  film.placeOnScreen = (c, S, sx, sy, top, headroom) => film.camView(c, (vb, B) => {
    const p0 = P(...c.c), pr = P(...add3(c.c, B.R)), pu = P(...add3(c.c, B.U));
    const r = [pr[0] - p0[0], pr[1] - p0[1]], u = [pu[0] - p0[0], pu[1] - p0[1]], det = r[0] * u[1] - r[1] * u[0];
    if (Math.abs(det) < 1e-9) return c;
    const q = P(...S);
    let dx = sx == null ? 0 : q[0] - (vb[0] + vb[2] * (.5 + sx / 2));
    let dy = sy == null ? 0 : q[1] - (vb[1] + vb[3] * (.5 - sy / 2));
    if (headroom != null && top){ const h = P(...top); dy = h[1] - (vb[1] + vb[3] * headroom); }
    const a = (dx * u[1] - dy * u[0]) / det, b = (r[0] * dy - r[1] * dx) / det;   // a R + b U projects to (dx, dy)
    return Object.assign({}, c, { c: add3(c.c, mul3(B.R, a), mul3(B.U, b)) });
  });

  function check(p, W){
    if (p.screen != null && !(Array.isArray(p.screen) && p.screen.length === 2 && p.screen.every(v => isNum(v) && v >= -1 && v <= 1)))
      throw new Error(`screen: give [x, y], each between -1 and 1 (the thirds are -0.33 and 0.33); got ${JSON.stringify(p.screen)}`);
    if (p.lead != null && p.lead !== false && p.lead !== true && !(isNum(p.lead) && p.lead >= 0 && p.lead <= 1))
      throw new Error(`lead: give true (a third of the frame) or a share between 0 and 1; got ${JSON.stringify(p.lead)}`);
    const dz = p.deadzone;
    if (dz != null && !(isNum(dz) && dz >= 0 && dz < 1) && !(Array.isArray(dz) && dz.length === 2 && dz.every(v => isNum(v) && v >= 0 && v < 1)))
      throw new Error(`deadzone: give a share of the half frame between 0 and 1 (0.2), or [x, y]; got ${JSON.stringify(dz)}`);
    if (p.headroom != null && !(isNum(p.headroom) && p.headroom >= 0 && p.headroom <= .5))
      throw new Error(`headroom: give the share of the frame height above the head, between 0 and 0.5 (0.08); got ${JSON.stringify(p.headroom)}`);
    const who = film.subject(p);
    if ((p.lead || p.headroom != null) && !(who && W.actors[who]))
      throw new Error(`${p.lead ? 'lead' : 'headroom'}: needs who: (an actor: ${Object.keys(W.actors).join(', ')})`);
  }

  film.composeAt = (W, p, at, preset, raw = at) => {
    if (!film.COMPOSE_KEYS.some(k => p[k] != null && p[k] !== false)) return at;
    check(p, W);
    const who = film.subject(p), single = who && W.actors[who] && ![].concat(p.who)[1] ? who : null;
    const looked = preset === 'over_shoulder' && typeof p.at === 'string' && W.actors[p.at] ? p.at : null;
    const H = single ? W.actors[single].H : 30;
    const subjectAt = t => looked ? film.headAt(W, looked, t) : raw(t).c;   // the preset's own centre, before it slid to aim inward
    const topOf = t => { try { const an = W.actors[single].ch.anchors(W.pose(single, t), { base: W.base }); if (an && an.top) return an.top; } catch (e) {}
      return W.pos(single, t, 1); };
    const amount = p.lead === true ? .33 : isNum(p.lead) ? p.lead : 0;
    // which way the subject goes on screen, -1 (left) .. 1 (right): its velocity, or the way it faces when it stands still
    const goes = (t, c) => {
      const v = W.smooth(tt => W.vel(single, tt), t, .6), sp = Math.hypot(v[0], v[1]), w = clamp(sp / (H * .4));
      const fh = film.faceDir(W, single, t), f = [Math.cos(fh), Math.sin(fh)];
      const d = sp > 1e-6 ? [v[0] / sp * w + f[0] * (1 - w), v[1] / sp * w + f[1] * (1 - w)] : f, n = Math.hypot(d[0], d[1]) || 1;
      const R = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).R;
      return clamp((d[0] * R[0] + d[1] * R[1]) / n / Math.max(.3, Math.hypot(R[0], R[1])), -1, 1); };
    const placed = t => {
      const c = at(t);
      let sx = p.screen ? p.screen[0] : null, sy = p.screen ? p.screen[1] : null;
      if (amount && single) sx = (sx || 0) - amount * goes(t, c);
      const head = p.headroom != null ? topOf(t) : null;
      if (sx == null && sy == null && !head) return c;
      return film.placeOnScreen(c, subjectAt(t), sx, sy, head, p.headroom);
    };
    if (p.deadzone == null) return placed;
    // the dead zone: a held centre that moves only by the amount the composed centre leaves the zone round it
    const dz = Array.isArray(p.deadzone) ? p.deadzone : [p.deadzone, p.deadzone], DT = .1;
    let held = null;
    const samples = () => { if (held) return held; const D = W.duration || 30, n = Math.ceil(D / DT) + 2; held = [];
      let h = null;
      for (let i = 0; i < n; i++){ const t = Math.min(D, i * DT), c = placed(t);
        if (!h){ h = c.c.slice(); held.push(h.slice()); continue; }
        film.camView(c, (vb, B) => { const p0 = P(...c.c), pr = P(...add3(c.c, B.R)), pu = P(...add3(c.c, B.U));
          const sr = Math.hypot(pr[0] - p0[0], pr[1] - p0[1]) || 1, su = Math.hypot(pu[0] - p0[0], pu[1] - p0[1]) || 1;
          const zx = dz[0] * vb[2] / 2 / sr, zy = dz[1] * vb[3] / 2 / su, d = sub(c.c, h), dR = dot(d, B.R), dU = dot(d, B.U);
          if (Math.abs(dR) > zx) h = add3(h, mul3(B.R, dR - Math.sign(dR) * zx));
          if (Math.abs(dU) > zy) h = add3(h, mul3(B.U, dU - Math.sign(dU) * zy));
          h = add3(h, mul3(B.V, dot(sub(c.c, h), B.V))); });       // the same depth as the composed camera (the near plane)
        held.push(h.slice()); }
      return held; };
    return t => { const c = placed(t), s = samples(), x = clamp(t / DT, 0, s.length - 1), i = Math.min(s.length - 2, Math.floor(x)), f = x - i;
      return Object.assign({}, c, { c: lerp3(s[i], s[i + 1], f) }); };
  };
})();
