/* kind 'bird': a small round bird. walk and run are hops (the body moves in jumps, so planted feet never slide);
   `fly` (0..1) folds the legs and flaps the wings, with the height in pose.z; sit settles it down on its belly.
   Also lookAt, nod (a peck), talk (the beak opens: singing), wave (one wing), jump, reach (pecks toward target) and
   hold/give (carries `held` in the beak). anchors: hand_r = beak tip. */

(function(){
  const { mat, basis, blob, shell, flap, rot, rng, pick, animalEyes, groundOf } = CAST;

  function Q(look){ const K = look.size || 1;
    return { K, legL: 2.6*K, rf: 3.1*K, rs: 2.2*K, ru: 2.3*K, headR: 1.7*K, span: 5.2*K, chord: 3*K, stride: 7*K, runStride: 11*K, hop: 2.2*K }; }

  function rig(pose, look, ctx){
    const G = groundOf(pose, ctx), q = Q(look), K = q.K, t = pose.t || 0, h = pose.h || 0;
    const walk = clamp(pose.walk || 0), run = clamp(pose.run || 0), fly = clamp(pose.fly || 0), sit = ease(clamp(pose.sit || 0));
    const gait = clamp(walk + run) * (1 - fly) * (1 - sit), runK = walk + run > 0 ? run / (walk + run) : 0, S = lerp(q.stride, q.runStride, runK);
    // hops: the body waits on the ground, then jumps the whole stride; visual offset from the steady position
    const u = (((pose.phase || 0) / (2*Math.PI)) % 1 + 1) % 1, e = u < .4 ? 0 : (k => k*k*(3 - 2*k))((u - .4)/.6);
    const B0 = basis(h), hopOff = S*(e - u)*gait, air = u < .4 ? 0 : Math.sin(Math.PI*(u - .4)/.6);
    const x = (pose.x || 0) + B0.fw[0]*hopOff, y = (pose.y || 0) + B0.fw[1]*hopOff;
    const z = G + air*q.hop*gait*lerp(1, 1.5, runK) + Math.max(0, pose.jump || 0);
    const pitch = lerp(lerp(.38, .05, fly), .12, sit), Bb = basis(h, pitch);
    const legLift = Math.max(fly, sit), bc = [x, y, z + lerp(q.legL + q.ru*.72, q.ru*.85, sit) + fly*q.ru*.3];
    // head
    let hc = add3(bc, mul3(Bb.fw, q.rf*.78), [0, 0, q.ru*.95 - fly*q.ru*.3]);
    let yaw = 0, hp = 0;
    const beakTo = (pose.reach || 0) > 0 && pose.target ? [pose.reach, pose.target] : (pose.give || 0) > 0 && pose.giveTo ? [pose.give, pose.giveTo] : null;
    if (beakTo){ const dv = sub(beakTo[1], hc), dl = Math.min(Math.hypot(...dv), q.headR*2.2); hc = lerp3(hc, add3(hc, mul3(norm(dv), dl)), beakTo[0]); }
    const lk = pose.lookAt || (beakTo ? beakTo[1] : null);
    if (lk){ const dv = sub(lk, hc); yaw = clamp(angLerp(0, Math.atan2(dv[1], dv[0]) - h, 1), -1.6, 1.6); hp = clamp(Math.atan2(dv[2], Math.hypot(dv[0], dv[1])), -.8, .6); }
    const peck = (pose.nod || 0) * (.5 - .5*Math.cos(t*6));
    hp -= peck*.9; hc = add3(hc, mul3(B0.fw, peck*q.headR*.6), [0, 0, -peck*q.headR*.5]);
    const HB = basis(h + yaw, hp + .05*Math.sin(t*1.7));
    const beakTip = add3(hc, mul3(HB.fw, q.headR*2.25), mul3(HB.up, -q.headR*.15));
    return { G, q, K, t, Bb, B0, bc, hc, HB, fly, sit, legLift, gait, air, beakTip, x, y, z };
  }

  function draw(pose, look, ctx){
    const R = rig(pose, look, ctx), { q, K, t, Bb, bc, hc, HB } = R, items = [];
    const body = mat(look.color), belly = mat(look.belly), wingM = mat(look.wing), beakM = mat(look.beak), legM = mat(look.legs);
    const br = 1 + .045 * (pose.breathe || 0);
    items.push({ at: bc, svg: blob(bc, Bb, q.rf, q.rs*br, q.ru*br, body, 1.5, 16, 9) + shell(bc, Bb, [q.rf*1.02, q.rs*1.02*br, q.ru*1.02*br], belly, n => Math.min(n[0] - .05 + .25*n[2], .45 - n[2], .8 - Math.abs(n[1])), .7) });
    // tail fan
    const tb = add3(bc, mul3(Bb.fw, -q.rf*.8), mul3(Bb.up, q.ru*.1)), td = norm(add3(mul3(Bb.fw, -1), mul3(Bb.up, .35 - .5*R.fly)));
    const tside = Bb.sd;
    items.push({ at: add3(tb, mul3(td, 1.5*K)), svg: flap([add3(tb, mul3(tside, .6*K)), add3(tb, mul3(td, 3.4*K), mul3(tside, 1.4*K)), add3(tb, mul3(td, 3.8*K)), add3(tb, mul3(td, 3.4*K), mul3(tside, -1.4*K)), add3(tb, mul3(tside, -.6*K))], wingM, 1) });
    // wings: folded along the body, spread and flapping in flight (or one wing waving)
    for (const sg of [1, -1]){
      const open = Math.max(R.fly, sg > 0 ? clamp(pose.wave || 0) : 0);
      const root = add3(bc, mul3(Bb.sd, q.rs*.82*sg), mul3(Bb.up, q.ru*.35), mul3(Bb.fw, q.rf*.25));
      const flapA = open*(.35 + .95*Math.sin(t*(R.fly > 0 ? 15 : 9)));
      const out = rot(mul3(Bb.sd, sg), Bb.fw, flapA*sg), span = lerp3(mul3(Bb.fw, -1), out, open), sp = norm(span);
      const back = mul3(Bb.fw, -1), along = norm(lerp3(back, sp, .85*open));
      const L = lerp(q.chord*1.25, q.span, open);
      const pts = [root, add3(root, mul3(along, L*.55), mul3(Bb.up, q.ru*.18*(1 - open)), mul3(back, q.chord*.15*open)),
        add3(root, mul3(along, L), mul3(back, q.chord*.25*open)), add3(root, mul3(along, L*.6), mul3(back, q.chord*.8*open + q.chord*.05), mul3(Bb.up, -q.ru*.3*(1 - open))),
        add3(root, mul3(back, q.chord*.45))];
      const lift = mul3(Bb.sd, .25*K*sg*(1 - open));
      items.push({ at: add3(root, mul3(Bb.sd, (1 + 2*open)*sg*K), mul3(along, L*.3)), svg: flap(pts.map(p => add3(p, lift)), wingM, 1.1) });
    }
    // legs: thin, with three toes; tucked in flight, hidden when sitting
    if (R.legLift < .85) for (const sg of [1, -1]){
      const hipP = add3(bc, mul3(R.B0.sd, .9*K*sg), mul3(Bb.up, -q.ru*.55));
      const foot = [hipP[0] - R.B0.fw[0]*.2*K, hipP[1] - R.B0.fw[1]*.2*K, R.z + .15*K];
      const ft = lerp3(foot, add3(hipP, mul3(R.B0.fw, -1.6*K)), R.legLift);
      let leg = rod(hipP, ft, .28*K, legM, toneI, .7);
      for (const a of [-.5, 0, .5]){ const d = rot(R.B0.fw, [0, 0, 1], a); leg += line([ft, add3(ft, mul3(d, 1.2*K))], .8); }
      items.push({ at: add3(mid3(hipP, ft), mul3(R.B0.sd, .6*K*sg)), svg: leg });
    }
    // head, beak (opens to sing), eyes, crest
    const open = clamp(pose.talk || 0) * Math.abs(Math.sin(t*10));
    const b0 = add3(hc, mul3(HB.fw, q.headR*.75)), tip = R.beakTip;
    const beak = rod(add3(b0, mul3(HB.up, .25*K*open)), add3(tip, mul3(HB.up, .45*K*open)), .62*K, beakM, toneI, .8, .06*K)
      + (open > .1 ? rod(add3(b0, mul3(HB.up, -.25*K*open)), add3(tip, mul3(HB.up, -.5*K*open), mul3(HB.fw, -.4*K)), .45*K, beakM, toneI, .7, .05*K) : '');
    let head = blob(hc, HB, q.headR, q.headR*.95, q.headR, body, 1.3) + animalEyes(hc, HB, q.headR, 1.1, PM.draw.inkColor(), .62, .22, pose.blink || 0);
    if (look.crest){ const cb = add3(hc, mul3(HB.up, q.headR*.8));
      head += flap([add3(cb, mul3(HB.fw, .6*K)), add3(cb, mul3(HB.fw, -1.6*K), mul3(HB.up, 1.8*K)), add3(cb, mul3(HB.fw, -.8*K), mul3(HB.up, .4*K))], mat(look.crest), .8); }
    items.push({ at: hc, svg: head });
    items.push({ at: add3(mid3(b0, tip), mul3(HB.fw, .5*K)), svg: beak });
    if (pose.held && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const svg = typeof pose.held === 'function' ? pose.held(tip, (pose.h || 0) + Math.PI/2) : ctx.drawHeld ? ctx.drawHeld(pose.held, tip, pose.h || 0) : ball(tip, .8*K, PALS.tomato, .7);
      items.push({ at: add3(tip, mul3(HB.fw, .5)), svg });
    }
    const Rr = q.span + q.rf;
    return { box: [[R.x - Rr, R.y - Rr, R.G], [R.x + Rr, R.y + Rr, hc[2] + q.headR*2]], svg: byDepth(items),
      shadowPts: [add3(bc, mul3(Bb.fw, q.rf)), add3(bc, mul3(Bb.fw, -q.rf*1.6)), add3(bc, mul3(Bb.sd, q.rs*(1 + R.fly*2))), add3(bc, mul3(Bb.sd, -q.rs*(1 + R.fly*2))),
        add3(hc, [0, 0, q.headR]), [R.x, R.y, R.z], tip] };
  }
  function anchors(pose, look, ctx){
    const R = rig(pose, look, ctx);
    return { hand_r: R.beakTip, hand_l: R.beakTip, mouth: R.beakTip, head: R.hc, eye: add3(R.hc, mul3(R.HB.fw, R.q.headR*.8)),
      chest: add3(R.bc, mul3(R.Bb.fw, R.q.rf)), hip: R.bc, feet: [R.x, R.y, R.z], top: add3(R.hc, [0, 0, R.q.headR]) };
  }
  // a seeded look (seed: N) comes from library/pools/bird.yaml (src/kinds/_pool.js)

  PM.define('kind', 'bird', {
    animalFace: true,                              // a face: judged like a person when the shot's subject or one of a pair (PM.film.ANIMAL_FACE; lane stg)
    doc: 'a small round bird: hops, flies (fly + pose.z), pecks, sings, carries things in its beak',
    colours: ['color', 'belly', 'wing', 'beak', 'legs', 'crest'],
    params: { size: 1, color: '#5a82c6', belly: '#f3e2c4', wing: '#3c5a9a', beak: '#f4b829', legs: '#d49c1f', crest: null },
    poses: ['walk', 'run', 'fly', 'sit', 'reach', 'hold', 'give', 'wave', 'talk', 'nod', 'lookAt', 'jump'],
    stride: 7, strideOf: (look, pose) => { const q = Q(look), k = pose && pose.run ? pose.run / Math.max(1e-6, (pose.walk || 0) + pose.run) : 0; return lerp(q.stride, q.runStride, k); },
    speedOf: look => 9*(look.size || 1), heightOf: look => { const q = Q(look); return q.legL + q.ru*1.7 + q.headR*2; },
    draw, anchors,
  });
})();
