/* kind 'dog': a four-legged dog (shared rig in _cast.js quadKind). size 1 = a mid-sized dog, shoulder about a third of
   an adult's height. ears floppy | pointy | small; tail long | short | curly; spots and collar are optional colours. */

(function(){
  const { mat, pt, blob, flap, dotOn, rng, pick, quadKind, animalEyes } = CAST;

  function Q(look){
    const K = look.size || 1, backH = 11*K, rootDrop = 1.6*K, pawR = .9*K;
    const leg = (backH - rootDrop - pawR)*1.04;
    return { K, backH, bodyL: 11*K, backR: 3.4*K, rumpR: 3.4*K, headR: 3.3*K, headLong: 1.05, neckL: 4.2*K, neckR: 1.9*K, legW: 2.1*K,
      rootDrop, pawR, legF: leg, legH: leg*1.02, legR: 1.25*K, stride: 16*K, runStride: 24*K,
      tailN: look.tail === 'short' ? 2 : 5, tailLen: (look.tail === 'short' ? 2.5 : 8)*K, tailR: .8*K, tailCurl: look.tail === 'curly' ? 3.6 : 1.2,
      tailLift: look.tail === 'curly' ? 1.6 : .9, wag: .5, wagHz: 11, snout: 2.6*K, sitWrap: 1.4 };
  }
  function face(J, Qd, look, t, pose, m){
    const { hc, HB } = J, r = Qd.headR, out = [];
    const s0 = add3(hc, mul3(HB.fw, r*.7), mul3(HB.up, -r*.3)), s1 = add3(hc, mul3(HB.fw, r*1.05 + Qd.snout), mul3(HB.up, -r*.38));
    let snout = rod(s0, s1, r*.55, m.belly, toneI, 1.1, r*.45) + ball(s1, r*.45, m.belly, .9) + ball(add3(s1, mul3(HB.fw, r*.36), mul3(HB.up, r*.16)), r*.24, DARK, .8);
    const open = clamp(pose.talk || 0) * Math.abs(Math.sin(t*8));
    if (open > .1){ const j0 = add3(s0, mul3(HB.up, -r*.35)), j1 = add3(s1, mul3(HB.up, -r*(.3 + .5*open)), mul3(HB.fw, -r*.3));
      snout = rod(j0, j1, r*.3, matOf('#b24a4a'), toneI, .9, r*.22) + snout; }
    out.push({ at: mid3(s0, s1), svg: snout });
    out.push({ at: add3(hc, mul3(HB.fw, r*1.2)), svg: animalEyes(hc, HB, r, 1.05, PM.draw.inkColor(), .42, .28, pose.blink || 0) });
    for (const sg of [1, -1]){
      const root = add3(hc, mul3(HB.sd, r*.62*sg), mul3(HB.up, r*.72));
      let pts;
      if (look.ears === 'pointy') pts = [add3(root, mul3(HB.fw, r*.45)), add3(root, mul3(HB.fw, -r*.4)), add3(root, mul3(HB.up, r*1.1), mul3(HB.sd, r*.25*sg))];
      else if (look.ears === 'small') pts = [add3(root, mul3(HB.fw, r*.3)), add3(root, mul3(HB.fw, -r*.35)), add3(root, mul3(HB.up, r*.55), mul3(HB.sd, r*.35*sg), mul3(HB.fw, r*.2))];
      else pts = [add3(root, mul3(HB.fw, r*.4)), add3(root, mul3(HB.fw, -r*.45)), add3(root, mul3(HB.sd, r*.55*sg), mul3(HB.up, -r*1.2), mul3(HB.fw, -r*.25)), add3(root, mul3(HB.sd, r*.5*sg), mul3(HB.up, -r*1.05), mul3(HB.fw, r*.35))];
      out.push({ at: add3(avg(pts), mul3(HB.sd, r*.2*sg)), svg: flap(pts, look.earColor ? mat(look.earColor) : m.coat, 1) });
    }
    return out;
  }
  // a seeded look (seed: N) comes from library/pools/dog.yaml (src/kinds/_pool.js)
  PM.define('kind', 'dog', Object.assign(quadKind({ Q, face }), {
    animalFace: true,                              // a face: judged like a person when the shot's subject or one of a pair (PM.film.ANIMAL_FACE; lane stg)
    doc: 'a dog: walks, trots, runs, sits, wags, barks, carries things in its mouth, gives a paw',
    colours: ['color', 'belly', 'spots', 'collar', 'earColor', 'socks', 'tailTip'],
    params: { size: 1, color: '#c98a4b', belly: '#f3e2c4', ears: 'floppy', tail: 'long', spots: null, collar: 'tomato', earColor: null, socks: null, tailTip: null,
      proportions: CAST.PROPORTIONS() },
    choices: { ears: ['floppy', 'pointy', 'small'], tail: ['long', 'short', 'curly'] },
    stride: 16, speedOf: look => 22*(look.size || 1),
  }));
})();
