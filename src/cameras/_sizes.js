/* Named shot sizes (camera lane): any preset that frames one actor takes `size: MCU` (ELS, LS, FS, MLS, MS, MCU, CU,
   ECU, or any size a plugin adds). The sizes are plugins, one file each in src/sizes/ (PM.define('size', name,
   {params: {e, k, frames}})): e = half the framed box in actor heights, k = the height framed at the centre (0 feet,
   1 top of head), frames = the band of the subject that must stay in frame (the edit's in-frame rule reads it).

     PM.film.SIZES            {ELS: {e, k, frames}, ...}   every size, by its name in capitals
     PM.film.size('mcu')      the size (any case); an unknown name throws, listing the known ones
     PM.film.sized(cfg, W, o) the framing options of an actor preset with cfg.size applied (stage.js onActor)

   A size never changes a camera that does not name one: without `size:` every preset frames exactly as before. */
(function(){
  const film = PM.film;
  film.size = name => {
    const n = String(name == null ? '' : name).toLowerCase();
    if (!PM.has('size', n)) throw new Error(`size: no shot size '${name}'${film.closest(n, PM.list('size')).replace(/'(\w+)'/, (m, x) => `'${x.toUpperCase()}'`)} (sizes: ${film.sizeNames().join(', ')})`);
    const p = PM.get('size', n).params;
    return { name: n.toUpperCase(), e: p.e, k: p.k, frames: p.frames.slice(), order: p.order };
  };
  // widest first (each size's own order), then by name
  film.sizeNames = () => PM.list('size').map(n => [n, PM.get('size', n).params.order == null ? 99 : PM.get('size', n).params.order])
    .sort((a, b) => a[1] - b[1] || (a[0] < b[0] ? -1 : 1)).map(x => x[0].toUpperCase());
  Object.defineProperty(film, 'SIZES', { enumerable: true, get: () => Object.fromEntries(film.sizeNames().map(n => [n, film.size(n)])) });
  // an actor preset's framing with a named size: e and the framed height replaced (an explicit distance: still wins in
  // onActor). A preset whose framing moves over time (eOf: a dolly, a crane) handles size: itself
  film.sized = (cfg, W, o) => {
    if (cfg.size == null || o.eOf) return o;
    const s = film.size(cfg.size);
    return Object.assign({}, o, { e: s.e, k: s.k });
  };
  // the band of the subject a camera keeps in frame: its size's, else the preset's own
  film.sizeFrames = (p, def) => p.size != null ? film.size(p.size).frames : (def.frames || [.02, 1.02]);
})();
