/* close: a prop's state key goes back to 0. */
PM.define('action', 'close', {
  edit: { idiom: 'using' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'close a part of a prop (what: house.door; ease: how it moves)',
  params: { what: null, dur: .8, ease: null },
  types: { what: 'state', dur: 'number', ease: 'ease' },
  needs: ['what'],
  world: true,
  plan: (s, W) => PM.film.statePlan(s, W, 0),
  apply: (p, u, pose, F) => PM.film.stateApply(p, u, pose, F),
});
