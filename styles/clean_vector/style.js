/* Built-in style pack: clean_vector
   Crisp modern editorial vector aesthetic (no SVG hand-wobble filter, saturated clean 3-band cel shading,
   configurable hairline or lineless outlines, crisp dark-navy shadows). */
(function(){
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
  function boostSat(hex, sat){
    const rgb = hexToRgb(hex);
    if (!rgb) return hex;
    const [r, g, b] = rgb;
    const lum = 0.299 * r + 0.587 * g + 0.114 * b;
    return rgbToHex(lum + (r - lum) * sat, lum + (g - lum) * sat, lum + (b - lum) * sat);
  }

  PM.define('style', 'clean_vector', {
    doc: 'Crisp modern editorial vector style with clean cel-shading and subtle hairlines',
    api_version: 1,
    params: { line_weight: 0.48, saturation: 1.12, shadow_opacity: 0.24 },
    types: { line_weight: 'number', saturation: 'number', shadow_opacity: 'number' },
    material: {
      shade(n, m, inner, sctx){
        const base = inner ? toneI(n, m) : tone(n, m);
        const sat = sctx.params.saturation != null ? sctx.params.saturation : 1.12;
        return sat === 1 ? base : boostSat(base, sat);
      },
    },
    draw: {
      fill(d, c, extra, sctx){
        const sat = sctx.params.saturation != null ? sctx.params.saturation : 1.12;
        const col = (typeof c === 'string' && c.startsWith('#') && sat !== 1) ? boostSat(c, sat) : c;
        return `<path d="${d}" fill="${col}"${extra ? ' ' + extra : ''}/>`;
      },
      face(d, c, meta, sctx){
        return `<path d="${d}" fill="${c}" stroke="${c}" stroke-width="${(0.35 * sctx.inkK).toFixed(3)}" stroke-linejoin="round"/>`;
      },
      ink(d, w, col, meta, sctx){
        if (col) return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"/>`;
        const lw = sctx.params.line_weight != null ? sctx.params.line_weight : 0.48;
        if (lw <= 0) return '';
        return `<path d="${d}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${(w * lw).toFixed(3)}" stroke-linejoin="round" stroke-linecap="round"/>`;
      },
      hullInk(h, effW, w, meta, sctx){
        const lw = sctx.params.line_weight != null ? sctx.params.line_weight : 0.48;
        if (lw <= 0) return '';
        return `<path d="${sp(h)}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${(effW * Math.max(0.55, lw)).toFixed(3)}" stroke-linejoin="round"/>`;
      },
      shadow(pts, z, clip, sctx){
        const op = sctx.params.shadow_opacity != null ? sctx.params.shadow_opacity : 0.24;
        const raw = castShadow(pts, z, clip);
        if (!raw) return '';
        return raw.replaceAll(SHADOW, sctx.style.shadowColor).replace(/opacity="[^"]*"/g, `opacity="${op}"`);
      },
    },
    surface: {
      filterId: null,
      ink: '#1e293b',
      shadow: '#1e293b',
    },
    gate: {
      skin_warmth: 'default',
      face_contrast_min: 1.1,
      bubble_tail: 'default',
      night_room_light: 'default',
    },
  });
})();
