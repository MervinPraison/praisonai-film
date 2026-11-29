/* env preset: rain. A grey sky, rain streaks in front of and behind the set (never indoors or under a roof), puddles
   with rings on the open ground, rain running down window glass. Every drop is a seeded hash of its index and its fall,
   so a frame is a pure function of t. */
PM.define('env', 'rain', { slot: 'weather', doc: 'rain: grey sky, streaks, puddles with rings, wet glass', sky_mix: ['#7d8893', .55], haze_mix: ['#9aa6ae', .5],
  sun: { shadow: .35 }, grade: { sat: .78, tint: [.93, .96, 1.02] }, stars: false,
  // one drop i at time X.t: its fall number k, where it is (x, y), how high its foot is (z) and its streak's two ends.
  // A drop falls 2.4 frame-sizes in FALL[0]..FALL[0]+FALL[1] s and its streak is LEN frame-sizes long, so from one frame
  // to the next (24 a second) it moves about one streak length: the eye joins the streaks into falling rain. At .5-.75 s
  // a fall a drop jumped twice its length a frame and the rain read as a flicker of dashes, never falling (demo-worlds
  // r3, docs/gaps.md Z3)
  FALL: [1.5, .5], LEN: .095,
  drop(E, X, i, t = X.t){
    const { c, base, hash } = X, e = c.e, L = e * this.LEN, wx = .25 + E.wind * .9;
    const T = this.FALL[0] + hash(i, 1) * this.FALL[1], ph = t / T + hash(i, 2), k = Math.floor(ph), u = ph - k;
    const x = c.c[0] + (hash(i, 3, k) - .5) * 3.4 * e, y = c.c[1] + (hash(i, 4, k) - .5) * 3.4 * e;
    const z = base + (1 - u) * 2.4 * e;
    return { k, x, y, z, a: [x, y, z], b: [x + wx * L * .7, y + wx * L * .3, z + L] }; },
  particles(E, X){
    const e = X.c.e, n = 320;
    const col = E.dark > .5 ? '#b8c9e2' : '#eef4f8', w = (2.2 * X.px * Math.max(1, e / 60)).toFixed(2);
    let back = '', front = '';
    for (let i = 0; i < n; i++){
      const d = this.drop(E, X, i);
      if (X.covered(d.x, d.y)) continue;
      const a = P(...d.a), b = P(...d.b);
      const s = `<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}"/>`;
      if (X.front(d.a)) front += s; else back += s; }
    const g = s => `<g stroke="${col}" stroke-width="${w}" stroke-linecap="round" opacity=".75">${s}</g>`;
    return { back: g(back), front: g(front) }; },
  ground(E, X){
    const W = X.W, [x0, y0, x1, y1] = W.bounds, D = Math.max(x1 - x0, y1 - y0), { hash } = X;
    const sheen = mix(E.sky[1], '#ffffff', .35), water = mix(E.sky[1], E.sky[0], .3), floor = E.indoorGround(W), m = 6;
    let s = '';
    for (let i = 0; i < 30; i++){
      const x = x0 - D * .35 + hash(i, 11) * (x1 - x0 + D * .7), y = y0 - D * .35 + hash(i, 12) * (y1 - y0 + D * .7), r = 4 + hash(i, 13) * 6;
      if (E.covered(x, y) || E.onSolid(x, y, r) || (floor && x > x0 - r - m && x < x1 + r + m && y > y0 - r - m && y < y1 + r + m)) continue;   // never on a room's floor
      const k = .55 + hash(i, 14) * .3, z = X.base + .2, wk = (1.2 * X.px * Math.max(1, X.c.e / 60)).toFixed(2);
      s += `<g opacity=".7">${fill(pd(on(PZ(z), ellUV(x, y, r, r * k, 22))), water)}</g>`
        + `<g opacity=".6">${fill(pd(on(PZ(z + .05), ellUV(x - r * .2, y + r * .15, r * .55, r * k * .3, 16))), sheen)}</g>`;
      const ru = (X.t * 1.4 + hash(i, 15)) % 1, rr = r * .15 + r * .65 * ru;
      s += `<path d="${pd(on(PZ(z + .1), ellUV(x, y, rr, rr * k, 18)))}" fill="none" stroke="${sheen}" stroke-width="${wk}" opacity="${(.8 * (1 - ru)).toFixed(2)}"/>`; }
    return s; },
  glass(E, X, q){
    const [a, b, , d] = q.pts, { hash } = X; let s = '', r = '';
    for (let i = 0; i < 7; i++){ const f = .1 + .8 * hash(i, 21), u = (X.t * (.25 + hash(i, 22) * .3) + hash(i, 23)) % 1;
      const top = add3(add3(a, mul3(sub(b, a), f)), mul3(sub(d, a), 1 - u * .7)), bot = add3(top, mul3(sub(a, d), .22));
      s += line([top, bot], .5); }
    // the rain outside seen through the glass: streaks falling down the pane, a fall every .45-.65 s (the same speed on
    // screen as the drops outdoors), so a camera that only sees outside through a window still sees it rain (Z3)
    const col = E.dark > .5 ? '#c4d3e8' : '#eef4f8';
    for (let i = 0; i < 16; i++){ const T = .45 + hash(i, 31) * .2, ph = X.t / T + hash(i, 32), k = Math.floor(ph), u = ph - k;
      const f = .06 + .88 * hash(i, 33, k);
      const cl = v => add3(a, add3(mul3(sub(b, a), f), mul3(sub(d, a), Math.max(0, Math.min(1, v)))));
      const t0 = 1.18 - u * 1.36, t1 = t0 - .18; if (t0 <= 0 || t1 >= 1) continue;
      const p0 = P(...cl(t0)), p1 = P(...cl(t1));
      r += `<line x1="${p0[0].toFixed(1)}" y1="${p0[1].toFixed(1)}" x2="${p1[0].toFixed(1)}" y2="${p1[1].toFixed(1)}"/>`; }
    const w = (1.8 * X.px * Math.max(1, X.c.e / 60)).toFixed(2);
    return `<g opacity=".45">${s}</g><g class="pm-rain-glass" stroke="${col}" stroke-width="${w}" stroke-linecap="round" opacity=".7">${r}</g>`; } });
