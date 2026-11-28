/* standard conversation_v (docs/gaps.md Z2c): two people who talk stand in a V open to the cameras. A walk (or an
   entrance) that brings someone up to a person they talk with next (a say between the two, before either walks again)
   ends beside that person as seen from the audience (on the line across the master's view, the side nearer where the
   walk was going: neither covers the other), and turned to them and open to the front by OPEN degrees: both faces read
   from the held half. Talkers already standing are opened on each line (the speaker's body; the face still looks at
   the listener). Before: per-film restages (rsB demo-chars, street-corner: turns "to the front" after every line). */
PM.define('standard', 'conversation_v', {
  doc: 'two people talking stand side by side across the view, each turned to the other and open to the front (a V)',
  order: 20,
  OPEN: 35,          // degrees each body opens from the partner toward the master's way
  person: (W, id) => !!W.actors[id] && PM.film.HAS_FACE.includes(W.actors[id].ch.kind),
  // the person this step's actor talks with next, before either of them walks again; null when none
  partner(b, W, ctx){
    const me = W.who, steps = ctx.steps, i = steps.indexOf(b.step), move = ['walk', 'enter', 'run', 'sit', 'exit', 'follow', 'wander'];
    for (let j = i + 1; j < steps.length; j++){ const r = steps[j].r || {};
      if (r.do === 'say' && r.who === me && typeof r.to === 'string' && W.actors[r.to]) return r.to;
      if (r.do === 'say' && r.to === me && W.actors[r.who]) return r.who;
      if (r.who === me && move.includes(r.do)) return null; }
    return null; },
  applies(b, W, ctx){
    const me = PM.get('standard', 'conversation_v');
    if (!W.actor || !me.person(W, W.who)) return false;
    if (b.do === 'say') return typeof b.params.to === 'string' && me.person(W, b.params.to) && !((W.pose.sit || 0) > .5);
    if (!['walk', 'enter'].includes(b.do) || b.params.face != null || b.params.along != null || b.params.to == null) return false;
    const o = me.partner(b, W, ctx); if (!o || !me.person(W, o)) return false;
    const q = W.at(W.start).poses[o]; if (!q || q.off || (q.sit || 0) > .5) return false;
    let E; try { E = W.point(b.params.to, W.start); } catch (e) { return false; }
    b.v = { o, q, E }; return Math.hypot(E[0] - q.x, E[1] - q.y) < 2.2 * W.actor.H;
  },
  adjust(b, W, ctx){
    if (b.do === 'say' || !b.v) return;
    const A = ctx.audience, F = PM.film, { o, q, E } = b.v, H = W.actor.H, bigH = Math.max(H, W.actors[o].H);
    const across = [-A.dir[1], A.dir[0]], d0 = Math.hypot(E[0] - q.x, E[1] - q.y), d = Math.max(.6 * bigH, Math.min(1.1 * bigH, d0));
    const [x0, y0, x1, y1] = W.bounds, m = F.walkRadius(W, W.who);
    const inB = P => P[0] >= x0 + m && P[0] <= x1 - m && P[1] >= y0 + m && P[1] <= y1 - m;
    const free = P => inB(P) && F.freeOfOthers(W, ctx, P, [o]);
    const sides = [1, -1].map(sg => { const P = [q.x + across[0] * d * sg, q.y + across[1] * d * sg], Q = F.clearOfProps(W, W.who, P[0], P[1]);
      return { P, ok: Math.hypot(Q[0] - P[0], Q[1] - P[1]) < 2 && free(P), near: Math.hypot(P[0] - E[0], P[1] - E[1]) }; }).filter(x => x.ok).sort((x, y) => x.near - y.near);
    if (!sides.length) return;
    b.params = Object.assign({}, b.params, { to: sides[0].P });
    b.note('conversation_v', `stops beside ${o}, across the view ([${sides[0].P.map(v => v.toFixed(0))}], not ${JSON.stringify(b.given.to)})`);
  },
  settle(b, W, ctx){
    const A = ctx.audience, D = PM.film.DEG, me = PM.get('standard', 'conversation_v'), p = b.plan;
    const o = b.do === 'say' ? b.params.to : b.v && b.v.o; if (!o || !p) return;
    const here = b.do === 'say' ? [W.pose.x, W.pose.y] : null;
    const wp = b.do === 'say' ? null : (p.parts ? (p.parts.find(x => x.def && x.def.__name === 'walk') || {}).plan : p);
    const end = here || (wp && wp.path ? wp.path.at(wp.L) : null); if (!end) return;
    const oq = b.do === 'say' ? W.pose && W.at(W.start).poses[o] : b.v.q;
    const ho = Math.atan2(oq.y - end[1], oq.x - end[0]), sg = Math.sign(PM.film.angLerp(0, A.yaw * D - ho, 1)) || 1;
    if (A.facing(ho) < -.2) return;                              // the partner is behind them from the front: speaker_facing turns the line
    const h = ho + sg * Math.min(me.OPEN * D, Math.abs(PM.film.angLerp(0, A.yaw * D - ho, 1)));
    if (b.do === 'say'){ if (p.h1 != null || p.to != null) p.h1 = h; }
    else if (wp) wp.hEnd = h;
  },
});
