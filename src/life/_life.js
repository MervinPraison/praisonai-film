/* praisonai-motion life (docs/architecture.md "Life and looks"): small motions that make a character feel alive, laid
   over what the actions set. One file per motion in src/life/, registered by name:

     PM.define('life', 'blink', {
       doc, params: {...},
       scalar: 'every',                  // `blink: [2, 5]` in YAML means {every: [2, 5]}
       auto(A) -> bool,                  // optional: switch on by itself for this actor (mood: a say with mood_in:)
       prepare(cfg, A) -> state,         // once, after the action is planned (throw: a problem for bin/film check)
       apply(state, pose, t, F),         // every frame, per actor on the board, after every action has set the pose
     })
     A = {id, actor, W, duration, steps (this actor's), raw(t) (the pose with no life), hash(salt, i) -> [0, 1)}

   YAML: `life:` at the top of the film is the default for every cast member, and a cast member's own `life:` is laid over
   it (false: no life for this one). `life: true` = every life plugin with its defaults; `{blink: {every: [2, 5]},
   breathe: .3}` = only those (a plugin set to false is off). With no life anywhere nothing runs and every frame is the
   same as before life existed (tests: test_old_films_draw_the_same_picture_without_life_or_look). A frame stays a pure
   function of t: every random choice is a hash of (actor, index), never Math.random. */
(function(){
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  // a seeded number in [0, 1) from a word and an index (FNV-1a, then mixed): the same (salt, i) gives the same number
  function hash(salt, i){
    let h = 2166136261 >>> 0; const s = String(salt) + '#' + i;
    for (let k = 0; k < s.length; k++){ h ^= s.charCodeAt(k); h = Math.imul(h, 16777619) >>> 0; }
    h ^= h >>> 13; h = Math.imul(h, 0x5bd1e995) >>> 0; h ^= h >>> 15; return (h >>> 0) / 4294967296;
  }
  // one life: value -> {name: given params}; unknown names throw, listing the known ones
  function normal(v){
    if (v == null || v === false) return {};
    if (v === true) return Object.fromEntries(PM.list('life').map(n => [n, {}]));
    if (!isObj(v)) throw new Error(`life: write true, false, or {${PM.list('life').map(n => n + ': ...').join(', ')}}`);
    const out = {};
    for (const [name, val] of Object.entries(v)){
      const def = PM.get('life', name);
      if (val === false) { out[name] = false; continue; }
      out[name] = val === true || val == null ? {} : isObj(val) ? val : def.scalar ? { [def.scalar]: val }
        : (() => { throw new Error(`life ${name}: give true, false or {${Object.keys(def.params).join(', ')}}`); })();
      for (const k of Object.keys(out[name])) if (!(k in (def.params || {})))
        throw new Error(`life ${name}: no setting '${k}' (settings: ${Object.keys(def.params || {}).join(', ') || 'none'})`);
    }
    return out;
  }
  function lifeFor(filmLife, own){
    if (own === false) return {};
    const base = normal(filmLife), mine = normal(own), out = {};
    for (const [n, v] of Object.entries(base)) if (v !== false) out[n] = v;
    for (const [n, v] of Object.entries(mine)){ if (v === false) delete out[n]; else out[n] = PM.merge(out[n] || {}, v); }
    return out;
  }

  PM.life = {
    hash, normal, lifeFor,
    /* called by PM.compile once the action is planned: works out each actor's life and installs W._life, which fold()
       runs after the actions at every t. Nothing is installed when no actor has any life. */
    prepare(W, spec, prob){
      try { normal(spec.life); } catch (e) { prob(['life'], e.message, 'lint'); return; }
      const runs = [];
      for (const a of Object.values(W.actors)){
        let cfg; try { cfg = lifeFor(spec.life, a.spec && a.spec.life); } catch (e) { prob(['cast', a.id, 'life'], `${a.id}: ${e.message}`, 'lint'); continue; }
        const A = { id: a.id, actor: a, W, duration: W.duration || 0, steps: W.steps.filter(s => s.who === a.id), raw: t => W.pose(a.id, t), hash };
        for (const name of PM.list('life')){
          const def = PM.get('life', name), off = a.spec && a.spec.life && isObj(a.spec.life) && a.spec.life[name] === false;
          let given = cfg[name];
          if (given === undefined && !off && def.auto && def.auto(A)) given = {};
          if (given === undefined) continue;
          const c = PM.params(def, given);
          try { runs.push({ id: a.id, def, st: def.prepare ? def.prepare(c, A) : c }); }
          catch (e) { prob(['cast', a.id, 'life'], `${a.id}: life ${name}: ${e.message}`, 'lint'); }
        }
      }
      if (!runs.length) return;
      W._life = (F, t) => { for (const r of runs){ const p = F.poses[r.id]; if (p && !p.off) r.def.apply(r.st, p, t, F); } };
      W._memo.clear();
    },
  };
})();
