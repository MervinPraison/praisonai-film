/* praisonai-motion registry (docs/architecture.md §1): every kind, prop, ground, action and camera preset is a
   plugin that registers itself here by name. One file per plugin, found by folder; a film names plugins in YAML.

     PM.define('prop', 'bench', { doc: 'a park bench', params: {...}, build(p, st, ctx) {...} })
     PM.get('prop', 'bench')         -> the def (params merged by PM.params); unknown name: throws, listing known ones
     PM.list('prop')                 -> ['bench', ...] (sorted)
     PM.params(def, given)           -> deep merge of def.params and given (given wins; arrays replaced)

   A name defined twice throws, naming both files, so two plugins can never silently replace each other. */

(function(){
  const TYPES = ['kind', 'prop', 'ground', 'action', 'camera', 'part', 'env', 'backdrop', 'size', 'camfx', 'life', 'look', 'style', 'rule', 'cut', 'standard'];
  const store = Object.fromEntries(TYPES.map(t => [t, new Map()]));

  function here(){                                   // the defining file, from the stack (for error messages)
    const m = (new Error().stack || '').split('\n').map(l => l.match(/((?:file|https?):\/\/[^\s)]+?):\d+:\d+/))
      .filter(Boolean).map(x => x[1]).filter(u => !u.endsWith('/registry.js'));
    return m[0] ? m[0].replace(/^.*\/(src|plugins|films|scenes)\//, '$1/') : 'inline script';
  }

  function isObj(v){ return v && typeof v === 'object' && !Array.isArray(v); }
  function merge(a, b){
    if (!isObj(a) || !isObj(b)) return b === undefined ? a : b;
    const out = Object.assign({}, a);
    for (const [k, v] of Object.entries(b)) out[k] = isObj(v) && isObj(a[k]) ? merge(a[k], v) : v;
    return out;
  }

  const PM = {
    TYPES,
    version: 0,
    define(type, name, def){
      if (!store[type]) throw new Error(`PM.define: unknown type '${type}' (types: ${TYPES.join(', ')})`);
      if (typeof name !== 'string' || !/^[a-z][a-z0-9_]*$/.test(name))
        throw new Error(`PM.define(${type}): name '${name}' must be lower_snake_case`);
      const where = here();
      if (store[type].has(name))
        throw new Error(`PM.define: ${type} '${name}' is defined twice (${store[type].get(name).__file} and ${where})`);
      store[type].set(name, Object.assign({ params: {}, doc: '' }, def, { __name: name, __type: type, __file: where }));
      PM.version++;                                  // what a cache over the registry keys on (PM.film.HAS_FACE)
      return store[type].get(name);
    },
    has(type, name){ return !!store[type] && store[type].has(name); },
    get(type, name){
      const d = store[type] && store[type].get(name);
      if (!d) throw new Error(`no ${type} '${name}' (known: ${PM.list(type).join(', ') || 'none'})`);
      return d;
    },
    list(type){ return [...(store[type] || new Map()).keys()].sort(); },
    params(def, given){ return merge(def.params || {}, given || {}); },
    merge,
    catalog(){                                       // for `bin/film list`: every plugin with its doc and params
      return Object.fromEntries(TYPES.map(t => [t, PM.list(t).map(n => {
        const d = store[t].get(n); return { name: n, doc: d.doc, params: d.params, file: d.__file, state: d.state || null };
      })]));
    },
  };
  window.PM = PM;
})();
