/* env preset: night. A deep blue night: everything shifts to blue (a hue shift, not only darker), lamps and windows glow,
   stars when the sky is clear. */
PM.define('env', 'night', { slot: 'time', doc: 'night: deep blue, lamps lit, windows glowing, stars', sky: ['#0b1530', '#2c3f6b'], haze: '#34486e',
  far: '#1d2b47', sun: { az: 60, shadow: .3 }, grade: { sat: .55, tint: [.4, .48, .78], lift: [.015, .025, .07] },
  inside: { sat: .92, tint: [.98, .88, .74], lift: [.01, .005, .02] },
  inside_dark: { sat: .65, tint: [.42, .42, .56], lift: [.02, .02, .05] }, lamps: true, glow: 1, stars: true, dark: 1,
  skyDraw(E, X){
    if (!E.stars || X.yh <= X.frame[1]) return '';
    const fr = X.frame, top = fr[1], h = Math.min(X.yh, fr[1] + fr[3]) - top; let s = '';
    for (let i = 0; i < 70; i++){ const x = fr[0] + X.hash(i, 41) * fr[2], y = top + Math.pow(X.hash(i, 42), 1.6) * h * .85, r = (.6 + X.hash(i, 43) * 1.1) * X.px;
      const tw = .55 + .45 * Math.sin(X.t * (1 + X.hash(i, 44) * 2) + i);
      s += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(2)}" fill="#f4f1d8" opacity="${(.35 + .55 * tw).toFixed(2)}"/>`; }
    return s; } });
