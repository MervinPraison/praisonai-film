/* praisonai-motion optional deterministic 2D canvas post-stage (src/canvas.js).
   Styles may define `frame.canvas(ctx2d, canvas, st, params, helpers)` (sync or async) to composite deterministic
   2D textures, halftone screens, watercolor washes, or rasterized pixel passes over `#fig` (or replace it when
   `frame.canvasMode === 'replace'`).

   Contract:
   - Never runs (and never creates `<canvas>`) unless the active style defines `frame.canvas`.
   - Always hidden and bypassed during `window.__IDBUF`, `window.__PAPER_PROBE`, and `window.__SOLO`.
   - If `frame.canvas` returns a Promise, `window.__seekReady` holds it so `film_chromium.screenshot` awaits it cleanly. */
(function(){
  function mulberry32(seed){
    let a = (seed >>> 0) || 1;
    return function(){
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function rasterizeSvg(figEl, VW, VH){
    return new Promise((resolve, reject) => {
      if (!figEl){ resolve(null); return; }
      const clone = figEl.cloneNode(true);
      clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
      clone.setAttribute('width', String(VW));
      clone.setAttribute('height', String(VH));
      const xml = new XMLSerializer().serializeToString(clone);
      const url = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml);
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = e => reject(new Error('canvas rasterizeSvg failed'));
      img.src = url;
    });
  }

  function ensureCanvas(VW, VH){
    let el = document.getElementById('pm-canvas');
    if (!el){
      el = document.createElement('canvas');
      el.id = 'pm-canvas';
      el.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:3;display:block;';
      document.body.appendChild(el);
    }
    if (el.width !== VW) el.width = VW;
    if (el.height !== VH) el.height = VH;
    return el;
  }

  function hide(){
    const el = document.getElementById('pm-canvas');
    if (el) el.style.display = 'none';
    const fig = document.getElementById('fig');
    if (fig && fig.style.opacity === '0') fig.style.opacity = '';
    window.__seekReady = null;
  }

  function run(styleObj, st, VW, VH){
    if (!styleObj || !styleObj.frame || typeof styleObj.frame.canvas !== 'function'){
      hide();
      return;
    }
    if (window.__IDBUF || window.__PAPER_PROBE || window.__SOLO){
      hide();
      return;
    }
    const canvas = ensureCanvas(VW, VH);
    canvas.style.display = 'block';
    const fig = document.getElementById('fig');
    const replace = styleObj.frame.canvasMode === 'replace';
    if (fig) fig.style.opacity = replace ? '0' : '';

    const ctx = canvas.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    ctx.clearRect(0, 0, VW, VH);

    const frameSeed = Math.round(((st && st.t) || 0) * 1000) * 2654435761;
    const helpers = {
      svg: fig,
      VW,
      VH,
      rng: (salt = 0) => mulberry32((frameSeed ^ (salt >>> 0)) >>> 0),
      rasterizeSvg: () => rasterizeSvg(fig, VW, VH),
    };

    const res = styleObj.frame.canvas(ctx, canvas, st, styleObj.params, helpers);
    if (res && typeof res.then === 'function'){
      const p = Promise.resolve(res).then(
        () => { if (window.__seekReady === p) window.__seekReady = null; },
        err => {
          const d = document.documentElement.dataset;
          d.errors = (d.errors || '') + ' canvas: ' + (err && err.message ? err.message : String(err)) + ';';
          if (window.__seekReady === p) window.__seekReady = null;
          throw err;
        }
      );
      window.__seekReady = p;
    } else {
      window.__seekReady = null;
    }
  }

  PM.canvas = { run, hide, ensure: ensureCanvas, mulberry32 };
})();
