/* env preset: wind. A blustery day: trees and bushes sway (the engine shears them about their trunks for any wind > 0;
   this preset sets wind to .7 unless the film gives wind:), and a few leaves blow across the frame. */
PM.define('env', 'wind', { slot: 'weather', doc: 'wind: trees sway, leaves blow across', wind: .7, sky_mix: ['#a9bccb', .2],
  particles(E, X){
    const { c, base, hash } = X, e = c.e, cols = E.leaves || ['#8cc47a', '#6fae62', '#c9b04a'];
    let front = '';
    for (let i = 0; i < 26; i++){
      const T = 2.2 + hash(i, 1) * 1.5, ph = X.t / T + hash(i, 2), k = Math.floor(ph), u = ph - k;
      const x = c.c[0] + (u - .5) * 3.6 * e, y = c.c[1] + (hash(i, 4, k) - .5) * 3 * e, z = base + e * (.15 + hash(i, 5, k) * .9) + Math.sin(X.t * 3 + i) * e * .05;
      if (X.covered(x, y)) continue;
      const a = P(x, y, z), r = e * .012, ang = (X.t * 220 + i * 47) % 360;
      front += `<ellipse cx="${a[0].toFixed(1)}" cy="${a[1].toFixed(1)}" rx="${r.toFixed(2)}" ry="${(r * .5).toFixed(2)}" transform="rotate(${ang.toFixed(0)} ${a[0].toFixed(1)} ${a[1].toFixed(1)})" fill="${cols[i % cols.length]}" stroke="#2a2420" stroke-width="${(.6 * X.px).toFixed(2)}"/>`; }
    return { front: `<g opacity=".95">${front}</g>` }; } });
