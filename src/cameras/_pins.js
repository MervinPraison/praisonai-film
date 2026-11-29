/* Pins (camera lane): the author fixes some shots of an automatic edit and the edit fills the rest.

     edits: {cut: {auto: true, pin: [[6.0, ots], {at: 14, preset: crane, who: rex}, {at: hello, size: CU, who: mira}]}}

   A pin is [time, camera] or {at, ...}: at: is seconds or a step id (the step's start); camera: names one of the
   film's cameras, or preset: (and its settings) makes one; size: alone makes a medium of that size. It lasts dur:
   seconds, or until to:, or (at: a step id) as long as that step, else 2.4 s; a preset with from:/to: (crane, dolly,
   rail) moves over the pin's own span unless they are given. blend: eases into the pin from the shot before.
   A pinned shot keeps its time, subject and camera: the edit never holds or re-films it; the shots on either side still
   keep the line and make no jump cut against it. A pin that breaks a rule is adjusted within the author's intent (the
   same camera turned, raised or pulled in or out: src/cameras/_adjust.js, lane hand); exact: true keeps it as written,
   and the edit's judge lists its faults. A hand edit ([[t, camera], ...]) is a pin per row (src/stage.js).

     PM.film.pins.resolve(W, cams, pin, D, minShot) -> [{t0, t1, cam, who, blend, i}]   (throws with .path = ['pin', i])
     PM.film.pins.place(shots, pins, minShot)       -> shots with the pins in and the rest trimmed round them */
