/* prop: mailbox. A rounded box on a post; a drop-down door on its front (state door 0..1), a flag on its left side
   (state flag 1 = up), a letter inside (state letter 1 = there). Generalised from src/world.js.
   Anchors: front (where a person stands to open it), door (the opening), handle, letter, top. */
PM.define('prop', 'mailbox', {
  furniture: true,                 // a body is never drawn inside it (rule interpenetration)
  doc: 'a post mailbox with a door, a flag and a letter', params: { color: 'tomato', flag_color: 'mustard', height: 30 },
  state: { door: 0, flag: 1, letter: 1 },
  size: [14, 12, 41],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), m = pkMat(p.color), inside = matOf('#b84a36'), z0 = p.height, z1 = z0 + 11, u0 = -7, u1 = 7;
    const prof = rrUV(-6, z0, 6, z1, 4.5, 6), d = st.door * 92 * Math.PI / 180;
    let s = F.rod([0, 0, 0], [0, 0, z0], 1.5, DARK, 1.2);
    const back = on(F.pu(u0), prof), front = on(F.pu(u1), prof);
    if (F.vis(-1,0,0)) s += shape(back, tone(F.N(-1,0,0), m), 1.4);
    s += loft(back, front, n => tone(n, m));
    // the front's rim round the opening (G9b, miras-letter 12.5 s: never drawn, so with the door open toward the camera the
    // grass showed through a ring round the opening and the door hung below it, detached)
    if (F.vis(1,0,0)){ s += shape(front, tone(F.N(1,0,0), m), 1.4) + shape(on(F.pu(u1 + .05), rrUV(-5.1, z0 + .9, 5.1, z1 - .9, 3.6, 6)), '#2a2420', 1);
      if (st.letter > .5) s += shape([[u1 - .2, -3, z0 + 2.2], [u1 - .2, 3, z0 + 2.2], [u1 - .2, 3, z0 + 6.4], [u1 - .2, -3, z0 + 6.4]].map(F.L3), '#fffaf0', .8); }
    s += hullInk([...back, ...front], 2.2);
    // the door is a slab DOOR_T thick, not a flat sheet: its inner and outer faces and the rim between them, so from a
    // side yaw an open door keeps its shape instead of shrinking to a flat red disc (miras-letter r3 12.5 s; Z3)
    const MB = PM.get('prop', 'mailbox'), { inner: dq, outer: dqo } = MB.door(p, st, ctx), dn = F.N(Math.cos(d), 0, -Math.sin(d)), ndn = dn.map(v => -v);
    s += vis(dn) ? shape(dq, tone(ndn, inside), 0) + loft(dq, dqo, n => tone(n, m)) + shape(dqo, tone(dn, m), 1.4)
                 : shape(dqo, tone(dn, m), 0) + loft(dq, dqo, n => tone(n, m)) + shape(dq, tone(ndn, inside), 1.4);
    s += hullInk([...dq, ...dqo], 1.4);
    const kt = .3 + MB.DOOR_T + .9;
    s += F.ball([u1 + kt * Math.cos(d) + 9 * Math.sin(d), 0, z0 + 9 * Math.cos(d) - kt * Math.sin(d)], .9, METAL, .8);
    const fa = st.flag * 90 * Math.PI / 180, fp = [u0 + 4, 6.8, z0 + 4], tip = [fp[0] - 10 * Math.cos(fa), fp[1], fp[2] + 10 * Math.sin(fa)];
    const fq = [tip, add3(tip, [3.6 * Math.sin(fa), 0, -3.6 * Math.cos(fa)]), add3(tip, [3.6 * Math.sin(fa) + 3 * Math.cos(fa), 0, -3.6 * Math.cos(fa) + 3 * Math.sin(fa)]), add3(tip, [3 * Math.cos(fa), 0, 3 * Math.sin(fa)])];
    const fl = F.rod(fp, tip, .55, pkMat(p.flag_color), .8) + F.poly(fq, pkMat(p.flag_color), 1, [0, 1, 0]) + F.poly(fq.slice().reverse(), pkMat(p.flag_color), 1, [0, -1, 0]);
    s = F.vis(0, 1, 0) ? s + fl : fl + s;
    // declared a little short on the front so a person standing at the open door sorts in front of it
    return { parts: [F.part(null, [u0 - 2, -7, 0, u1 + 4, 8, z1 + 8], s)],
      shadowPts: [[[u0, -6, z1], [u1, 6, z1], [u0, 6, z0], [u1, -6, z0], [0, 0, 0]].map(F.L3)] };
  },
  DOOR_T: 1.2,
  // the door's two faces in world points: inner (against the box when shut) and outer, DOOR_T apart along its normal
  door(p, st, ctx){ const F = pkFrame(p, ctx), z0 = p.height, z1 = z0 + 11, u1 = 7, d = st.door * 92 * Math.PI / 180, T = PM.get('prop', 'mailbox').DOOR_T;
    const prof = rrUV(-6, z0, 6, z1, 4.5, 6), at = k => ([v, w]) => F.at(u1 + .3 + k * Math.cos(d) + (w - z0) * Math.sin(d), v, z0 + (w - z0) * Math.cos(d) - k * Math.sin(d));
    return { inner: prof.map(at(0)), outer: prof.map(at(T)) }; },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), z0 = p.height, d = st.door * 92 * Math.PI / 180;
    return { front: F.at(14, -10, 0), door: F.at(8, 0, z0 + 5), letter: F.at(6, 0, z0 + 4.5), top: F.at(0, 0, z0 + 11),
      handle: F.at(7.3 + 9 * Math.sin(d) + 1.1 * Math.cos(d), 0, z0 + 9 * Math.cos(d) - 1.1 * Math.sin(d)) }; },
});
