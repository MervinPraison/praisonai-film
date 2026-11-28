/* env preset: fog. Colours drawn toward a pale grey and muted, a veil over the whole frame that thickens toward the
   horizon, the backdrop nearly lost in it. */
PM.define('env', 'fog', { slot: 'weather', doc: 'fog: muted colours, a pale veil thickening toward the horizon', sky_mix: ['#c7cdd0', .7], haze_mix: ['#d4d9db', .7],
  sun: { shadow: .25 }, grade: { sat: .6, toward: ['#c9cfd2', .3] }, stars: false, fog: 1,
  overlay(E, X){
    const fr = X.frame, H = window.__HORIZON, yh = H && H.y > fr[1] && H.y < fr[1] + fr[3] ? H.y : null;
    let s = `<rect x="${fr[0].toFixed(1)}" y="${fr[1].toFixed(1)}" width="${fr[2].toFixed(1)}" height="${fr[3].toFixed(1)}" fill="${E.haze}" opacity=".16"/>`;
    if (yh != null){ const a = yh - fr[3] * .1, b = yh + fr[3] * .25;
      s += `<defs><linearGradient id="pm-fog" gradientUnits="userSpaceOnUse" x1="0" y1="${a.toFixed(1)}" x2="0" y2="${b.toFixed(1)}"><stop offset="0" stop-color="${E.haze}" stop-opacity="0"/>`
        + `<stop offset=".4" stop-color="${E.haze}" stop-opacity=".6"/><stop offset="1" stop-color="${E.haze}" stop-opacity="0"/></linearGradient></defs>`
        + `<rect x="${fr[0].toFixed(1)}" y="${a.toFixed(1)}" width="${fr[2].toFixed(1)}" height="${(b - a).toFixed(1)}" fill="url(#pm-fog)"/>`; }
    return s; } });