(function(){
  const film = PM.film;
  const err = (i, msg) => Object.assign(new Error(`pin[${i}]: ${msg}`), { path: ['pin', i] });
  function stepAt(W, id, i){
    const s = W.steps.find(x => x.r && x.r.id === id);
    if (!s) throw err(i, `at: '${id}' is no step id (ids: ${W.steps.filter(x => x.r && x.r.id).map(x => x.r.id).join(', ') || 'none: give the step an id:'})`);
    return s;
  }
  function resolve(W, cams, given, D, minShot){
    if (!Array.isArray(given)) throw Object.assign(new Error('pin: give a list of pins: [[seconds, camera], {at: seconds, preset: ...}, ...]'), { path: ['pin'] });
    const out = given.map((g, i) => {
      let at, name = null, o = {};
      if (Array.isArray(g)){ if (g.length !== 2 || typeof g[1] !== 'string') throw err(i, 'write [seconds, camera] or {at: seconds, camera: NAME}'); [at, name] = g; }
      else if (g && typeof g === 'object'){ o = Object.assign({}, g); at = o.at; name = o.camera || null; }
      else throw err(i, 'write [seconds, camera] or {at: seconds, preset: ..., who: ...}');
      let t0, t1 = null, step = null;
      if (typeof at === 'number') t0 = at;
      else if (typeof at === 'string'){ step = stepAt(W, at, i); t0 = step.start; }
      else throw err(i, 'at: give seconds or a step id');
      if (!(t0 >= 0 && t0 < D)) throw err(i, `at: ${t0} s is outside the film (0 to ${D.toFixed(1)} s)`);
      if (o.to != null){ if (typeof o.to !== 'number' || o.to <= t0) throw err(i, `to: give seconds after at: (${t0})`); t1 = o.to; }
      else if (o.dur != null){ if (!(typeof o.dur === 'number' && o.dur > 0)) throw err(i, 'dur: give seconds above 0'); t1 = t0 + o.dur; }
      else t1 = step ? Math.max(step.end, t0 + minShot) : t0 + 2.4;
      t1 = Math.min(t1, D);
      let cam;
      if (name){ cam = cams[name]; if (!cam) throw err(i, `no camera '${name}'${film.closest(name, Object.keys(cams).filter(c => !cams[c].auto))} (cameras: ${Object.keys(cams).filter(c => !cams[c].auto).join(', ') || 'none'})`); }
      else {
        const preset = o.preset || (o.size != null ? 'medium' : null);
        if (!preset) throw err(i, 'give camera: NAME, preset: (and its settings), or size: with who:');
        if (!PM.has('camera', preset)) throw err(i, `no preset '${preset}'${film.closest(preset, PM.list('camera'))} (presets: ${PM.list('camera').join(', ')})`);
        const p = {}; for (const [k, v] of Object.entries(o)) if (!['at', 'to', 'dur', 'blend', 'preset', 'camera', 'exact'].includes(k)) p[k] = v;
        const def = PM.get('camera', preset);
        if ('from' in (def.params || {}) && p.from == null) p.from = t0;      // a move over the pin's own span
        if ('to' in (def.params || {}) && p.to == null) p.to = t1;
        const id = `pin_${i}_${preset}`;
        try { cam = film.makeCamera(W, id, preset, p); } catch (e) { throw err(i, e.message); }
        cam.pin = true; cams[id] = cam;
      }
      if (o.blend != null && !(typeof o.blend === 'number' && o.blend > 0 && o.blend < t1 - t0)) throw err(i, `blend: give seconds above 0 and shorter than the pin (${(t1 - t0).toFixed(2)} s)`);
      // who the pinned shot is of: its actor; an over-the-shoulder shot is of the one looked at, the shoulder its listener
      const ws = [].concat(cam.who || []), ots = cam.preset === 'over_shoulder' && typeof (cam.params || {}).at === 'string' && W.actors[cam.params.at];
      return { i, t0, t1, cam, who: ots ? cam.params.at : ws[0] || null, listener: ots ? ws[0] || null : ws[1] || null, blend: o.blend || null, exact: !!o.exact };
    }).sort((a, b) => a.t0 - b.t0);
    for (let k = 1; k < out.length; k++) if (out[k].t0 < out[k - 1].t1 - 1e-6)
      throw err(out[k].i, `overlaps pin[${out[k - 1].i}] (${out[k - 1].t0.toFixed(2)}-${out[k - 1].t1.toFixed(2)} s): give it a later at: or a shorter dur:`);
    return out;
  }
  // the shots with the pins in: a shot a pin covers is cut short round it; a piece shorter than minShot goes to the shot
  // before (on the left) or lets the next shot start at the pin's end (on the right); the film's last moments after a
  // pin, too short for a shot, stay with the pin
  function place(shots, pins, minShot){
    let out = shots.map(s => Object.assign({}, s));
    for (const p of pins){
      const next = [];
      for (const s of out){
        if (s.pin || s.t1 <= p.t0 + 1e-6 || s.t0 >= p.t1 - 1e-6){ next.push(s); continue; }
        if (s.t0 < p.t0 - 1e-6) next.push(Object.assign({}, s, { t1: p.t0 }));
        if (s.t1 > p.t1 + 1e-6) next.push(Object.assign({}, s, { t0: p.t1, resumed: true }));
      }
      next.push({ t0: p.t0, t1: p.t1, idiom: 'pin', who: p.who, listener: p.listener, beat: null, pin: p });
      next.sort((a, b) => a.t0 - b.t0);
      out = next;
    }
    // short pieces: a piece before a pin joins the shot before it; a piece after a pin lets the next shot start earlier
    for (let i = 0; i < out.length; i++){ const s = out[i];
      if (s.pin || s.t1 - s.t0 >= minShot - 1e-6 || out.length < 2) continue;
      const before = out[i - 1], after = out[i + 1];
      if (after && after.pin && before && !before.pin){ before.t1 = s.t1; out.splice(i--, 1); continue; }
      if (before && before.pin && after && !after.pin){ after.t0 = s.t0; out.splice(i--, 1); continue; }
      if (before && !before.pin){ before.t1 = s.t1; out.splice(i--, 1); continue; }
      if (before && before.pin && !after){ before.t1 = s.t1; before.pin.t1 = s.t1; out.splice(i--, 1); }   // the last moments after a pin stay with it
    }
    return out;
  }
  film.pins = { resolve, place };
})();
