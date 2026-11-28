/* praisonai-motion film: turn a praisonai-motion scene into a time-seekable film with several cameras.

   mountFilm({
     title, card,                 // card: text shown as a title pill for the first ~2 s (or null)
     duration, size, center,      // seconds; the world's bounding box for mountFigure
     story: (t, film) => st,      // the world's state at time t (pure: no camera inside, except via film.camYaw)
     scene: (st) => svg,          // draws st; st.hide is a Set of part ids the current camera hides
     follow: t => [x,y,z],        // the point 'follow' cameras frame
     cameras: { main: [keys], wide: {keys, hide:[...]}, ... },
     edits: { film: [[0,'main']], cut: [[0,'wide'], [2.2,'main'], ...] },   // [start time, camera] lists
     light: { az: 105, world: true },   // world: the sun stays put when the camera turns (see camera.js)
     inkRef: 720,                 // ink weight: INK_K = viewBox width / inkRef (same weight on screen in close-ups)
     after: (st, vb, camName, t) => {},  // optional: runs after each frame is drawn (overlays: speech bubbles, captions)
   })
   A camera may also be {at: t => ({yaw, pitch, c, e}), hide: [ids] | (t => [ids])} (presets compiled by stage.js).

   Seek contract (as auto-video `motion scene render` expects): window.__seek(name, t) draws time t and returns the
   duration. name = an edit ('film', 'cut', ...) or 'cam:<camera>' for one camera's coverage of the whole film.
   window.__LIGHT = 'viewer' | 'world' overrides cfg.light.world (for comparisons). */

const FILM_CSS = `html,body{margin:0;padding:0!important;overflow:hidden;background:#f2efe7}
  html[data-paper-probe="1"],html[data-paper-probe="1"] body,html[data-paper-probe="1"] .stage,html[data-paper-probe="1"] #fig{background:#ff00ff!important;background-image:none!important}
  body > header, .controls, .made-with, #readout, .actions, .stats, .idea, .toast{display:none!important}
  .stage{position:fixed!important;inset:0;max-width:none!important;width:100vw!important;height:100vh}
  #fig{position:absolute;inset:0;width:100vw!important;height:100vh!important;max-width:none!important;margin:0!important;cursor:default}
  #card{position:fixed;left:72px;top:60px;z-index:5;font:800 30px/1.2 "PM Mono",ui-monospace,Menlo,monospace;letter-spacing:.06em;color:#231e16;
    background:#fff4d6;border:3px solid #231e16;border-radius:999px;padding:12px 30px;box-shadow:5px 5px 0 #231e16;opacity:0}
  #pm-wm{position:fixed;right:2.2%;bottom:2.4%;z-index:6;pointer-events:none;user-select:none;
    font:700 clamp(11px,2.1vmin,24px)/1 "PM Sans",sans-serif;letter-spacing:.04em;
    color:rgba(255,255,255,.58);text-shadow:0 1px 4px rgba(15,20,28,.48),0 0 2px rgba(15,20,28,.32);background:transparent}
  html[data-paper-probe="1"] #pm-wm,html.pmidbuf #pm-wm{display:none!important}`;

