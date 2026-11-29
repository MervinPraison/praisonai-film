/* standard animal_arrives_open (lane stg, docs/gaps.md FK2): an animal with a face (dog, cat, bird: PM.film.ANIMAL_FACE)
   that walks, runs or comes in to a place on the ground ends turned into the audience half (within TURN degrees of the
   master's way), unless the walk was given face: (the author named the way) or it moves again straight after. Judged
   like a person once it is a pair's partner or a shot's subject (src/rules/back_of_head.js, pair_back), it stood with
   its back to every held camera: street-corner 8.4-14.5 s, Rex came in to Priya's side and stood facing the way he came
   (-101 degrees, master 30: face share -0.69 from the two-shot). */
PM.define('standard', 'animal_arrives_open', {
  doc: 'an animal that walks or comes in to a place ends turned into the audience half',
  order: 25,
  TURN: 70,          // at most this far round from the master's way, as approach_to_prop
  applies(b, W, ctx){
    if (!['walk', 'enter', 'run'].includes(b.do) || !W.actor || !PM.film.ANIMAL_FACE.includes(W.actor.ch.kind)) return false;
    if (b.params.face != null || b.params.along != null) return false;
    const steps = ctx.steps, i = steps.indexOf(b.step), MOVE = ['walk', 'enter', 'run', 'exit', 'follow', 'wander', 'fly', 'sit'];
    for (let j = i + 1; j < steps.length; j++){ const r = steps[j].r || {}; if (r.who !== W.who) continue; return !MOVE.includes(r.do) || r.with != null || r.delay > 0; }
    return true;
  },
  settle(b, W, ctx){
    const A = ctx.audience, D = PM.film.DEG, me = PM.get('standard', 'animal_arrives_open'), p = b.plan;
    const wp = p && p.parts ? (p.parts.find(x => x.def && ['walk', 'run'].includes(x.def.__name)) || {}).plan : p;
    if (!wp || !wp.path || !(wp.L > .01)) return;
    const h = wp.hEnd != null ? wp.hEnd : wp.path.heading(wp.L);
    if (A.facing(h) >= Math.cos(me.TURN * D)) return;
    wp.hEnd = A.into(h, me.TURN);
    b.note('animal_arrives_open', `ends turned to the front: ${Math.round(h / D)} -> ${Math.round(wp.hEnd / D)} degrees (master ${A.yaw})`);
  },
});
