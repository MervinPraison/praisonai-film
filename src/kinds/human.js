/* kind 'human': a jointed toy-like person of any age, build, skin, hair and outfit (generalises src/rig.js person()).
   height multiplies the age's usual height (adult 1 = about 34 units to the crown, child about 0.62 of that).
   Honours every pose key: walk/run (feet planted, no sliding), sit/seatZ, reach/target, hold/held, give/giveTo, wave,
   point/pointAt, talk, nod, lookAt, jump, plus mood on the face. Colours: '#rrggbb' or a palette name. */

(function(){
  const { mat, pt, blob, dome, obox, flap, dotOn, facesViewer, EYE_SEEN, rng, pick, face, shell, biped, groundOf } = CAST;
  // hairstyles and accessories are parts (src/parts/*/NAME.js, type 'part'): this file only gives them sockets

  const AGES = {
    adult: { K: 1,   leg: 1,   torso: 1,   arm: 1,   head: 1,    width: 1,    stoop: 0,   gait: 1,   swing: 1,  speed: 21 },
    child: { K: .62, leg: .84, torso: .9,  arm: .86, head: 1.42, width: 1.12, stoop: 0,   gait: 1,   swing: 1,  speed: 17 },
    elder: { K: .97, leg: .97, torso: .97, arm: 1,   head: 1,    width: 1.04, stoop: .2,  gait: .78, swing: .5, speed: 14 },
  };
  const BUILDS = { slim: .84, average: 1, broad: 1.24 };
  const PROPS = ['head', 'leg', 'torso', 'arm', 'width'];     // proportions: {head, leg, torso, arm, width} over the age's own
  const TOPS = ['tshirt', 'shirt', 'jacket', 'hoodie', 'dress', 'coat'];
  const BOTTOMS = ['trousers', 'shorts', 'skirt'];

  function proportions(look){
    let A = AGES[look.age] || AGES.adult;
    const own = look.proportions || {};
    if (PROPS.some(k => own[k] != null)){ A = Object.assign({}, A); for (const k of PROPS) if (own[k] != null) A[k] = own[k]; }
    const w = BUILDS[look.build] || 1, K = A.K * (look.height || 1), W = w * A.width;
    const thigh = 7.3*K*A.leg, shin = 7.1*K*A.leg;
    return { A, K, w: W, thigh, shin, ankleH: 1.1*K, foot: 3.0*K*Math.sqrt(A.leg), hipW: 1.9*K*W, torso: 10.6*K*A.torso,
      torsoR0: 3.3*K*W, torsoR1: 3.9*K*W, chestR: 3.9*K*W, shW: 4.4*K*W, upper: 6.1*K*A.arm, fore: 5.6*K*A.arm,
      neckL: (look.age === 'child' ? .5 : 1)*K, headR: 3.6*K*A.head, stoop: A.stoop, swing: A.swing,
      stride: (thigh + shin)*1.55*A.gait, runStride: (thigh + shin)*2.4*A.gait, limb: K*Math.sqrt(W) };
  }
  // the parts this person wears (extras) and their hairstyle, in one list
  const partsOf = look => [...PM.parts.worn('human', look), { name: look.hair.style, def: PM.get('part', look.hair.style), params: {} }];
  // a part that asks for a grip (an umbrella) carries the left hand at the chest
  const gripped = (pose, parts) => parts.some(p => p.def.grip && p.def.socket === 'hand_l') && !(pose.carryL > 0) ? Object.assign({}, pose, { carryL: 1 }) : pose;
  // every socket a part can sit on: {o, B, s, at()} (docs/architecture.md "Making characters")
  function sockets(J, Q){
    const K = Q.K, r = Q.headR, F = PM.parts.frame, R = J.arms.find(a => a.sg < 0), L = J.arms.find(a => a.sg > 0);
    return { head: F(J.hc, J.HB, r), crown: F(add3(J.hc, mul3(J.HB.up, r)), J.HB, r), face: F(add3(J.hc, mul3(J.HB.fw, r)), J.HB, r),
      nape: F(J.neckTop, { fw: J.B.fw, sd: J.B.sd, up: J.spine }, r), neck: F(J.neck, J.Bt, K), back: F(J.hip, J.Bt, K), hip: F(J.hip, J.B, K),
      hand_r: F(R.hd, J.B, K), hand_l: F(L.hd, J.B, K), shoulder_r: F(R.sh, J.B, K), shoulder_l: F(L.sh, J.B, K) };
  }

  function draw(pose, look, ctx){
    const parts = partsOf(look); pose = gripped(pose, parts);
    const G = groundOf(pose, ctx), Q = proportions(look), K = Q.K, J = biped(pose, Q, G), { fw, sd } = J.B, t = pose.t || 0;
    const skin = mat(look.skin), hairM = mat(look.hair.color), topM = mat(look.top.color), botM = mat(look.bottom.color), shoe = mat(look.shoes);
    const S = sockets(J, Q), body = { K, torso: Q.torso, torsoR: Q.torsoR1, width: Q.w, hipW: Q.hipW, headR: Q.headR };
    const drawn = PM.parts.render(parts, S, look, { pose, t, body, kind: 'human' }), layer = n => drawn[n] || { svg: '', items: [] };
    const top = look.top.style, bot = look.bottom.style, long = top !== 'tshirt' && top !== 'dress';
    const skirtLen = top === 'dress' ? Q.thigh*1.05 : bot === 'skirt' ? Q.thigh*.95 : top === 'coat' ? Q.thigh*.75 : 0;
    const skirtM = top === 'dress' || top === 'coat' ? topM : botM;
    const items = [], lw = 1, L = Q.limb;
    const legM = (top === 'dress' || bot === 'skirt') ? skin : botM, shinM = bot === 'shorts' || top === 'dress' || bot === 'skirt' ? skin : botM;
    // legs (and a skirt, dress or coat over the thighs, drawn after them in one group)
    let lower = '';
    const legParts = [];
    for (const g of J.legs){
      const thighSvg = rod(g.hj, g.knee, 1.7*L, bot === 'shorts' && !skirtLen ? botM : legM, toneI, lw);
      const kneeCap = bot === 'shorts' && !skirtLen ? rod(lerp3(g.hj, g.knee, .55), g.knee, 1.45*L, skin, toneI, lw*.8) : '';
      const shinSvg = rod(g.knee, g.ank, 1.45*L, shinM, toneI, lw) + (shinM === skin ? '' : '');
      const shoeSvg = rod(add3(g.ank, mul3(sub(g.toe, g.ank), -.22)), g.toe, 1.3*L, shoe, toneI, lw);
      legParts.push({ g, thighSvg: thighSvg + kneeCap, shinSvg, shoeSvg });
    }
    const pel0 = add3(J.hip, mul3(J.spine, -1.2*K)), pel1 = add3(J.hip, mul3(J.spine, 2.6*K));
    if (skirtLen){
      const waist = add3(J.hip, mul3(J.spine, 1.6*K)), hemC = add3(J.hip, [0, 0, -skirtLen + 1.6*K]);
      const sitFlare = J.sit*Q.thigh*.5, hem = add3(hemC, mul3(fw, sitFlare)), hemR = Q.torsoR0*(top === 'coat' ? 1.18 : 1.45) + J.sit*1.5*K;
      const thighs = legParts.map(p => ({ at: mid3(p.g.hj, p.g.knee), svg: p.thighSvg }));
      lower = byDepth(thighs) + rod(waist, hem, Q.torsoR0*1.02, skirtM, toneI, 1.2, hemR, 18);
      items.push({ at: add3(J.hip, [0, 0, -2*K]), svg: lower });
    } else {
      for (const p of legParts) items.push({ at: add3(mid3(p.g.hj, p.g.knee), mul3(fw, .4*K)), svg: p.thighSvg });
      items.push({ at: J.hip, svg: rod(pel0, pel1, Q.torsoR0*.97, botM, toneI, 1.3) });
    }
    for (const p of legParts){
      items.push({ at: mid3(p.g.knee, p.g.ank), svg: p.shinSvg });
      items.push({ at: add3(mid3(p.g.ank, p.g.toe), [0, 0, -.5]), svg: p.shoeSvg });
    }
    // torso and its details (collars, zips, pockets, buttons) on the front
    const tb = add3(J.hip, mul3(J.spine, 1.6*K)), Bt = J.Bt;
    let torso = rod(tb, add3(J.neck, mul3(J.spine, -1.2*K)), Q.torsoR0, topM, toneI, 1.6, Q.torsoR1)
      + blob(add3(J.neck, mul3(J.spine, -1.2*K)), Bt, Q.torsoR1*.98, Q.shW + .2*K, 1.7*K, topM, 1.4);
    const frontN = Bt.fw, onFront = (a, r) => add3(J.hip, mul3(J.spine, a), mul3(frontN, r));
    const fr = k => lerp(Q.torsoR0, Q.torsoR1, k) + .05*K;
    if (facesViewer(frontN, -.05)){
      if (top === 'jacket' || top === 'coat'){
        torso += line([onFront(2.2*K, fr(.05)), onFront(Q.torso - .6*K, fr(1))], .9);
        for (const sg of [1, -1]) torso += line([onFront(Q.torso - .3*K, fr(1)), add3(onFront(Q.torso - 3.2*K, fr(.75)), mul3(sd, 1.3*K*sg))], .8);
        if (top === 'coat') for (const a of [.35, .55, .75]) torso += dotOn(add3(onFront(Q.torso*a, fr(a)), mul3(sd, .9*K)), frontN, .32*K);
      }
      if (top === 'shirt'){
        for (const sg of [1, -1]) torso += shape([onFront(Q.torso + .2*K, fr(1)), add3(onFront(Q.torso + .2*K, fr(1)), mul3(sd, 1.6*K*sg)), add3(onFront(Q.torso - 1.5*K, fr(.9)), mul3(sd, .3*K*sg))], '#fffaf0', .6);
        for (const a of [.4, .6, .8]) torso += dotOn(onFront(Q.torso*a, fr(a)), frontN, .25*K);
      }
      if (top === 'hoodie'){
        const p = [add3(onFront(2.6*K, fr(.1)), mul3(sd, 2.2*K)), add3(onFront(2.6*K, fr(.1)), mul3(sd, -2.2*K)), add3(onFront(5.2*K, fr(.4)), mul3(sd, -1.5*K)), add3(onFront(5.2*K, fr(.4)), mul3(sd, 1.5*K))];
        torso += shape(p, topM.m, .7);
        for (const sg of [1, -1]) torso += line([add3(onFront(Q.torso - .4*K, fr(1)), mul3(sd, .6*K*sg)), add3(onFront(Q.torso - 3*K, fr(.8)), mul3(sd, .6*K*sg))], .6);
      }
      if (top === 'dress') torso += line([add3(onFront(1.7*K, fr(.02)), mul3(sd, -Q.torsoR0)), add3(onFront(1.7*K, fr(.02)), mul3(sd, Q.torsoR0))], .8);
    }
    items.push({ at: add3(J.hip, mul3(J.spine, Q.torso*.55)), svg: torso });
    // things worn on the back sort behind the torso from the front and in front of it from behind
    const back = (a, k) => add3(J.hip, mul3(J.spine, a), mul3(Bt.fw, -k));
    if (top === 'hoodie') items.push({ at: back(Q.torso, Q.torsoR1 + 2*K), svg: blob(add3(J.neck, mul3(Bt.fw, -2.2*K), mul3(J.spine, .3*K)), Bt, 1.9*K, 2.8*K*Q.w, 1.7*K, topM, 1.1) });
    items.push(...layer('back').items);
    // arms: sleeves in the top colour, forearms bare for a t-shirt or dress
    let handR = null;
    for (const a of J.arms){
      const sleeve = rod(a.sh, a.el, 1.45*L, topM, toneI, lw), fore = rod(a.el, a.hd, 1.15*L, long ? topM : skin, toneI, lw);
      let hand = ball(a.hd, 1.25*L, skin, .8);
      if (a.point){ const d = norm(sub(a.hd, a.el)); hand += rod(a.hd, add3(a.hd, mul3(d, 2.2*K)), .45*K, skin, toneI, .7); }
      const outward = mul3(sd, .6*K*a.sg);
      items.push({ at: add3(mid3(a.sh, a.el), outward), svg: sleeve + ball(a.sh, 1.2*L, topM, .5) });
      items.push({ at: add3(mid3(a.el, a.hd), outward), svg: fore + hand });
      if (a.sg < 0) handR = a.hd;
    }
    items.push(...layer('hip').items);
    // held thing in the right hand (a draw function, or a name the film can draw through ctx.drawHeld)
    if (pose.held && handR && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const at = add3(handR, mul3(fw, .8*K), [0, 0, 1.8*K]);
      const svg = typeof pose.held === 'function' ? pose.held(at, pose.h || 0) : ctx.drawHeld ? ctx.drawHeld(pose.held, at, pose.h || 0)
        : obox(at, J.B, 1.2*K, 1.6*K, 1.2*K, PALS.mustard, 1);
      items.push({ at: add3(handR, mul3(fw, 1.2*K)), svg });
    }
    items.push(...layer('hand').items);
    // neck and scarf
    let neckSvg = rod(add3(J.neck, mul3(J.spine, -.6*K)), add3(J.neckTop, mul3(J.spine, .6*K)), 1.1*K*(look.age === 'child' ? 1.15 : 1), skin, toneI, .9);
    neckSvg += layer('neck').svg;
    items.push(...layer('neck').items);
    items.push({ at: add3(J.neck, mul3(J.spine, .2*K)), svg: neckSvg });
    // head, face, hair and headwear
    const r = Q.headR, hc = J.hc, HB = J.HB, faceOn = dot(rotV(HB.fw), [1, 1, 1]) > 0;
    // hair: its front shell (layer hair), what sits on the crown (crown) and what hangs behind (hairback, its own piece)
    const hb = layer('hairback');
    if (hb.svg) items.push({ at: add3(hc, mul3(J.B.fw, -1.6*r), [0, 0, -1.2*r]), svg: hb.svg });
    items.push(...hb.items);
    let headSvg = blob(hc, HB, r, r, r, skin, 1.3);
    const mood = pose.mood || look.mood || 'happy';   // a say's mood: reaches the face without life (fk3)
    const browOut = [];                                                  // raised brows, drawn over the fringe (F2)
    let faceSvg = face(hc, HB, r, { mood, talk: clamp(pose.talk || 0), t, eyeK: look.age === 'child' ? 1.2 : 1, browCol: (typeof window !== 'undefined' && window.__BROWCOL) || hairM.d, browOver: typeof window !== 'undefined' && window.__BROWCOL, blink: pose.blink, moodW: pose.moodW, browOut });
    // cheeks; then the face parts (moustache, glasses, ...) sit on the face, the beard under its features
    if (look.age === 'child') for (const sg of [1, -1]){ const n = norm(add3(HB.fw, mul3(HB.sd, .55*sg), mul3(HB.up, -.25)));
      faceSvg = dotOn(add3(hc, mul3(n, r*.99)), n, .17*r, '#f2a0a0') + faceSvg; }
    faceSvg += layer('face').svg;
    const beardSvg = layer('beard').svg, hairFront = layer('hair').svg, crownHair = layer('crown').svg, wear = layer('wear').svg;
    // order: hair behind the face when the face is toward us, over the head from behind
    const headAll = faceOn ? (crownHair + headSvg + beardSvg + faceSvg + hairFront + browOut.join('') + wear) : (headSvg + beardSvg + faceSvg + hairFront + crownHair + browOut.join('') + wear);
    for (const n of ['crown', 'beard', 'face', 'hair', 'wear']) items.push(...layer(n).items);
    items.push({ at: hc, svg: headAll });
    const H = J.hc[2] + r*1.3 - G;
    const R = Math.max(5*K, Q.upper + Q.fore);
    const x = pose.x || 0, y = pose.y || 0;
    return { box: [[x - R, y - R, G], [x + R, y + R, G + H + (J.jump || 0)]], svg: byDepth(items),
      shadowPts: [...J.legs.flatMap(g => [g.ank, g.toe, g.knee]), J.hip, J.neck, ...J.arms.map(a => a.hd), add3(hc, [0, 0, r*1.1]), add3(hc, mul3(sd, r)), add3(hc, mul3(sd, -r))] };
  }

  function anchors(pose, look, ctx){
    pose = gripped(pose, partsOf(look));
    const G = groundOf(pose, ctx), Q = proportions(look), J = biped(pose, Q, G);
    const R = J.arms.find(a => a.sg < 0), Lh = J.arms.find(a => a.sg > 0), feet = mid3(J.legs[0].ank, J.legs[1].ank);
    return { hand_r: R.hd, hand_l: Lh.hd, elbow_r: R.el, elbow_l: Lh.el, shoulder_r: R.sh, shoulder_l: Lh.sh, head: J.hc, eye: add3(J.hc, mul3(J.HB.fw, Q.headR*.95)), mouth: add3(J.hc, mul3(J.HB.fw, Q.headR*.9), [0, 0, -Q.headR*.35]),
      chest: add3(J.neck, mul3(J.spine, -3*Q.K), mul3(J.Bt.fw, Q.chestR)), hip: J.hip, feet: [feet[0], feet[1], G + (pose.jump || 0)], foot_l: J.legs[0].ank, foot_r: J.legs[1].ank,
      knee_l: J.legs[0].knee, knee_r: J.legs[1].knee, elbow_r: R.el, elbow_l: Lh.el, shoulder_r: R.sh, shoulder_l: Lh.sh,   // the limbs' joints (interpenetration samples along each bone)
      top: add3(J.hc, [0, 0, Q.headR*1.25]) };
  }

  // a seeded look (seed: N) comes from library/pools/human.yaml (src/kinds/_pool.js)

  PM.define('kind', 'human', {
    doc: 'a person: any age, build, skin, hair and outfit; walks, runs, sits, reaches, holds, gives, waves, points, talks',
    face: true,                                    // judged as a person by the edit (PM.film.HAS_FACE): faces seen, backs of heads
    colours: ['skin', 'hair.color', 'top.color', 'bottom.color', 'shoes'],
    params: { height: 1, build: 'average', age: 'adult', skin: '#f6c9a4', hair: { style: 'bun', color: '#5a3a28' },
      top: { style: 'tshirt', color: 'blush' }, bottom: { style: 'trousers', color: '#465a92' }, shoes: '#2a2420', extras: [], mood: 'happy',
      proportions: { head: null, leg: null, torso: null, arm: null, width: null } },
    // hairstyles and extras are whatever parts are loaded (PM.list('part')): read when a character is made
    choices: { build: Object.keys(BUILDS), age: Object.keys(AGES), get 'hair.style'(){ return PM.parts.names('human', 'hair'); }, 'top.style': TOPS,
      'bottom.style': BOTTOMS, get extras(){ return PM.parts.names('human', 'extra'); }, mood: ['happy', 'neutral', 'sad', 'surprised'] },
    check(look, name){ PM.parts.worn('human', look, name);
      for (const k of PROPS){ const v = (look.proportions || {})[k]; if (v != null && !(typeof v === 'number' && v > .2 && v < 4))
        throw new Error(`character '${name}': proportions ${k}: a number from 0.2 to 4 (1 = an adult's), not ${JSON.stringify(v)}`); } },
    poses: ['walk', 'run', 'sit', 'reach', 'hold', 'give', 'wave', 'point', 'talk', 'nod', 'lookAt', 'jump'],
    stride: 22.3,
    strideOf: (look, pose) => { const Q = proportions(look), k = pose && pose.run ? pose.run / Math.max(1e-6, (pose.walk || 0) + pose.run) : 0; return lerp(Q.stride, Q.runStride, k); },
    speedOf: look => (AGES[look.age] || AGES.adult).speed * (look.height || 1),
    heightOf: look => { const Q = proportions(look); return Q.ankleH + (Q.thigh + Q.shin)*.985 + Q.torso + Q.neckL + Q.headR*2.1; },
    draw, anchors,
  });
})();
