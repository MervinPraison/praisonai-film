/* run: walk at about twice the speed with the run blend on. */
PM.define('action', 'run', {
  edit: { idiom: 'moving' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'run to a place (to:) or along a path prop (along:), through places on the way (via:), round the props',
  params: { to: null, along: null, via: [], speed: null, face: null, avoid: true, dur: null },
  types: { to: 'place', along: 'prop', via: 'places', face: 'place', speed: 'number', avoid: 'boolean', dur: 'number' },
  plan: (s, W) => PM.film.walkPlan(s, W, { run: true }),
  apply: (p, u, pose) => PM.film.walkApply(p, u, pose),
});
