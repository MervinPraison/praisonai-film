/* Built-in style pack: realistic
   Physically-inspired 3D studio miniature look:
   - Continuous Blinn-Phong + hemisphere sky/ground bounce + Fresnel rim shading (no 3-band cel steps)
   - Seamless 3D mesh faces (zero anti-aliasing facet seams) with ultra-subtle ambient-occlusion creases
   - Soft Gaussian-feathered cast shadows
   - Deterministic studio key-light bloom, subtle lens vignette, and optical micro-grain on 2D canvas */
(function(){
  function hexToRgb(h){
    if (typeof h !== 'string' || h[0] !== '#') return null;
    const s = h.length === 4 ? h[1]+h[1]+h[2]+h[2]+h[3]+h[3] : h.slice(1, 7);
    if (s.length !== 6) return null;
    const v = parseInt(s, 16);
    return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
  }
  function rgbToHex(r, g, b){
    const c = x => Math.max(0, Math.min(255, Math.round(x))).toString(16).padStart(2, '0');
    return '#' + c(r) + c(g) + c(b);
  }
  function srgbToLin(c){
    const u = c / 255;
    return u <= 0.04045 ? u / 12.92 : Math.pow((u + 0.055) / 1.055, 2.4);
  }
  function linToSrgb(u){
    const c = Math.max(0, Math.min(1, u));
    return (c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055) * 255;
  }

  PM.define('style', 'realistic', {
    doc: 'Physically shaded 3D studio miniature style with smooth Blinn-Phong lighting, soft shadows, and studio optical finish',
    api_version: 1,
    params: { specular: 0.14, rim: 0.12, ao_ink: 0.16, shadow_blur: 2.6, vignette: 0.14, grain: 0.022 },
    types: { specular: 'number', rim: 'number', ao_ink: 'number', shadow_blur: 'number', vignette: 'number', grain: 'number' },

    material: {
      shade(n, m, inner, sctx){
        // In src/engine.js, matOf(hex) stores the published albedo in m.l (m.m and m.d are pre-darkened cel bands).
        // Starting from m.l avoids double-darkening and preserves true Monk skin warmth & chroma.
        const baseHex = (m && (m.l || m.m)) || '#888888';
        const rgb = hexToRgb(baseHex);
        if (!rgb) return inner ? toneI(n, m) : tone(n, m);

        const ar = srgbToLin(rgb[0]), ag = srgbToLin(rgb[1]), ab = srgbToLin(rgb[2]);
        const lightDir = inner ? (sctx.lightIn || LIN) : (sctx.light || L);
        const V = camBasis(sctx.yaw || 0, Math.max(0.5, Math.min(89.5, sctx.pitch || 25))).V;

        const ndotl = dot(n, lightDir);
        const ndotv = Math.max(0, Math.abs(dot(n, V)));

        // Smooth wrapped Lambertian diffuse + hemisphere sky/ground bounce (continuous 3D shading, zero cel banding)
        const wrap = Math.max(0, Math.min(1, (ndotl + 0.45) / 1.45));
        const hemi = 0.5 + 0.5 * (n[2] || 0);
        // Subtle cool daylight sky zenith fill vs warm earth ground bounce
        const ambR = 0.36 + 0.08 * (1 - hemi) + 0.04 * hemi;
        const ambG = 0.36 + 0.06 * (1 - hemi) + 0.06 * hemi;
        const ambB = 0.36 + 0.03 * (1 - hemi) + 0.11 * hemi;

        // Key sunlight calibrated so front-lit skin lands right at published albedo (L/C/h accurate)
        const key = Math.pow(wrap, 1.15) * (inner ? 0.68 : 0.72);
        // Subtle warm subsurface scattering (SSS) glow right across the light-shadow terminator
        const term = Math.max(0, 1 - Math.abs(ndotl * 1.45));
        const sss = term * term * 0.045;
        let lr = ar * (ambR + key * 1.02 + sss * 1.35);
        let lg = ag * (ambG + key * 0.99 + sss * 0.78);
        let lb = ab * (ambB + key * 0.95 + sss * 0.55);

        // Blinn-Phong satin specular highlight (gentle tint preserves chroma on skin & fabrics)
        const specK = sctx.params.specular != null ? sctx.params.specular : 0.11;
        if (specK > 0 && ndotl > 0.1){
          const H = norm([lightDir[0] + V[0], lightDir[1] + V[1], lightDir[2] + V[2]]);
          const ndoth = Math.max(0, dot(n, H));
          const spec = Math.pow(ndoth, 30) * specK * (inner ? 0.65 : 1.0);
          lr += spec * (0.65 + 0.35 * ar);
          lg += spec * (0.63 + 0.37 * ag);
          lb += spec * (0.58 + 0.42 * ab);
        }

        // Studio 3-point Fresnel rim highlight (separates 3D forms cleanly without cartoon outlines)
        const rimK = sctx.params.rim != null ? sctx.params.rim : 0.11;
        if (rimK > 0){
          const fres = Math.pow(1 - ndotv, 2.8) * Math.max(0, ndotl + 0.35) * rimK;
          lr += fres * (0.40 + 0.60 * ar);
          lg += fres * (0.42 + 0.58 * ag);
          lb += fres * (0.48 + 0.52 * ab);
        }

        return rgbToHex(linToSrgb(lr), linToSrgb(lg), linToSrgb(lb));
      },
    },

    draw: {
      face(d, c, meta, sctx){
        // Seamless matching edge stroke eliminates SVG polygon anti-aliasing cracks on smooth 3D meshes
        return `<path d="${d}" fill="${c}" stroke="${c}" stroke-width="0.72" stroke-linejoin="round"/>`;
      },
      fill(d, c, extra, sctx){
        return `<path d="${d}" fill="${c}"${extra ? ' ' + extra : ''}/>`;
      },
      ink(d, w, col, meta, sctx){
        // Keep facial features (eyes, brows, mouth, glasses) & explicit colored accents crisp and expressive
        if (col){
          return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"/>`;
        }
        // Replace cartoon structural ink with ultra-subtle ambient-occlusion contact crease
        const op = sctx.params.ao_ink != null ? sctx.params.ao_ink : 0.16;
        if (op <= 0) return '';
        const sw = +(w * 0.34).toFixed(3);
        return `<path d="${d}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${sw}" stroke-opacity="${op}" stroke-linejoin="round" stroke-linecap="round"/>`;
      },
      hullInk(h, effW, w, meta, sctx){
        const op = sctx.params.ao_ink != null ? sctx.params.ao_ink * 0.85 : 0.14;
        if (op <= 0) return '';
        const sw = +(effW * 0.30).toFixed(3);
        return `<path d="${sp(h)}" fill="none" stroke="${sctx.style.inkColor}" stroke-width="${sw}" stroke-opacity="${op.toFixed(3)}" stroke-linejoin="round"/>`;
      },
      shadow(pts, z, clip, sctx){
        const raw = castShadow(pts, z, clip);
        if (!raw) return '';
        // Soft feathered sunlit ground shadow using pm-real-shadow Gaussian blur filter
        const soft = raw.replaceAll(SHADOW, sctx.style.shadowColor);
        return `<g filter="url(#pm-real-shadow)" opacity="0.72">${soft}</g>`;
      },
    },

    surface: {
      filterId: null,
      ink: '#1e1916',
      shadow: '#1b202e',
      defs(inkK, params){
        const blur = params.shadow_blur != null ? params.shadow_blur : 2.6;
        return `<filter id="pm-real-shadow" x="-35%" y="-35%" width="170%" height="170%"><feGaussianBlur stdDeviation="${blur}"/></filter>`;
      },
    },

    frame: {
      canvas(ctx, canvas, st, params, h){
        // 1. Subtle studio key-light atmospheric bloom from upper-left sun
        const sun = ctx.createRadialGradient(h.VW * 0.16, h.VH * 0.10, 0, h.VW * 0.22, h.VH * 0.18, Math.max(h.VW, h.VH) * 0.65);
        sun.addColorStop(0, 'rgba(255, 246, 228, 0.075)');
        sun.addColorStop(0.55, 'rgba(255, 244, 224, 0.02)');
        sun.addColorStop(1, 'rgba(255, 244, 224, 0)');
        ctx.fillStyle = sun;
        ctx.fillRect(0, 0, h.VW, h.VH);

        // 2. Subtle optical lens vignette for 3D depth framing
        const vig = params.vignette != null ? params.vignette : 0.14;
        if (vig > 0){
          const g = ctx.createRadialGradient(h.VW * 0.5, h.VH * 0.48, Math.min(h.VW, h.VH) * 0.36, h.VW * 0.5, h.VH * 0.5, Math.max(h.VW, h.VH) * 0.74);
          g.addColorStop(0, 'rgba(0,0,0,0)');
          g.addColorStop(1, `rgba(12, 16, 26, ${vig})`);
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, h.VW, h.VH);
        }

        // 3. Deterministic 35mm optical sensor micro-grain (prevents banding, adds photographic realism)
        const gr = params.grain != null ? params.grain : 0.022;
        if (gr > 0){
          const rand = h.rng(101);
          const count = Math.round((h.VW * h.VH) / 2600);
          ctx.fillStyle = `rgba(22, 24, 30, ${gr})`;
          for (let i = 0; i < count; i++){
            ctx.fillRect(rand() * h.VW, rand() * h.VH, 1.4, 1.4);
          }
        }
      },
    },

    gate: {
      skin_warmth: 'default',
      face_contrast_min: 1.1,
      bubble_tail: 'default',
      night_room_light: 'default',
    },
  });
})();
