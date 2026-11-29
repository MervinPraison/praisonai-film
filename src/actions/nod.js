/* nod: nod the head a few times. */
PM.define('action', 'nod', {
  edit: { shots: ['closeup', 'medium'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'nod (dur: seconds)',
  params: { dur: 1.2 },
  types: { dur: 'number' },
  plan: s => ({ dur: s.dur }),
  apply(p, u, pose){ pose.nod = PM.film.env(u, p.dur, .15, .2) * (.5 - .5 * Math.cos(u / .55 * 2 * Math.PI)); },
});
