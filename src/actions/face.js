/* face: the same as turn (a friendlier word in YAML: `do: face, to: kettle`). */
PM.define('action', 'face', {
  edit: { shots: ['medium', 'closeup'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'the same as turn: face a place, an actor, a camera (cam:NAME) or a heading in degrees (to:)',
  params: { to: null, dur: null },
  types: { to: 'place|camera|number', dur: 'number' },
  needs: ['to'],
  plan: (s, W) => PM.get('action', 'turn').plan(s, W),
  after: (p, W) => PM.get('action', 'turn').after(p, W),
  apply: (p, u, pose, F) => PM.get('action', 'turn').apply(p, u, pose, F),
});
