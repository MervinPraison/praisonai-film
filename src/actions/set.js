/* set: tween any state key of a prop to a value (a flag down, a kettle's steam, a lamp's light). */
PM.define('action', 'set', {
  edit: { idiom: 'using' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'set any state of a prop (what: box.flag, to: 0) over dur seconds (ease: how it moves)',
  params: { what: null, to: null, dur: .8, ease: null },
  types: { what: 'state', to: 'number', dur: 'number', ease: 'ease' },
  needs: ['what', 'to'],
  world: true,
  plan: (s, W) => PM.film.statePlan(s, W, null),
  apply: (p, u, pose, F) => PM.film.stateApply(p, u, pose, F),
});
