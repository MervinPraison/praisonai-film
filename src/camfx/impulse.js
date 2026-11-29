/* impulse: a jolt on an event, as when something lands. impulse: [{on: rex.jump, amp: 1.5, decay: .35}]: from the
   event the camera bounces (pitch and centre) and settles, amp * e^(-u / decay) * sin(2 pi freq u). on: is
   ACTOR.ACTION (each such step: a jump at its landing, anything else at its start; moment: start or end to choose),
   a step id, or a time in seconds. */
PM.define('camfx', 'impulse', {
  doc: 'a jolt on an event: impulse: [{on: rex.jump, amp: 1.5, decay: .35}] (on: ACTOR.ACTION, a step id or seconds)',
  params: { on: null, amp: 1.5, decay: .35, freq: 5, moment: null },
  value: 'on',
  list: true,
  prepare(p, W){
    const on = p.on, steps = W.steps.filter(s => s.def);
    let times;
    const at = s => (p.moment || (s.r.do === 'jump' ? 'end' : 'start')) === 'end' ? s.end : s.start;
    if (typeof on === 'number') times = [on];
    else if (typeof on === 'string' && on.includes('.')){
      const [who, act] = on.split('.');
      if (!W.actors[who]) throw new Error(`on: '${who}' is not in the cast${PM.film.closest(who, Object.keys(W.actors))} (cast: ${Object.keys(W.actors).join(', ')})`);
      const mine = steps.filter(s => s.who === who);
      times = mine.filter(s => s.r.do === act).map(at);
      if (!times.length) throw new Error(`on: ${who} never does '${act}'${PM.film.closest(act, [...new Set(mine.map(s => s.r.do))])} (${who} does: ${[...new Set(mine.map(s => s.r.do))].join(', ') || 'nothing'})`); }
    else if (typeof on === 'string'){
      const s = steps.find(x => x.r.id === on);
      if (!s) throw new Error(`on: '${on}' is no step id or ACTOR.ACTION (ids: ${steps.filter(x => x.r.id).map(x => x.r.id).join(', ') || 'none'})`);
      times = [at(s)]; }
    else throw new Error('on: give ACTOR.ACTION (rex.jump), a step id, or a time in seconds');
    if (p.moment != null && !['start', 'end'].includes(p.moment)) throw new Error(`moment: start or end, not '${p.moment}'`);
    return Object.assign({}, p, { times });
  },
  apply(c, t, p, ctx){
    let k = 0;
    for (const te of p.times){ const u = t - te; if (u < 0 || u > p.decay * 8) continue; k += Math.exp(-u / p.decay) * Math.sin(2 * Math.PI * p.freq * u); }
    if (!k) return c;
    const B = ctx.basis(c);
    return Object.assign({}, c, { pitch: c.pitch + p.amp * k, c: add3(c.c, mul3(B.U, -p.amp * .015 * c.e * k)) });
  },
});