function mountFilm(cfg){
  const VW = cfg.VW || 1920, VH = cfg.VH || 1080, light = Object.assign({ az: 105, world: true }, cfg.light || {});
  const edits = cfg.edits || { film: [[0, Object.keys(cfg.cameras)[0]]] };
  const film = {
    cfg, edits,
    camAt: (name, t) => { const cam = cfg.cameras[name]; return !Array.isArray(cam) && cam.at ? cam.at(t) : camAtKeys(camKeys(cam), t, cfg.follow); },
    camYaw: (name, t) => film.camAt(name, t).yaw,
    shotAt: (edit, t) => { let cam = edit[0][1]; for (const [t0, c] of edit) if (t >= t0) cam = c; return cam; },
  };
  const css = document.createElement('style'); css.textContent = FILM_CSS; document.head.appendChild(css);
  let styleObj = cfg.style || null;
  const applyStyleCss = sObj => {
    let sc = document.getElementById('pm-style-css');
    const txt = sObj ? sObj.css() : '';
    if (txt){
      if (!sc){ sc = document.createElement('style'); sc.id = 'pm-style-css'; document.head.appendChild(sc); }
      sc.textContent = txt;
    } else if (sc){
      sc.textContent = '';
    }
    const cssMap = window.__STYLE_CSS_MAP;
    if (cssMap){
      let pc = document.getElementById('pm-pack-css');
      const sName = sObj ? sObj.name : 'studio_ink';
      const pTxt = cssMap[sName] || '';
      if (!pc){ pc = document.createElement('style'); pc.id = 'pm-pack-css'; document.head.appendChild(pc); }
      pc.textContent = pTxt;
    }
  };
  applyStyleCss(styleObj);
  let started = false, lastClip = null, lastT = 0;
  const ui = mountFigure({ fig: '00', title: cfg.title, size: cfg.size, center: cfg.center, palette: 'cobalt', credit: false,
    turn: 'full', state: {}, buttons: [], scene: st => cfg.scene(started ? st : Object.assign(cfg.story(0, film), { hide: new Set() })) });
  started = true;
  const card = document.createElement('div'); card.id = 'card'; card.textContent = cfg.card || ''; document.body.appendChild(card);
  const wmText = cfg.watermark === false ? '' : (typeof cfg.watermark === 'string' ? cfg.watermark : 'PraisonAI Film');
  const wm = document.createElement('div'); wm.id = 'pm-wm'; wm.textContent = wmText;
  if (!wmText) wm.style.display = 'none';
  document.body.appendChild(wm);
  window.__seek = (name, t) => {
    lastClip = name; lastT = t;
    let camName;
    if (edits[name]) camName = film.shotAt(edits[name], t);
    else if (name.startsWith('cam:') && cfg.cameras[name.slice(4)]) camName = name.slice(4);
    else throw new Error(`film: no edit or camera ${name} (edits: ${Object.keys(edits).join(', ')}; cameras: ${Object.keys(cfg.cameras).map(c => 'cam:' + c).join(', ')})`);
    const cam = cfg.cameras[camName], c = film.camAt(camName, t);
    setView(c.yaw, c.pitch);
    const useWorld = window.__LIGHT ? window.__LIGHT === 'world' : light.world;
    if (useWorld) worldLight(light.az); else setLight(light.az);
    const vb = frameBox(c.c, c.e * ((window.__IDBUF && window.__IDBUF.zoom) || 1), VW, VH), roll = c.roll || 0, fx = roll && window.PM && PM.film && PM.film.rollScale;   // roll: src/camfx/roll.js
    INK_K = vb[2] / (fx ? PM.film.rollScale(roll, VW, VH) : 1) / (cfg.inkRef || 720);
    window.__ROLL = fx ? roll : 0;
    document.getElementById('fdefs').innerHTML = styleObj ? styleObj.surfaceDefs(INK_K) : filterFor(INK_K);
    document.getElementById('fig').setAttribute('viewBox', vb.map(v => v.toFixed(2)).join(' '));
    for (const k of Object.keys(ui.st)) if (k !== 'pal' && k !== 'az') delete ui.st[k];
    const hide = Array.isArray(cam) ? [] : typeof cam.hide === 'function' ? cam.hide(t) : (cam.hide || []);
    Object.assign(ui.st, cfg.story(t, film), { hide: new Set(hide), shot: camName });
    if (window.__PAPER_PROBE) document.documentElement.dataset.paperProbe = '1';
    else delete document.documentElement.dataset.paperProbe;
    if (styleObj) styleObj.activate(); else if (window.PM && PM.draw) PM.draw._active = null;
    ui.render();
    const art = document.getElementById('art');
    if (styleObj){
      const fa = styleObj.filterAttr();
      if (fa) art.setAttribute('filter', fa); else art.removeAttribute('filter');
    } else if (typeof window !== 'undefined' && window.__IDBUF){
      art.removeAttribute('filter');
    } else {
      art.setAttribute('filter', 'url(#hand)');
    }
    if (fx) art.setAttribute('transform', PM.film.rollTransform(roll, vb, VW, VH)); else if (art.hasAttribute('transform')) art.removeAttribute('transform');
    if (cfg.after) cfg.after(ui.st, vb, camName, t);
    if (window.PM && PM.canvas) PM.canvas.run(styleObj, ui.st, VW, VH);
    card.style.opacity = (cfg.card ? (ui.st.card || 0) : 0).toFixed(3);
    wm.style.display = (wmText && !(window.__PAPER_PROBE || window.__IDBUF || window.__SOLO || window.__SOLOPROP)) ? '' : 'none';
    return cfg.duration;
  };
  /* Dynamic runtime style switching: swaps active Visual Style Pack (all 7 slots + CSS + canvas) instantaneously. */
  window.__setStyle = specOrName => {
    const errs = [];
    const next = PM.styleOf ? PM.styleOf(specOrName, (_p, m) => errs.push(m)) : null;
    if (errs.length) throw new Error(errs.join('; '));
    if (styleObj) styleObj.deactivate();
    styleObj = next;
    cfg.style = styleObj;
    if (window.__COMPILED && window.__COMPILED.world) window.__COMPILED.world._style = styleObj;
    applyStyleCss(styleObj);
    if (lastClip != null) window.__seek(lastClip, lastT);
    return styleObj ? styleObj.name : 'studio_ink';
  };
  window.__clips = Object.fromEntries([...Object.keys(edits).map(e => [e, cfg.duration]), ...Object.keys(cfg.cameras).map(c => ['cam:' + c, cfg.duration])]);
  window.__film = film;
  const q = new URLSearchParams(location.search);
  if (q.get('light')) window.__LIGHT = q.get('light');
  window.__seek(q.get('clip') || Object.keys(edits)[0], +(q.get('t') || 0));
  return film;
}
