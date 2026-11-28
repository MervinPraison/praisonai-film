/* standard clear_sightline (docs/gaps.md Z2d): nobody stops (to stand, talk or use something) with a post, tree, lamp
   or any solid part of a prop between their face and the cameras the edit will try for them (src/standards/_measure.js
   singleViews: the edit's own candidates round the subject). A stop where a prop crosses the face from most of those
   views that see the face (PM.film.std.fault) moves along its approach (or to either side) to the nearest spot where none does; when no
   clean spot is in reach, the written stop is kept and the reason noted (never a compromise). Measured before:
   street-corner 2.4 s (the traffic light across Sam's face), park-day 13.17 s (tree2 across Leo's face), demo-life
   2.4 s (the tree across Leo's face). The edit's rule face_covered judges the same on a camera after staging. */
PM.define('standard', 'clear_sightline', {
  doc: 'nobody stops with a prop across their face from the cameras the edit will try: the stop moves to the nearest clean spot, or stays (noted)',
  order: 30,
  applies: (b, W) => !!PM.film.std.stopOf(b, W) && PM.film.std.hasFace(W, W.who),
  // the share of the edit's views that see the face (within 80 degrees of it) with a prop part across it, at q facing h
  crossed(W, id, q, h, skip){
    const S = PM.film.std, parts = S.parts(W).filter(p => !skip.has(p.id)), pts = S.facePoints(W, id, q, h);
    const seen = S.singleViews(W, q, h).filter(v => Math.cos(v.yaw * S.DEG - h) > Math.cos(80 * S.DEG));
    return seen.filter(v => pts.some(s => parts.some(p => S.rayHits(s, v.V, p.box)))).length / Math.max(1, seen.length); },
  fault(W, id, q, h, skip){ return PM.film.std.fault(PM.get('standard', 'clear_sightline').crossed(W, id, q, h, skip), 1); },
  adjust(b, W){
    const S = PM.film.std, me = PM.get('standard', 'clear_sightline'), E = S.stopOf(b, W), from = S.fromOf(b, W, E);
    const skip = new Set([S.propOf(W, b.params.to), S.propOf(W, b.params.face)].filter(Boolean));   // the prop walked to is meant to be there
    const sc = q => me.fault(W, W.who, q, S.headingAt(b, W, q, from), skip);
    if (!sc(E)) return;
    const q = S.nearest(W, W.who, E, from, sc, { b, name: 'clear_sightline', atProp: !!S.propOf(W, b.params.to) });
    if (!q){ b.note('clear_sightline', `kept: a prop crosses ${W.who}'s face at [${E.map(v => v.toFixed(0))}] and no clean spot is in reach`); return; }
    b.params = Object.assign({}, b.params, { to: q });
    b.note('clear_sightline', `stops at [${q.map(v => v.toFixed(0))}], not [${E.map(v => v.toFixed(0))}]: a prop crossed the face`); },
});
PM.film.std.checks.push({ name: 'clear_sightline', applies: (b, W) => PM.get('standard', 'clear_sightline').applies(b, W), score: (b, W, q) => { const S = PM.film.std, E = S.stopOf(b, W), from = S.fromOf(b, W, E), skip = new Set([S.propOf(W, b.params.to), S.propOf(W, b.params.face)].filter(Boolean)); return PM.get('standard', 'clear_sightline').fault(W, W.who, q, S.headingAt(b, W, q, from), skip); } });
