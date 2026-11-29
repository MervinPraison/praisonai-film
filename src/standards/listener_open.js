/* standard listener_open (lane stg, docs/gaps.md FK2, rs3): the listener of a line is angled to the camera side of the
   pair (the stage cheat). While someone says a line to them, a person (or an animal with a face) who would look at the
   speaker from out of the audience half turns the head toward the speaker only as far as the audience half allows
   (within OPEN degrees of the master's way, on the speaker's side): from the held side a camera then sees the
   speaker's face and the listener's at least side-on. The body stays where it is; the head turns in over EASE seconds
   and holds after the line until the next line of the film or the listener's own next step (a shot runs on past the
   line: demo-street 12.17-16.17 s, Sam turned back to the road once Ada's line ended). demo-life 14.39 s: Mira looked at Leo 90 degrees off the master (face -60, master 30), so every camera
   that showed Leo's face during "A letter for you!" showed the back of her head; demo-street 12.17 s: Sam on the bench
   faced the road through Ada's line (face share -0.56 from the two-shot). */
PM.define('standard', 'listener_open', {
  doc: 'the listener of a line or recipient of a wave looks toward the speaker/waver only as far as the audience half allows (the stage cheat)',
  order: 35,
  OPEN: 55,          // the listener's face at most this far round from the master's way
  SPREAD: 80,        // max face-to-face angle between speaker and listener when on opposite sides of the master (WD3: keeps a front two-shot window open)
  OPPOSITE: 0,       // when the speaker/waver stands nearly opposite the master (>135 deg off), open to the master so both sides of the held half see the face (WD2)
  EASE: .2,          // seconds the head takes to turn in, and back once the hold ends (a shot on the line is judged from 0.1-0.25 s in)
  faced: k => PM.film.HAS_FACE.includes(k) || (PM.film.ANIMAL_FACE || []).includes(k),
  applies(b, W, ctx){
    if (!['say', 'wave'].includes(b.do) || typeof b.params.to !== 'string' || !W.actor) return false;
    const o = b.params.to, a = W.actors[o]; if (!a || o === W.who || ctx.handHeld.has(o)) return false;
    return PM.get('standard', 'listener_open').faced(a.ch.kind);
  },
  settle(b, W, ctx){
    const me = PM.get('standard', 'listener_open'), A = ctx.audience, D = PM.film.DEG, p = b.plan, o = b.params.to;
    if (!p || p.dur == null) return;
    const q = W.at(W.start).poses[o]; if (!q || q.off) return;
    const want = Math.atan2(W.pose.y - q.y, W.pose.x - q.x);       // from the listener to the speaker/waver
    if (A.facing(want) >= Math.cos(me.OPEN * D)) return;            // already in reach of the held side
    const lim = A.facing(want) < -.7 ? me.OPPOSITE : me.OPEN;
    const spDir = p.lookPt ? Math.atan2(p.lookPt[1] - W.pose.y, p.lookPt[0] - W.pose.x) : (p.h1 != null ? p.h1 : W.pose.h);
    const arad = A.yaw * D, dw = PM.film.angLerp(0, want - arad, 1), ds = PM.film.angLerp(0, spDir - arad, 1);
    const effLim = dw * ds < 0 ? Math.max(0, Math.min(lim, me.SPREAD - Math.abs(ds) / D)) : lim;
    const h = A.into(want, effLim);
    p.listen = { id: o, h, z: W.actors[o].H * .9, ease: Math.min(me.EASE, p.dur / 3), t0: W.start, step: b.step.i };
    b.note('listener_open', `${o} listens toward the front: ${Math.round(want / D)} -> ${Math.round(h / D)} degrees (master ${A.yaw})`);
  },
  // called from say's apply at every time after the line starts: the listener's head turned to p.listen.h, in over
  // ease, held until the next line of the film or the listener's own next step starts, then back over ease after it
  look(F, L, dur){
    const q = F.poses[L.id]; if (!q || q.off) return;
    const t = F.t - L.t0; let until = Infinity;
    for (const s of F.steps || []) if (s.i !== L.step && s.start >= L.t0 + 1e-6 && (s.who === L.id || (s.r && s.r.do === 'say'))) until = Math.min(until, s.start);
    const k = Math.min(1, t / L.ease, 1 - (F.t - until) / L.ease); if (!(k > 0)) return;   // back after the hold ends, so a shot ending with the line ends on the cheat
    const h0 = q.lookAt ? Math.atan2(q.lookAt[1] - q.y, q.lookAt[0] - q.x) : q.h;
    const h = PM.film.angLerp(h0, L.h, ease(clamp(k))), R = 60;
    q.lookAt = [q.x + Math.cos(h) * R, q.y + Math.sin(h) * R, (q.z || 0) + (F.base || 0) + L.z];
  },
});
