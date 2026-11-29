/* walk: to a place, through places on the way, round the props; feet locked to the stride (they never slide). */
PM.define('action', 'walk', {
  edit: { idiom: 'moving' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'walk to a place (to:), or along a path prop (along: path), through places on the way (via:), round the props; feet stay locked to the ground',
  params: { to: null, along: null, via: [], speed: null, face: null, avoid: true, dur: null },
  types: { to: 'place', along: 'prop', via: 'places', face: 'place', speed: 'number', avoid: 'boolean', dur: 'number' },
  plan: (s, W) => PM.film.walkPlan(s, W),
  apply: (p, u, pose) => PM.film.walkApply(p, u, pose),
});
