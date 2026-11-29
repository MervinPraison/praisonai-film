/* drive: a car (a prop) moves along places on the way to a place; the driver (who:, optional) rides inside, out of
   sight, and steps out beside the car at the end. who: may also be the car itself. */
PM.define('action', 'drive', {
  edit: { idiom: 'moving' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'drive a car prop (car:) through via: to to:; the driver rides inside and gets out at the end',
  params: { car: null, to: null, via: [], speed: 45, out: true, dur: null },
  types: { car: 'prop', to: 'place', via: 'places', speed: 'number', out: 'boolean', dur: 'number' },
  needs: ['to'],
  propActor: true,
  plan(s, W){
    const carId = s.car || (W.props[W.who] ? W.who : null), inst = W.props[carId];
    if (!inst) throw new Error(`car: '${s.car}' is not a prop in the set (props: ${Object.keys(W.props).join(', ')})`);
    const pl = W.at(W.start).place[carId], a0 = pl ? pl.at : inst.at, h0 = pl ? pl.h : (inst.h || 0) * PM.film.DEG;
    const pts = [a0.slice(0, 2), ...[].concat(s.via || []).map(v => W.point(v, W.start).slice(0, 2)), W.point(s.to, W.start).slice(0, 2)];
    const path = makePath(pts), v = s.dur ? path.len / Math.max(.5, s.dur - .8) : s.speed, ramp = Math.min(.8, path.len / v);
    return { car: carId, path, L: path.len, v, ramp, h0, dur: path.len / v + ramp, driver: W.actors[W.who] ? W.who : null, out: s.out };
  },
  apply(p, u, pose, F){
    const d = PM.film.trapezoid(u, p.L, p.v, p.ramp), at = p.path.at(d);
    const h = p.L > 1 ? PM.film.angLerp(p.h0, p.path.heading(d), ease(clamp(u / .6))) : p.h0;
    F.place[p.car] = { at, h };
    if (!pose || !p.driver) return;
    pose.off = !(p.out && u >= p.dur);
    if (!pose.off){ pose.x = at[0] - Math.sin(h) * 14; pose.y = at[1] + Math.cos(h) * 14; pose.h = h - Math.PI / 2; pose.walk = 0; }
  },
});
