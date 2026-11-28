/* standard passing_gap (docs/gaps.md Z2e): a walker passing another person keeps a body's width between them, and a
   route never goes through anyone. The route already keeps the walker's own radius from each person standing on the
   set; this asks the walk to add the walker's body width to it (pass_gap, read by src/stage.js walkPlan, which falls
   back to the radius alone when no route keeps the gap: a doorway). Measured before: street-corner 15.6 s in the rs6
   restage (Priya walked through Sam to her seat). */
PM.define('standard', 'passing_gap', {
  doc: 'a walker keeps a body width from everyone it passes on the way',
  order: 40,
  applies: (b, W) => ['walk', 'run', 'enter'].includes(b.do) && !!W.actor && b.params.avoid !== false,
  adjust(b, W){ const w = 2 * PM.film.extent(W, W.who).W; if (!(+b.params.pass_gap >= w)) b.params = Object.assign({}, b.params, { pass_gap: w }); },
});
