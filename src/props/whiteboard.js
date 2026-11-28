/* prop: whiteboard. A whiteboard on a stand facing +u, with a pen tray; state writing 0..1 draws a sketch (a box,
   an arrow and lines of writing) stroke by stroke. Anchors: front (where to stand to write), board (centre),
   pen (in the tray). */
PM.define('prop', 'whiteboard', {
  doc: 'a whiteboard on a stand that gets written on', params: { width: 34, color: '#fbfaf3', frame: '#c6ccce', ink: '#2f5fb3' },
  state: { writing: 0 },
  size: p => [10, p.width + 2, 36],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, fr = pkMat(p.frame), z0 = 14, z1 = 34, it = [];
    for (const sg of [-1, 1]){ const v = sg * (W - 2);
      it.push(F.piece([-4.5, v - .6, 0, 4.5, v + .6, z1], F.rod([0, v, 0], [0, v, z1 - 1], .5, fr, .8) + F.rod([-4.5, v, .4], [4.5, v, .4], .5, fr, .8) + F.ball([-4.5, v, .4], .55, DARK, .5) + F.ball([4.5, v, .4], .55, DARK, .5))); }
    let b = F.box(-.6, -W, z0, .4, W, z1, fr, 1.1);
    if (F.vis(1, 0, 0)){ b += shape(on(F.pu(.45), rectUV(-W + .8, z0 + .8, W - .8, z1 - .8)), p.color, .8);
      // the sketch, revealed stroke by stroke
      const strokes = [[[-W + 4, z1 - 5], [-W + 12, z1 - 5], [-W + 12, z1 - 11], [-W + 4, z1 - 11], [-W + 4, z1 - 5]], [[-W + 13.5, z1 - 8], [-W + 20, z1 - 8]],
        [[-W + 18.5, z1 - 6.6], [-W + 20, z1 - 8], [-W + 18.5, z1 - 9.4]], [[-W + 21.5, z1 - 5], [W - 3, z1 - 11]], [[-W + 21.5, z1 - 11], [W - 3, z1 - 5]],
        [[-W + 4, z0 + 6], [W - 8, z0 + 6]], [[-W + 4, z0 + 3.5], [W - 14, z0 + 3.5]]];
      const k = st.writing * strokes.length;
      strokes.forEach((s0, i) => { const part = clamp(k - i); if (part <= 0) return;
        let len = 0; const seg2 = []; for (let j = 1; j < s0.length; j++){ const l = Math.hypot(s0[j][0] - s0[j - 1][0], s0[j][1] - s0[j - 1][1]); seg2.push(l); len += l; }
        let left = part * len; const pts = [s0[0]];
        for (let j = 1; j < s0.length && left > 0; j++){ const l = seg2[j - 1], f2 = Math.min(1, left / l); pts.push([lerp(s0[j - 1][0], s0[j][0], f2), lerp(s0[j - 1][1], s0[j][1], f2)]); left -= l; }
        b += PM.draw.ink(pd(on(F.pu(.5), pts), false), i >= 5 ? .9 : 1.1, p.ink); });
    }
    b += F.box(.4, -W + 2, z0 - .2, 2.2, W - 2, z0 + .4, fr, .7) + F.rod([1.3, -3, z0 + .9], [1.3, 1.5, z0 + .9], .35, pkMat(p.ink), .5);
    it.push(F.piece([-.6, -W, z0 - .2, 2.2, W, z1], b));
    return { parts: [F.part(null, [-4.5, -W, 0, 4.5, W, z1], pkSort(it))], shadowPts: [F.pts(-.6, -W, z0, .4, W, z1), F.pts(-4.5, -W + 1.4, 0, 4.5, -W + 2.6, z1)] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx); return { front: F.at(9, -4, 0), board: F.at(.5, 0, 24), pen: F.at(1.3, -.75, 14.9) }; },
});
