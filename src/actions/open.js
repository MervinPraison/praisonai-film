/* open: a prop's state key goes to 1 (a door, a lid, a mailbox flap); the actor, if any, reaches for it. */
PM.define('action', 'open', {
  edit: { idiom: 'using', cut_on: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'open a part of a prop (what: house.door); who: may be left out for a door that opens by itself (ease: how it moves)',
  params: { what: null, dur: .8, ease: null },
  types: { what: 'state', dur: 'number', ease: 'ease' },
  needs: ['what'],
  world: true,
  plan: (s, W) => PM.film.statePlan(s, W, 1),
  apply: (p, u, pose, F) => PM.film.stateApply(p, u, pose, F),
});
