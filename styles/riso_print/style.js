/* Built-in style pack: riso_print
   Bold 3-ink Risograph screen-print aesthetic: maps colors cleanly into a curated fluorescent coral, teal,
   mustard-gold, and deep-navy ink set on warm newsprint with deterministic halftone dot texture on the canvas overlay. */
(function(){
  const PAL = [
    [250, 243, 230, '#faf3e6'], // newsprint cream
    [247, 214, 174, '#f7d6ae'], // warm peach light
    [244, 185, 66,  '#f4b942'], // riso sunflower mustard
    [255, 118, 108, '#ff766c'], // riso fluorescent coral light
    [232, 74,  79,  '#e84a4f'], // riso coral mid
    [164, 48,  63,  '#a4303f'], // riso crimson dark
    [138, 206, 198, '#8acec6'], // riso mint-teal light
    [32,  148, 148, '#209494'], // riso teal mid
    [21,  94,  112, '#155e70'], // riso deep teal
    [88,  116, 168, '#5874a8'], // riso cornflower
    [34,  54,  94,  '#22365e'], // riso indigo navy
    [27,  42,  74,  '#1b2a4a'], // riso registration ink
  ];

  function hexToRgb(h){
    if (typeof h !== 'string') return null;
    const s = h.replace('#', '');
    if (s.length !== 6) return null;
    return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16)];
  }
  function rgbToHex(r, g, b){
    const c = v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0');
    return '#' + c(r) + c(g) + c(b);
  }
  const cache = new Map();
  function risoMap(hex, blend){
    const key = hex + '|' + blend;
    if (cache.has(key)) return cache.get(key);
    const rgb = hexToRgb(hex);
    if (!rgb) return hex;
    const [r, g, b] = rgb;
    let best = PAL[0], bd = 1e12;
    for (const p of PAL){
      // Perceptually weighted RGB distance
      const dr = r - p[0], dg = g - p[1], db = b - p[2];
      const d = 2 * dr * dr + 4 * dg * dg + 3 * db * db;
      if (d < bd){ bd = d; best = p; }
    }
    const out = blend >= 0.99 ? best[3]
      : rgbToHex(r + (best[0] - r) * blend, g + (best[1] - g) * blend, b + (best[2] - b) * blend);
    cache.set(key, out);
    return out;
  }

  PM.define('style', 'riso_print', {
    doc: 'Tactile 3-ink Risograph print style with limited inks, halftone screen, and navy registration lines',
    api_version: 1,
    params: { ink_blend: 0.78, halftone: 0.08, registration_shift: 1.2 },
    types: { ink_blend: 'number', halftone: 'number', registration_shift: 'number' },
    material: {
      shade(n, m, inner, sctx){
        const base = inner ? toneI(n, m) : tone(n, m);
        return risoMap(base, sctx.params.ink_blend != null ? sctx.params.ink_blend : 0.78);
      },
    },
    draw: {
      fill(d, c, extra, sctx){
        const col = (typeof c === 'string' && c.startsWith('#'))
          ? risoMap(c, sctx.params.ink_blend != null ? sctx.params.ink_blend : 0.78)
          : c;
        return `<path d="${d}" fill="${col}"${extra ? ' ' + extra : ''}/>`;
      },
      ink(d, w, col, meta, sctx){
        const c = col || sctx.style.inkColor;
        return `<path d="${d}" fill="none" stroke="${c}" stroke-width="${(w * 1.08).toFixed(3)}" stroke-linejoin="round" stroke-linecap="round"/>`;
      },
      hullInk(h, effW, w, meta, sctx){
        return `<path d="${sp(h)}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${(effW * 1.12).toFixed(3)}" stroke-linejoin="round"/>`;
      },
      shadow(pts, z, clip, sctx){
        const raw = castShadow(pts, z, clip);
        if (!raw) return '';
        return raw.replaceAll(SHADOW, sctx.style.shadowColor);
      },
    },
    surface: {
      filterId: 'riso-ink',
      ink: '#1b2a4a',
      shadow: '#155e70',
      defs(inkK){
        const sc = Math.max(0.2, +(0.85 * inkK).toFixed(3));
        return `<filter id="riso-ink" x="-3%" y="-3%" width="106%" height="106%">` +
          `<feTurbulence type="fractalNoise" baseFrequency="0.06" numOctaves="2" seed="11" result="n"/>` +
          `<feDisplacementMap in="SourceGraphic" in2="n" scale="${sc}" xChannelSelector="R" yChannelSelector="G"/>` +
          `</filter>`;
      },
    },
    frame: {
      svg(svg, st, params, info){
        if (info && info.paperProbe) return svg;
        // Replace default blue sky gradient & horizon haze with warm newsprint cream so the print aesthetic fills the sheet
        return svg
          .replace(/<rect([^>]*)fill="url\(#pm-sky\)"([^>]*)\/>/g, '<rect$1fill="#f3e9d8"$2/>')
          .replace(/<rect([^>]*)fill="url\(#pm-haze\)"([^>]*)\/>/g, '');
      },
      canvas(ctx, canvas, st, params, h){
        const ht = params.halftone != null ? params.halftone : 0.08;
        if (ht <= 0) return;
        // Subtle deterministic 45-degree Risograph halftone dot screen + newsprint speckles
        const step = Math.max(8, Math.round(h.VW / 160));
        ctx.fillStyle = `rgba(27, 42, 74, ${(ht * 0.55).toFixed(3)})`;
        for (let y = 0; y < h.VH; y += step){
          const off = ((y / step) % 2) * (step * 0.5);
          for (let x = off; x < h.VW; x += step){
            ctx.fillRect(x, y, 1.4, 1.4);
          }
        }
        const rand = PM.canvas.mulberry32(9001);
        ctx.fillStyle = `rgba(232, 74, 79, ${(ht * 0.35).toFixed(3)})`;
        const specks = Math.round((h.VW * h.VH) / 6000);
        for (let i = 0; i < specks; i++){
          ctx.fillRect(rand() * h.VW, rand() * h.VH, 1.8, 1.8);
        }
      },
    },
    gate: {
      skin_warmth: 'skip',
      face_contrast_min: 1.1,
      bubble_tail: 'default',
      night_room_light: 'warn',
    },
  });
})();
