/* wait: do nothing for a while (the next step of the same actor starts after it). */
PM.define('action', 'wait', {
  edit: { idiom: 'skip' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'pause for dur seconds before this actor\'s next step',
  params: { dur: 1 },
  types: { dur: 'number' },
  world: true,
  plan: s => ({ dur: s.dur }),
  apply(){},
});
