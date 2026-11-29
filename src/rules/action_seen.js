/* rule action_seen (review of f13feda, gap G7): an action a beat or a line names is seen. street-corner 20.67 s ("Priya
   sits": nobody sits, she stands); tea-time 9.67-14.17 s (the close-up holds her head while the "put" happens off frame);
   demo-life 17.33 s (Mira "keys": she just looks down, off the picture's middle). For each beat that does jump, sit, put,
   take, give or keys (and each line that names one of them, or rain), the shot covering it shows the actor (half their
   body in frame) and the thing acted on (half its pieces' screen box: the seat, the place put to, the thing taken); the
   world measure (at) also asks that the action happens: a sit reaches seated (sit > 0.5), a jump leaves the ground, a
   line naming rain plays in rain. The edit judges only what a camera can change (the actor and the thing in frame). */
(() => {
  // the actions checked: an action plugin's `edit: {seen: true}` (src/actions/*.js; docs/gaps.md M11)
  const seenAct = d => d != null && PM.has('action', d) && !!(PM.get('action', d).edit || {}).seen;
  const WORD = /\b(jump|jumps|jumped|sit|sits|sat|put|puts|keys|rain|raining)\b/i;
  const half = (r, vb) => { const w = Math.max(0, Math.min(r[2], vb[0] + vb[2]) - Math.max(r[0], vb[0])), h = Math.max(0, Math.min(r[3], vb[1] + vb[3]) - Math.max(r[1], vb[1]));
    return w * h >= .5 * Math.max(1e-6, (r[2] - r[0]) * (r[3] - r[1])); };
  const thingOf = st => { const p = st.params || {}, v = p.on || p.to || p.what || p.item || p.from; if (typeof v !== 'string' || /^mark\./.test(v)) return null; return v.split('.')[0]; };
  const scrBox = (built, id) => { const b = built.find(x => x.inst.id === id); if (!b) return null;
    const pcs = b.parts.filter(p => p.box && !p.flat).map(p => p.box); if (!pcs.length) return null; const xs = [], ys = [];
    for (const bx of pcs) for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]){ const v = P(bx[x][0], bx[y][1], bx[z][2]); xs.push(v[0]); ys.push(v[1]); }
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };
  // the actions under way at t: [{step, who, act, thing}]
  const under = (W, t) => W.steps.filter(s => s.start != null && s.end != null && t >= s.start && t < Math.max(s.end, s.start + .3) && !s.bad && !s.failed).flatMap(s => {
    const d = s.r && s.r.do; if (seenAct(d)) return [{ s, who: s.who, act: d, thing: thingOf(s) }];
    if (d === 'say'){ const m = String((s.params || {}).text || s.r.text || '').match(WORD); if (m){
      const w = m[1].toLowerCase(), act = w === 'keys' ? 'keys' : w.replace(/s$|ed$|ing$/, '').replace(/^sat$/, 'sit');
      const doer = W.steps.find(a => a.who && a.who !== s.who && a.r && a.r.do === act && a.end != null && a.end >= s.start - 3 && a.start < s.end - .05 && !a.bad && !a.failed);
      const res = [{ s, who: s.who, act, thing: null, said: true }];
      if (doer) res.push({ s, who: doer.who, act, thing: null, said: true, ref: true });
      return res; } }
    return []; });
  // calib (docs/gaps.md "Calibration"): an action done (not only said) by someone drawn under ACT_MIN_H of the frame's
  // height is not seen either: street-corner 22.37 s at f13feda, "Sam sits" on a high wide, his body 0.19-0.22 of the
  // frame; every other action the reviewer saw measured 0.32 or more outside the opening wide. Not judged on the
  // opening establishing shot (idiom establish: the reviewer passed demo-street's sit there at 0.12-0.16).
  const ACT_MIN_H = .28;
  function seenIn(W, t, built, c, idiom){ const out = [];
    for (const u of under(W, t)){ if (u.act === 'rain') continue;
      PM.film.inView(c, vb => {
        const br = W.actors[u.who] && !W.pose(u.who, t).off ? PM.film.bodyRect(W, u.who, t) : null;
        if (br && !half(br, vb)) out.push(u.ref ? `${u.who}'s ${u.act} out of frame` : `${u.who} ${u.said ? 'says' : 'does'} ${u.act} out of frame`);
        else if (br && !u.said && idiom !== 'establish'){ const h = Math.max(0, Math.min(br[3], vb[1] + vb[3]) - Math.max(br[1], vb[1])) / vb[3];
          if (h < ACT_MIN_H) out.push(`${u.who}'s ${u.act} too small to read (${Math.round(h * 100)}% of the frame's height)`); }
        if (u.thing && W.props[u.thing]){ const r = scrBox(built, u.thing); if (r && !half(r, vb)) out.push(`the ${u.thing} of ${u.who}'s ${u.act} out of frame`); } }); }
    return out; }
  function happens(W, u){ const s = u.s, t0 = s.start, t1 = Math.max(s.end, s.start + .3), N = 12, q = k => W.pose(u.who, t0 + (t1 - t0) * k / N);
    const span = [...Array(N + 1).keys()];
    if (u.act === 'sit' && !u.said) return span.some(k => (q(k).sit || 0) > .5) || (W.pose(u.who, t1 + .5).sit || 0) > .5;
    if (u.act === 'jump' && !u.said) return span.some(k => (q(k).jump || 0) > .5);
    if (u.act === 'rain') return ((W.spec.env || {}).weather || '') === 'rain';
    return true; }
  function at(W, t, built, seen, c, idiom){
    const out = c ? seenIn(W, t, built, c, idiom) : [];
    for (const u of under(W, t)) if (!happens(W, u)) out.push(`${u.who}'s ${u.act} at ${u.s.start.toFixed(1)} s never happens`);
    return out; }
  PM.define('rule', 'action_seen', {
    doc: 'an action a beat or line names is in frame: the actor and the thing acted on',
    weight: 6,                // a picture fault: when nothing passes, it outweighs a style rule (src/edit.js least bad)
    at, under,
    judge(ctx){ const { W, cam, ts, builtAt } = ctx, hits = {};
      for (const t of PM.film.ruleScreen.judgeTimes(ctx)) for (const w of seenIn(W, t, builtAt(t), cam.at(t), ctx.s.idiom)) hits[w] = (hits[w] || 0) + 1;
      return Object.keys(hits).filter(w => hits[w] >= 1).slice(0, 1); },   // one moment is enough, as the review test counts (rs3)
  });
})();
