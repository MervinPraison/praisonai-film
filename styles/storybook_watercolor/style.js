/* Built-in style pack: storybook_watercolor
   Warm picture-book gouache/watercolor washes, sepia colored-pencil ink, organic edge bleed filter,
   and deterministic cold-press paper grain + warm vignette on the 2D canvas overlay. */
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
  function mixHex(a, b, t){
    const A = hexToRgb(a), B = hexToRgb(b);
    if (!A || !B) return a;
    return rgbToHex(A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, A[2] + (B[2] - A[2]) * t);
  }

  PM.define('style', 'storybook_watercolor', {
    doc: 'Warm picture-book watercolor & sepia pencil style with cold-press paper texture',
    api_version: 1,
    params: { warmth: 0.22, grain: 0.14, vignette: 0.24 },
    types: { warmth: 'number', grain: 'number', vignette: 'number' },
    material: {
      shade(n, m, inner, sctx){
        const base = inner ? toneI(n, m) : tone(n, m);
        const w = sctx.params.warmth != null ? sctx.params.warmth : 0.14;
        const lit = dot(n, L);
        // Lit faces get a warm sunlit cream wash; shaded faces pull slightly toward warm plum-sepia
        return lit > 0.25 ? mixHex(base, '#fff4dc', w * 0.85) : mixHex(base, '#6e4e5c', w * 0.55);
      },
    },
    draw: {
      fill(d, c, extra, sctx){
        const w = sctx.params.warmth != null ? sctx.params.warmth : 0.14;
        const col = (typeof c === 'string' && c.startsWith('#')) ? mixHex(c, '#fff2d8', w * 0.45) : c;
        return `<path d="${d}" fill="${col}"${extra ? ' ' + extra : ''}/>`;
      },
      ink(d, w, col, meta, sctx){
        const c = col || sctx.style.inkColor;
        const sw = col ? w : +(w * 0.88).toFixed(3);
        return `<path d="${d}" fill="none" stroke="${c}" stroke-width="${sw}" stroke-opacity="${col ? 1 : 0.86}" stroke-linejoin="round" stroke-linecap="round"/>`;
      },
      hullInk(h, effW, w, meta, sctx){
        return `<path d="${sp(h)}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${(effW * 0.92).toFixed(3)}" stroke-opacity="0.9" stroke-linejoin="round"/>`;
      },
      shadow(pts, z, clip, sctx){
        const raw = castShadow(pts, z, clip);
        if (!raw) return '';
        return raw.replaceAll(SHADOW, sctx.style.shadowColor);
      },
    },
    surface: {
      filterId: 'wc-wash',
      ink: '#4a3525',
      shadow: '#6e5c78',
      defs(inkK){
        const sc = Math.max(0.25, +(1.35 * inkK).toFixed(3));
        return `<filter id="wc-wash" x="-4%" y="-4%" width="108%" height="108%">` +
          `<feTurbulence type="fractalNoise" baseFrequency="0.032" numOctaves="3" seed="7" result="n"/>` +
          `<feDisplacementMap in="SourceGraphic" in2="n" scale="${sc}" xChannelSelector="R" yChannelSelector="G"/>` +
          `</filter>`;
      },
    },
    frame: {
      canvas(ctx, canvas, st, params, h){
        const grain = params.grain != null ? params.grain : 0.08;
        const vig = params.vignette != null ? params.vignette : 0.16;
        // Soft warm watercolor edge vignette (deterministic, pure function of VW/VH)
        if (vig > 0){
          const g = ctx.createRadialGradient(h.VW * 0.5, h.VH * 0.48, Math.min(h.VW, h.VH) * 0.34, h.VW * 0.5, h.VH * 0.5, Math.max(h.VW, h.VH) * 0.72);
          g.addColorStop(0, 'rgba(255, 246, 224, 0)');
          g.addColorStop(1, `rgba(110, 74, 42, ${vig.toFixed(3)})`);
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, h.VW, h.VH);
        }
        // Subtle deterministic cold-press paper fibers (fixed seed so texture stays anchored to paper, never boils)
        if (grain > 0){
          const rand = PM.canvas.mulberry32(4219);
          const count = Math.round((h.VW * h.VH) / 1400);
          ctx.fillStyle = `rgba(92, 62, 34, ${(grain * 0.55).toFixed(3)})`;
          for (let i = 0; i < count; i++){
            const x = rand() * h.VW, y = rand() * h.VH, rw = 1 + rand() * 2.4, rh = 0.8 + rand() * 1.4;
            ctx.fillRect(x, y, rw, rh);
          }
        }
      },
    },
    gate: {
      skin_warmth: 'warn',
      face_contrast_min: 1.1,
      bubble_tail: 'default',
      night_room_light: 'default',
    },
  });
})();
