/* enter: come on to the set at the board's edge, on the given side (from: left | right | front | back, as seen in the
   default view; the edge point with the shortest clear walk to the goal), or out of a place (from: house.door, a gate),
   then walk to: a place. Before it, the actor is off the set. fade: seconds to fade in (0: appears at once). */
PM.define('action', 'enter', {
  edit: { idiom: 'moving' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'come on to the set at the board edge on a side (left, right, front, back; indoors: through the door) or out of a place (house.door), then walk to: a place',
  params: { from: 'left', to: null, via: [], speed: null, fade: 0 },
  types: { from: 'side|place', to: 'place', via: 'places', speed: 'number', fade: 'number' },
  startsOff: true,
  plan(s, W){
    const F = PM.film, side = F.SIDES[s.from];
    const target = s.to != null ? W.point(s.to, W.start) : null;
    let start, edgeErr = null;
    if (side){ try { start = F.edgePoint(W, s.from, target || W.center, W.actor.H * .17 + 1); } catch (e) { edgeErr = e; } }
    else { start = W.point(s.from, W.start).slice(0, 2);
      // out of a doorway on the way somewhere (Mira, who stays in hers, is left in it): start a step out of it, the whole body in front of the wall (street 0.5 s: Sam started flush with
      // the shop front and read as painted on the wall, docs/gaps.md P27)
      const [pid, key] = String(s.from).split('.');
      if (key === 'door' && target && W.props[pid]){ let fr = null; try { fr = W.point(pid + '.front', W.start); } catch (e) {}
        if (fr){ const d = Math.hypot(fr[0] - start[0], fr[1] - start[1]), e = F.extent(W, W.who), k = Math.min(d, e.B + e.F * .5 + 1);
          if (d > 1e-6) start = [start[0] + (fr[0] - start[0]) / d * k, start[1] + (fr[1] - start[1]) / d * k]; } } }
    const go = (from, fade) => {
      const hh = target ? Math.atan2(target[1] - from[1], target[0] - from[0]) : W.pose.h;
      const V2 = Object.create(W); V2.pose = Object.assign({}, W.pose, { x: from[0], y: from[1], h: hh, off: false });
      const parts = [{ def: { apply(p, u, ps){ ps.off = false; ps.x = from[0]; ps.y = from[1]; ps.h = hh; ps.fade = fade ? clamp(u / fade) : 1; } }, plan: {}, dur: fade }];
      if (target){ const wp = F.walkPlan({ to: s.to, via: s.via, speed: s.speed, avoid: true, pass_gap: s.pass_gap }, V2, { from }); parts.push({ def: 'walk', plan: wp, dur: wp.dur }); }
      return F.chain(parts); };
    try { if (edgeErr) throw edgeErr; return go(start, s.fade); }
    catch (e) {                                       // no way in from that side (a room's walls): come in through the set's door
      const door = side && Object.values(W.props).find(i => i.cutaway && (i.anchors(i.state) || {}).door);
      if (!door) throw e;
      return Object.assign(go(W.point(door.id + '.door', W.start).slice(0, 2), s.fade), { door: true });
    }
  },
  apply: (p, u, pose, F) => PM.film.applyChain(p, u, pose, F),
});
