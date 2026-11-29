/* Built-in style pack: blueprint_ink
   Architectural cyanotype technical blueprint: Prussian-blue tonal ramp, crisp chalk-white drafting ink,
   technical grid & corner registration marks on the deterministic 2D canvas overlay. */
(function(){
  const RAMP = [
    [13,  38,  68],  // deep Prussian shadow
    [22,  62,  104], // mid-dark blueprint
    [35,  90,  144], // mid cyanotype
    [56,  126, 186], // light drafting blue
    [102, 168, 220], // bright highlight blue
    [168, 214, 245], // pale cyan highlight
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
  function cyanotype(hex){
    if (cache.has(hex)) return cache.get(hex);
    const rgb = hexToRgb(hex);
    if (!rgb) return hex;
    const lum = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255;
    // Compress luminance into mid-dark Prussian range so chalk-white ink lines & facial features pop (> 2.0 contrast)
    const u = Math.max(0, Math.min(1, lum * 0.85));
    const idx = u * (RAMP.length - 1);
    const i0 = Math.floor(idx), i1 = Math.min(RAMP.length - 1, i0 + 1), t = idx - i0;
    const a = RAMP[i0], b = RAMP[i1];
    const out = rgbToHex(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t);
    cache.set(hex, out);
    return out;
  }

  PM.define('style', 'blueprint_ink', {
    doc: 'Architectural cyanotype blueprint style with Prussian-blue fills, crisp white drafting lines, and grid',
    api_version: 1,
    params: { grid: true, line_scale: 0.95 },
    types: { grid: 'boolean', line_scale: 'number' },
    material: {
      shade(n, m, inner){
        const base = inner ? toneI(n, m) : tone(n, m);
        return cyanotype(base);
      },
    },
    draw: {
      fill(d, c, extra){
        // Keep bright white/ink eye dots & explicit light accents bright; map mid/dark scene fills to cyanotype ramp
        const col = (typeof c === 'string' && c.startsWith('#') && c.toLowerCase() !== '#eaf7ff' && c.toLowerCase() !== '#ffffff')
          ? cyanotype(c) : c;
        return `<path d="${d}" fill="${col}"${extra ? ' ' + extra : ''}/>`;
      },
      ink(d, w, col, meta, sctx){
        const ls = sctx.params.line_scale != null ? sctx.params.line_scale : 0.95;
        const c = col || sctx.style.inkColor;
        return `<path d="${d}" fill="none" stroke="${c}" stroke-width="${(w * ls).toFixed(3)}" stroke-linejoin="round" stroke-linecap="round"/>`;
      },
      hullInk(h, effW, w, meta, sctx){
        const ls = sctx.params.line_scale != null ? sctx.params.line_scale : 0.95;
        return `<path d="${sp(h)}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${(effW * ls * 1.1).toFixed(3)}" stroke-linejoin="round"/>`;
      },
      shadow(pts, z, clip, sctx){
        const raw = castShadow(pts, z, clip);
        if (!raw) return '';
        return raw.replaceAll(SHADOW, sctx.style.shadowColor);
      },
    },
    surface: {
      filterId: null,
      ink: '#eaf7ff',
      shadow: '#07182c',
    },
    frame: {
      svg(svg, st, params, info){
        if (info && info.paperProbe) return svg;
        return svg
          .replace(/<rect([^>]*)fill="url\(#pm-sky\)"([^>]*)\/>/g, '<rect$1fill="#0d2744"$2/>')
          .replace(/<rect([^>]*)fill="url\(#pm-haze\)"([^>]*)\/>/g, '');
      },
      canvas(ctx, canvas, st, params, h){
        if (!params.grid) return;
        // Subtle technical drafting grid + registration frame border
        const minor = Math.max(24, Math.round(h.VW / 48));
        const major = minor * 4;
        ctx.strokeStyle = 'rgba(155, 212, 255, 0.08)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        for (let x = minor; x < h.VW; x += minor){ ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, h.VH); }
        for (let y = minor; y < h.VH; y += minor){ ctx.moveTo(0, y + 0.5); ctx.lineTo(h.VW, y + 0.5); }
        ctx.stroke();

        ctx.strokeStyle = 'rgba(155, 212, 255, 0.16)';
        ctx.beginPath();
        for (let x = major; x < h.VW; x += major){ ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, h.VH); }
        for (let y = major; y < h.VH; y += major){ ctx.moveTo(0, y + 0.5); ctx.lineTo(h.VW, y + 0.5); }
        ctx.stroke();

        // Subtle technical sheet frame inset
        const m = Math.max(12, Math.round(h.VW * 0.012));
        ctx.strokeStyle = 'rgba(218, 240, 255, 0.28)';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(m + 0.5, m + 0.5, h.VW - 2 * m, h.VH - 2 * m);
      },
    },
    gate: {
      skin_warmth: 'skip',
      face_contrast_min: 1.1,
      bubble_tail: 'default',
      night_room_light: 'skip',
    },
  });
})();
