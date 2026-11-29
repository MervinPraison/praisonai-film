/* rule action_shown (moved out of src/edit.js's judge, docs/gaps.md M5): whoever acts, and whoever it is aimed at, in frame while the gesture plays. Runs in `order` 260 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'action_shown', {
  doc: 'whoever acts, and whoever it is aimed at, in frame while the gesture plays',
  order: 260,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, on, actionsIn, whole } = ctx, why = [];
    // the action is shown: whoever points, waves, nods, jumps or flies, and whoever it is aimed at, in frame while the gesture plays
    const miss = new Set(); let what = null;
    for (const x of actionsIn(s).filter(x => !s.insert || x.a === s.beat || x.a.do !== 'fly')) for (const t of x.times){ const gone = (s.insert && x.a === s.beat ? [x.a.who] : x.ids).filter(id => on(id, t) && !whole(cam, id, t));   // an insert holds the gesture's doer, and any other gesture of the moment (not a flight)
      if (gone.length){ gone.forEach(id => miss.add(id)); what = what || `${x.a.who} ${x.a.do}${x.a.target ? ' to ' + x.a.target : ''} at ${t.toFixed(1)} s`; } }
    if (miss.size){ why.push(`leaves ${[...miss].join(', ')} out of the action (${what})`); why.missing = [...miss]; }
    return why;
  },
});
