/* env preset: snow. A pale sky, flakes drifting down (never indoors), and lighter tops: outdoors, the lit faces of
   everything (the ground, roofs, the top of a bench, the sunny side of a tree) whiten as if snow lay on them. */
PM.define('env', 'snow', { slot: 'weather', doc: 'snow: pale sky, drifting flakes, white on the tops outdoors', sky_mix: ['#c9d3dc', .5], haze_mix: ['#e4eaee', .5],
  sun: { shadow: .45 }, grade: { sat: .8, tint: [.97, 1, 1.05] }, stars: false, snowy: true, grass: '#e3ebe6',
  particles(E, X){
    const { c, base, hash } = X, e = c.e, n = 180, r0 = e * .011;
    let back = '', front = '';
    for (let i = 0; i < n; i++){
      const T = 3 + hash(i, 1) * 2, ph = X.t / T + hash(i, 2), k = Math.floor(ph), u = ph - k;
      const x = c.c[0] + (hash(i, 3, k) - .5) * 3.4 * e + Math.sin(X.t * 1.3 + i) * e * .025 + E.wind * u * e * .4, y = c.c[1] + (hash(i, 4, k) - .5) * 3.4 * e;
      if (X.covered(x, y)) continue;
      const z = base + (1 - u) * 2.2 * e, a = P(x, y, z), s = `<circle cx="${a[0].toFixed(1)}" cy="${a[1].toFixed(1)}" r="${(r0 * (.7 + hash(i, 5) * .8)).toFixed(2)}"/>`;
      if (X.front([x, y, z])) front += s; else back += s; }
    const g = s => `<g fill="#ffffff" opacity=".9">${s}</g>`;
    return { back: g(back), front: g(front) }; } });
