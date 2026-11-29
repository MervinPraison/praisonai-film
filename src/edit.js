/* praisonai-motion automatic edit (docs/architecture.md §2.6): a film cut from its own action, by scene type
   (the idioms of the Virtual Cinematographer, He, Cohen and Salesin, SIGGRAPH 1996):
     establish     the film opens on the whole set (master)
     conversation  two actors and lines between them: a two-shot first, then over the listener's shoulder on whoever speaks
     moving        one actor walks, runs, enters, leaves, drives: follow or tracking (long walks get both)
     arriving      a walk ends and something is done there: wide on the arrival, then medium
     using         an object is used (open, close, take, put, give, set, reach): close-up on the hands and the thing
     gesture       wave, point, nod, look, turn, jump, sit, stand: medium, low or eye level
   No jump cuts: each cut changes the angle by 30 degrees or the shot size by 1.8 times.
   Rules: the frame is full (the opening shows the set across 40% of the width or more; any other shot shows its
   subject 25% of the frame tall or more, or is all set, and is at most 25% blank paper); shots at least min_shot seconds (1.6); consecutive angles at least `angle` degrees apart (30); the camera stays
   on one side of the line of action (between the two actors of a scene, else the way the subject travels) unless
   cross_line: true; equal choices are shuffled from seed: (so two films differ, and one film repeats exactly).
   The film's own cameras are used when one fits (its preset and subject); otherwise a camera is made from the presets.
   PM.autoEdit(W, cams, opts) -> {edit: [[t, camera], ...], explain: [{t0, t1, idiom, camera, why, rejected}]}. */

(function(){
  // which actions make which idiom and shot sizes, and which presets compose thirds, are the plugins' own data (docs/gaps.md
  // M11): an action's `edit: {idiom: moving|using|skip, shots: [sizes for a gesture], cut_on: true}` (src/actions/*.js),
  // a camera preset's `thirds: true` (src/cameras/*.js); a new action or preset needs no edit here
  const actEdit = d => (d != null && PM.has('action', d) && PM.get('action', d).edit) || {};
  const idiomOf = d => actEdit(d).idiom;
  const isMove = d => idiomOf(d) === 'moving', isUse = d => idiomOf(d) === 'using', isSkip = d => idiomOf(d) === 'skip';
  const cutsOn = d => !!actEdit(d).cut_on;                         // cut on action (camera lane): the movements a cut may land inside
  const thirds = p => PM.has('camera', p) && !!PM.get('camera', p).thirds;   // conversation thirds (camera lane): the shots composed
  // the least-bad pick's weight of a reason: library/edit/weights.yaml (first match wins; else the rule's own `weight`)
  const reasonWeights = () => { const w = ((window.__LIBRARY || {}).edit || {}).weights;
    if (!w || !Array.isArray(w.reasons)) throw new Error('library/edit/weights.yaml (reasons: [...]) is missing: the least-bad pick weighs reasons by it');
    return w.reasons.map(r => ({ test: r.starts != null ? (x => x.startsWith(r.starts)) : (re => x => re.test(x))(new RegExp(r.match)), weight: r.weight })); };
  const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  const rng = seed => { let a = hash(seed); return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
  const shuffle = (xs, r) => { xs = xs.slice(); for (let i = xs.length - 1; i > 0; i--){ const j = Math.floor(r() * (i + 1)); [xs[i], xs[j]] = [xs[j], xs[i]]; } return xs; };

  function viewVec(c){ return camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V; }
  function angleBetween(a, b){ const u = viewVec(a), v = viewVec(b); return Math.acos(clamp(u[0]*v[0] + u[1]*v[1] + u[2]*v[2], -1, 1)) / PM.film.DEG; }
  // run f with the projection set to camera c, then put the page's view back
  function withView(c, fn){ const y = YAW, p = PITCH; setView(c.yaw, c.pitch); try { return fn(); } finally { setView(y, p); } }

  // the edit's rules in the order they judge a shot: by `order` (the core rules, 100-500), then the rest by name
  const ruleOrder = (type = 'rule') => PM.list(type).map((n, i) => [PM.get(type, n), i])
    .sort((a, b) => ((a[0].order != null ? a[0].order : 1e9) - (b[0].order != null ? b[0].order : 1e9)) || a[1] - b[1]).map(x => x[0]);
  // where boot time goes (docs/gaps.md P-B4): FILM_PROFILE=1 (bin/film sets window.__FILM_PROFILE) adds each stage's,
  // rule's and measure's milliseconds and calls to window.__PROF; off, nothing is timed
  const PROF = () => window.__FILM_PROFILE ? (window.__PROF = window.__PROF || {}) : null;
  const tick = (P, k, t0) => { const r = P[k] || (P[k] = { ms: 0, n: 0 }); r.ms += performance.now() - t0; r.n++; };
  PM.profTick = tick; PM.prof = PROF;
  const timed = (P, k, f) => function(){ const t0 = performance.now(); try { return f.apply(this, arguments); } finally { tick(P, k, t0); } };
  // the props of W at time t, as the edit judges them: each time built once (the rules ask for the same times again and again)
  // A prop's build is a function of its state and ctx: one whose build never reads ctx.t nor ctx.view (seen by getters
  // the set's inst.build puts on ctx when asked by ctx.__probe; a copy of ctx counts as a read) is built once per state,
  // not once per time (park-day: 550 times x every prop, 11 of 23 s of boot; docs/gaps.md P-B4). A build that reads
  // either, a prop moved or placed by an action, and a prop whose build cannot be asked are built per time as before.
  const builtFor = (W, perTime = false) => { const built = new Map(), byState = new Map(), timed = new Set();
    const stateKey = (F, id) => JSON.stringify([!!F.taken[id], F.states[id] === undefined ? null : F.states[id]]);
    return t => { const k = t.toFixed(3); if (built.has(k)) return built.get(k);
      const PF = PROF(), t0 = PF && performance.now();
      const F = W.at(t); if (PF) tick(PF, 'measure: builtAt miss: W.at', t0); const t1 = PF && performance.now(); const view = { yaw: YAW, pitch: PITCH }, ctx = { base: W.base, view, t }, out = [];
      for (const inst of Object.values(W.props)){ let b;
        if (timed.has(inst.id) || perTime || !(inst.build && inst.build.probes) || F.moved[inst.id] || F.place[inst.id]){ try { b = PM.film.placedBuild(W, F, inst, ctx); } catch (e) { continue; } }   // as the frame draws it: not while in a hand, at its new place once put down
        else { const sk = stateKey(F, inst.id); let m = byState.get(inst.id); if (!m) byState.set(inst.id, m = new Map());
          if (m.has(sk)) b = m.get(sk);
          else { let reads = false; const c2 = { base: W.base, view, t, __probe: () => { reads = true; } };
            let err = false; try { b = PM.film.placedBuild(W, F, inst, c2); } catch (e) { err = true; }
            if (reads) timed.add(inst.id); else m.set(sk, err ? undefined : b);
            if (err) continue; }
          if (b === undefined) continue; }
        if (b) out.push({ inst, parts: b.parts || [] }); }
      if (PF) tick(PF, 'measure: builtAt miss: prop builds', t1);
      built.set(k, out); return out; }; };
  PM.autoEdit = function(W, cams, opts = {}){
    const PF = PROF(), T0 = PF && performance.now();
    try { return autoEdit(W, cams, opts, PF); } finally { if (PF) tick(PF, 'edit: PM.autoEdit (whole)', T0); } };
  function autoEdit(W, cams, opts, PF){
    if (PM.film.withStyle) opts = PM.film.withStyle(opts);           // style: NAME (camera lane, src/cameras/_styles.js, library/directors)
    const o = Object.assign({ seed: 1, cross_line: false, min_shot: 1.6, establish: 2.4, angle: 30, reestablish: 0, max_hold: 0, variety: false }, opts);
    const RW = reasonWeights();
    const r = rng(o.seed), VW = window.innerWidth || 1920, VH = window.innerHeight || 1080, D = W.duration;
    const bgOnly = PM.film.backgroundOnly ? PM.film.backgroundOnly(W) : new Set();
    const castIds = Object.keys(W.actors).filter(id => !bgOnly.has(id)), on = (id, t) => W.actors[id] && !W.pose(id, t).off;
    const skip = s => isSkip(s.r.do) || !!(s.def && s.def.background);                    // background steps (a crowd's wander) are never beats
    const main = new Set(W.steps.filter(s => s.who && !skip(s)).map(s => s.who));     // a dog that only follows is no partner in a scene

    // 1. beats: every step an actor does, in time order
    const beats = W.steps.filter(s => s.who && W.actors[s.who] && !skip(s) && s.end > s.start)
      .map(s => ({ t0: s.start, t1: Math.min(D, s.end), who: s.who, do: s.r.do, s, other: W.actors[s.params.to] ? s.params.to : null,
                   label: s.label })).filter(b => b.t0 < D - .2);

    // 2. shots by idiom
    const shots = [{ t0: 0, idiom: 'establish', who: null, beat: null }];
    const add = (t0, idiom, who, beat, extra = {}) => {
      const last = shots[shots.length - 1];
      const talk = ['conversation', 'speaker'].includes(idiom) || (beat && beat.do === 'say');
      // no cut away from someone in the middle of their line: anything else starting then waits for the line to end
      if (!talk && last.beat && last.beat.do === 'say' && last.beat.t1 > t0 + .05){ t0 = last.beat.t1; if (beat && t0 >= beat.t1 - .3) return; }
      if (t0 - last.t0 < o.min_shot){                 // too soon for a cut: a line takes the shot over (cut to the speaker), a gesture gives way, anything else keeps the screen
        if (talk && last.idiom === 'establish'){ shots.push(Object.assign({ t0: Math.max(t0, last.t0 + o.min_shot), idiom, who, beat }, extra)); return; }
        if (talk || (last.idiom === 'gesture' && idiom !== 'gesture')){ for (const k of Object.keys(extra)) last[k] = extra[k]; Object.assign(last, { idiom, who, beat }); }
        return; }
      shots.push(Object.assign({ t0, idiom, who, beat }, extra));
    };
    let talkPair = null, tightStreak = 0;
    // each beat asks for its shots; they are cut in time order (a long walk asks for shots seconds ahead of its start,
    // and a beat starting before those, Pip flying in or Leo pointing, was dropped as "too soon": docs/gaps.md E11)
    const reqs = [], ask = (t0, idiom, who, beat, extra = {}) => { if (beat && beat.t1 <= o.establish + .3) return;   // a beat over inside the opening (a walk, a take): the opening filmed it (E14)
      reqs.push({ t0: Math.max(t0, o.establish), idiom, who, beat, extra, n: reqs.length }); };   // nothing cuts into the opening
    beats.forEach((b, i) => {
      const t0 = Math.max(b.t0, i === 0 ? o.establish : 0), next = beats.find(x => x.t0 >= b.t1 - .05 && x.who === b.who);
      if (b.do === 'say'){
        const near = b.other || castIds.find(id => id !== b.who && main.has(id) && on(id, b.t0) && Math.hypot(W.pose(id, b.t0).x - W.pose(b.who, b.t0).x, W.pose(id, b.t0).y - W.pose(b.who, b.t0).y) < 4 * W.actors[b.who].H);
        if (near){ const key = [b.who, near].sort().join('|');
          if (talkPair !== key){ ask(t0, 'conversation', b.who, b, { pair: [b.who, near].sort((x, y) => castIds.indexOf(x) - castIds.indexOf(y)) }); talkPair = key; tightStreak = 0; }
          else if (o.reestablish && tightStreak >= o.reestablish){ ask(t0, 'conversation', b.who, b, { pair: [b.who, near].sort((x, y) => castIds.indexOf(x) - castIds.indexOf(y)), reestablish: true }); tightStreak = 0; }
          else { ask(t0, 'speaker', b.who, b, { listener: near }); tightStreak++; }
          return; }
        talkPair = null;
        if (o.reestablish && tightStreak >= o.reestablish){ ask(t0, 'gesture', b.who, b, { prefer: ['wide', 'medium'], reestablish: true }); tightStreak = 0; return; }
        tightStreak++; ask(t0, 'gesture', b.who, b, { prefer: ['closeup', 'medium'] }); return;
      }
      talkPair = null; tightStreak = 0;
      // an action that walks there first (sit walks round to the chair): the walk is one shot, sitting down another
      const pa = W.pose(b.who, b.t0), pb2 = W.pose(b.who, b.t1), pm = W.pose(b.who, (t0 + b.t1) / 2);
      const turnsRound = Math.abs(Math.atan2(Math.sin(pb2.h - pm.h), Math.cos(pb2.h - pm.h))) > Math.PI / 2;   // walks one way, sits facing the other
      if (!isMove(b.do) && b.t1 - t0 >= 2 * o.min_shot && (Math.hypot(pb2.x - pa.x, pb2.y - pa.y) > W.actors[b.who].H * .4 || turnsRound)){
        ask(t0, 'moving', b.who, b); ask(b.t1 - 1.7, 'arrived', b.who, b, { noLine: true }); return; }   // arrived: the walk's line is over
      if (isMove(b.do)){
        const len = b.t1 - t0, arrive = next && !isMove(next.do) && next.t0 - b.t1 < .8 && len > 2 * o.min_shot + .5;
        ask(t0, 'moving', b.who, b);
        if (len > 6.5) ask(t0 + (len - (arrive ? 1.7 : 0)) / 2, 'moving', b.who, b, { second: true });
        if (arrive) ask(b.t1 - 1.7, 'arriving', b.who, b, { arrival: next });
        return;
      }
      if (reqs.some(x => x.idiom === 'arriving' && x.extra.arrival === b)){ ask(t0, 'arrived', b.who, b); return; }
      if (isUse(b.do)){ let on = b.s.params.what || b.s.params.to || null;
        if (on && !W.actors[on]){ try { W.point(on, b.t0); } catch (e) { on = String(on).split('.')[0]; } }   // kettle.power is a state, not a place: frame the kettle
        ask(t0, 'using', b.who, b, { on }); return; }
      ask(t0, 'gesture', b.who, b, { prefer: actEdit(b.do).shots || ['medium'] });
    });
    reqs.sort((x, y) => x.t0 - y.t0 || x.n - y.n).forEach(x => add(x.t0, x.idiom, x.who, x.beat, x.extra));
    // the film ends on a person: the last shot holds whoever has the final line or action, never a pet cut off by the edge
    { const person = id => id && W.actors[id] && PM.film.HAS_FACE.includes(W.actors[id].ch.kind), last = shots[shots.length - 1];
      const pb = [...beats].reverse().find(b => person(b.who));
      if (shots.length > 1 && !person(last.who) && pb){ for (const k of ['pair', 'listener', 'on', 'second', 'arrival']) delete last[k];
        Object.assign(last, { idiom: 'gesture', who: pb.who, beat: pb, prefer: ['medium', 'wide'], ending: true }); } }
    shots.forEach((s, i) => { s.t1 = i + 1 < shots.length ? shots[i + 1].t0 : D; });
    const isTalk = x => ['conversation', 'speaker'].includes(x.idiom) || (x.beat && x.beat.do === 'say');
    for (let i = shots.length - 1; i > 0; i--) if (shots[i].t1 - shots[i].t0 < o.min_shot + 1e-3){   // (the cut times are written to the millisecond: keep the margin)
      if (isTalk(shots[i]) && i > 1 && !isTalk(shots[i - 1])){ shots[i].t0 = shots[i - 1].t0; shots.splice(i - 1, 1); }   // a short line keeps its shot: the shot before gives way
      else { shots[i - 1].t1 = shots[i].t1; shots.splice(i, 1); } }
    // cut on action (camera lane): a cut into a sit, open, jump or give lands cut_on_action seconds into the movement, so
    // the movement starts in one shot and carries on in the next; neither shot gets shorter than min_shot
    if (o.cut_on_action != null && !(typeof o.cut_on_action === 'number' && o.cut_on_action >= 0 && o.cut_on_action <= 2))
      throw new Error(`cut_on_action: give seconds between 0 and 2 (0.3), not ${JSON.stringify(o.cut_on_action)}`);
    if (o.cut_on_action) for (let i = 1; i < shots.length; i++){ const s = shots[i], b = s.beat;
      if (!b || !cutsOn(b.do) || s.t0 < b.t0 - .05 || s.t0 >= b.t1) continue;
      const nt = Math.min(s.t0 + o.cut_on_action, s.t1 - o.min_shot, b.t1 - .1);
      if (nt > s.t0 + 1e-3){ s.onAction = { by: +(nt - s.t0).toFixed(3), from: s.t0 }; s.t0 = nt; shots[i - 1].t1 = nt; } }
    // pins (camera lane, src/cameras/_pins.js): the author's shots go in as they are, the edit fills round them
    const pins = o.pin != null ? PM.film.pins.resolve(W, cams, o.pin, D, o.min_shot) : [];
    if (pins.length){ shots.splice(0, shots.length, ...PM.film.pins.place(shots, pins, o.min_shot));
      shots.forEach((s, i) => { s.nextPin = shots[i + 1] && shots[i + 1].pin ? shots[i + 1].pin : null; }); }

    // 3. candidate cameras for each idiom: the film's own first, then made from presets (variants shuffled by seed)
    let made = 0, TH = null, IDIOM = null; const madeCams = [];   // madeCams: [name, preset, params] in the order made (the edit cache replays them)                            // TH: this shot's pair, left then right on screen (edit option thirds: true)
    const own = (preset, test) => Object.values(cams).filter(c => !c.auto && c.preset === preset && test(c));
    const make = (preset, params, tag) => {
      if (o._style){ const [p2, tg] = PM.film.styleCam(o, IDIOM, preset, params); params = p2; tag += tg; }
      if (TH && thirds(preset) && params.screen == null && !params.on){ const k = TH.indexOf(preset === 'over_shoulder' ? params.at : [].concat(params.who)[0]);
        if (k >= 0){ params = Object.assign({}, params, { screen: [k === 0 ? -.33 : .33, 0] }); tag += '_th'; } }
      const name = `auto_${preset}_${tag}`.replace(/[^a-z0-9_]/gi, '_');
      if (cams[name]) return cams[name];
      const t0 = PF && performance.now();
      try { const c = PM.film.makeCamera(W, name, preset, params); c.auto = true; cams[name] = c; made++; madeCams.push([name, preset, params]); return c; } catch (e) { return null; }
      finally { if (PF) tick(PF, 'edit: makeCamera', t0); }
    };
    const sameWho = (c, who) => [].concat(c.who || [])[0] === who;
    // a level two-shot from the side both faces turn to (E16: in demo-cams, demo-life 12.6 s, demo-street, street-corner and
    // demo-chars no camera across the pair's line showed both faces, because one of them does not face the other): the
    // yaw where the smaller of the two face shares, at the shot's start, middle and end, is largest (a pair face to face:
    // side-on, in profile), and 12 degrees either side, at eye height (pitch 6) and at the two-shot's own (14); none when
    // even the best yaw shows a back (share under 0.05)
    // a face the pair rules judge: a person's, or an animal's with a face (dog, cat, bird: PM.film.ANIMAL_FACE; lane stg,
    // tea-time 14.5 s: the two-shot "Nearly ready." showed the cat from behind)
    const faced = k => PM.film.HAS_FACE.includes(k) || PM.film.ANIMAL_FACE.includes(k);
    // an animal on the move is let off as a walker is (tea-time 22.44 s: the cat crossing to the fridge under Nana's line;
    // judged, the pair's camera chased it, 39 degrees a second: least bad 1 -> 2, measured)
    const moving = (id, t) => { if (!PM.film.ANIMAL_FACE.includes(W.actors[id].ch.kind)) return false; const v = W.vel(id, t); return Math.hypot(v[0], v[1]) >= .15 * W.actors[id].H || (W.pose(id, t).alt || 0) > 1; };
    function bothFaces(s, a, b, opts = {}){
      const ids = [a, b].filter(id => W.actors[id] && faced(W.actors[id].ch.kind)); if (ids.length < 2) return [];
      // the speaker's face must read (SPEAK, through the whole line), the listener's at least side-on (LISTEN): each share's
      // margin over its own floor, the smallest over the shot's times
      const sp = s.who && ids.includes(s.who) ? s.who : null, ts = [s.t0 + .25, (s.t0 + s.t1) / 2, s.t1 - .25, ...(s.beat && s.beat.do === 'say' ? [s.beat.t0 + .55, s.beat.t1 - .1].filter(t => t > s.t0 && t < s.t1) : [])];
      const dirs = ts.flatMap(t => ids.filter(id => !W.pose(id, t).off && !moving(id, t)).map(id => [PM.film.faceDir(W, id, t), id === sp ? SPEAK / Math.cos(16 * PM.film.DEG) + .03 : LISTEN + .05]));
      if (!dirs.length) return [];
      const worst = y => Math.min(...dirs.map(([d, fl]) => Math.cos(y * PM.film.DEG - d) - fl));
      let best = 0; for (let y = 0; y < 360; y += 2) if (worst(y) > worst(best)) best = y;
      if (worst(best) < 0) return [];
      const ys = [best, best + 8, best - 8].filter(y => worst(y) >= 0).map(y => ((y % 360) + 360) % 360);
      if (opts.yaws) return ys;
      return ys.flatMap(y => [make('two_shot', { who: [a, b], yaw: y, pitch: 6 }, `${a}_${b}_both${y}_level`), make('two_shot', { who: [a, b], yaw: y }, `${a}_${b}_both${y}`)]).filter(Boolean); }
    function candidates(s){
      const w = s.who, out = [];
      const HIGH = 36;                                  // the same shots from higher up: the board fills more of the frame (less paper)
      // inward: stand beyond the actor and look back across the board (the board behind them, not the paper)
      const awayYaw = () => { const q = W.pose(w, (s.t0 + s.t1) / 2); return Math.round(Math.atan2(q.y - W.center[1], q.x - W.center[0]) / PM.film.DEG); };
      const turns = (preset, base) => { const ts = [...shuffle([base, -base, base + 35, -(base + 35)], r), ...shuffle([base + 70, -(base + 70)], r)];
        const hi = !['low', 'eye_level'].includes(preset), away = awayYaw();
        return [...ts.map(tn => make(preset, { who: w, turn: tn }, `${w}_${tn}`)), ...(hi ? ts.map(tn => make(preset, { who: w, turn: tn, pitch: HIGH }, `${w}_${tn}_high`)) : []),
                ...shuffle([away, away + 35, away - 35], r).flatMap(y => [make(preset, { who: w, yaw: y }, `${w}_in${y}`), ...(hi ? [make(preset, { who: w, yaw: y, pitch: HIGH }, `${w}_in${y}_high`)] : [])])]; };
      const presetsFor = list => list.flatMap(p => [...own(p, c => sameWho(c, w)), ...variants(p)]);
      function variants(p){
        if (p === 'closeup') return s.on ? shuffle([75, -75, 110, -110], r).flatMap(tn => [make('closeup', { who: w, on: s.on, turn: tn }, `${w}_on_${s.on}_${tn}`), make('closeup', { who: w, on: s.on, turn: tn, pitch: HIGH }, `${w}_on_${s.on}_${tn}_high`)]) : turns('closeup', 25);
        if (p === 'over_shoulder' && s.on) return shuffle([1, -1], r).flatMap(sd => [make('over_shoulder', { who: w, at: s.on, side: sd }, `${w}_${s.on}_${sd}`), make('over_shoulder', { who: w, at: s.on, side: sd, pitch: HIGH }, `${w}_${s.on}_${sd}_high`)]);
        if (p === 'medium') return turns('medium', 35);
        if (p === 'low') return turns('low', 70);
        if (p === 'eye_level') return turns('eye_level', 55);
        if (p === 'follow') return turns('follow', 50);
        if (p === 'tracking') return shuffle([1, -1], r).flatMap(sd => [0, 25, -25, 45, -45].flatMap(tn => [make('tracking', { who: w, side: sd, turn: tn }, `${w}_${sd}_${tn}`), make('tracking', { who: w, side: sd, turn: tn, pitch: HIGH }, `${w}_${sd}_${tn}_high`)]));
        if (p === 'wide') return shuffle([35, 125, 215, 305], r).map(y => make('wide', { who: w, yaw: y }, `${w}_${y}`));
        return [];
      }
      if (s.idiom === 'establish') return [...own('master', () => true), ...shuffle([30, 120, 210, 300], r).map(y => make('master', { yaw: y }, y)),
        ...shuffle([15, 60, 150, 240, 330], r).map(y => make('master', { yaw: y }, y)),
        ...shuffle([30, 120, 210, 300], r).map(y => make('master', { yaw: y, pitch: 38 }, `${y}_high`))];
      if (s.idiom === 'conversation'){ const [a, b] = s.pair;
        const wideReest = s.reestablish ? [
          ...shuffle([35, 125, 215, 305], r).map(y => make('wide', { who: w, yaw: y, include: [a, b] }, `${a}_${b}_reest_w${y}`)),
          ...bothFaces(s, a, b).map(c => { const e0 = c.at((s.t0 + s.t1) / 2).e; return make('two_shot', Object.assign({}, c.params, { distance: +(e0 * 1.3).toFixed(1) }), `${c.name}_reest`.replace(/^auto_[a-z_]+?_/, '')); }),
          ...own('wide', () => true),
        ].filter(Boolean) : [];
        return [...wideReest, ...own('two_shot', c => [].concat(c.who).sort().join() === [a, b].sort().join()), ...bothFaces(s, a, b), ...shuffle([1, -1], r).flatMap(sd => [0, 25, -25].flatMap(tn => [make('two_shot', { who: [a, b], side: sd, turn: tn }, `${a}_${b}_${sd}_${tn}`), make('two_shot', { who: [a, b], side: sd, turn: tn, pitch: HIGH }, `${a}_${b}_${sd}_${tn}_high`)])),
                ...(() => { const tm = (s.t0 + s.t1) / 2, p1 = W.pose(a, tm), p2 = W.pose(b, tm);      // inward, from beyond the pair
                  const away = Math.round(Math.atan2((p1.y + p2.y) / 2 - W.center[1], (p1.x + p2.x) / 2 - W.center[0]) / PM.film.DEG);
                  return [away, away + 35, away - 35].flatMap(y => [make('two_shot', { who: [a, b], yaw: y }, `${a}_${b}_in${y}`), make('two_shot', { who: [a, b], yaw: y, pitch: HIGH }, `${a}_${b}_in${y}_high`)]); })(),
                // two people too far apart for a two-shot: open on the speaker, over the listener's shoulder, or on them alone
                ...(() => { const sp = s.who, li = sp === a ? b : a; return shuffle([1, -1], r).flatMap(sd => [make('over_shoulder', { who: li, at: sp, side: sd }, `${li}_${sp}_${sd}_0`), make('over_shoulder', { who: li, at: sp, side: sd, pitch: HIGH }, `${li}_${sp}_${sd}_0_high`)]); })(),
                ...presetsFor(['medium', 'closeup'])]; }
      if (s.idiom === 'speaker'){ const l = s.listener;
        const extra = o.variety ? presetsFor(shuffle(['medium', 'eye_level', 'low'], r)) : [];
        return [...own('over_shoulder', c => sameWho(c, l) && c.params.at === w), ...shuffle([1, -1], r).flatMap(sd => [0, 15].flatMap(tn => [make('over_shoulder', { who: l, at: w, side: sd, turn: tn * sd }, `${l}_${w}_${sd}_${tn}`), make('over_shoulder', { who: l, at: w, side: sd, turn: tn * sd, pitch: HIGH }, `${l}_${w}_${sd}_${tn}_high`)])),
                ...presetsFor(['closeup']), ...extra]; }
      if (s.idiom === 'moving') return presetsFor((s.second ? shuffle(['tracking', 'low'], r).concat(['follow']) : shuffle(['follow', 'tracking'], r).concat(['low'])).concat(['wide']));
      if (s.idiom === 'arriving') return presetsFor(['wide', 'follow']);
      if (s.idiom === 'arrived') return presetsFor(['medium', 'eye_level', 'closeup']);
      if (s.idiom === 'using') return presetsFor(['closeup', 'over_shoulder', 'medium']);
      return presetsFor([...shuffle(s.prefer.slice(0, 2), r), ...s.prefer.slice(2), 'medium', 'eye_level']);
    }

    // 4. the rules a camera must pass for a shot
    // every prop's parts at time t, built once per time (the checks below ask for the same times again and again)
    const builtAt = PF ? timed(PF, 'measure: builtAt (prop builds)', builtFor(W)) : builtFor(W);
    PM.autoEdit.builtAt = builtAt;                       // the props as the edit judges them (the tests compare them with the frame)
    const partsAt = t => { const out = [];
      for (const { inst, parts } of builtAt(t)){ if (inst.cutaway) continue; for (const p of parts) if (p.box && !p.flat) out.push({ id: inst.id, box: p.box }); }
      return out; };
    // the steam puffs drawn at t (their own small boxes), against each person's or animal's body on screen: the body as a
    // few points along its middle (head to feet, tail to nose) with its half width round them; -> the actor, or null
    function steamOnBody(cam, ts){
      for (const t of ts){ const puffs = builtAt(t).flatMap(({ inst, parts }) => parts.filter(p => p.box && /steam\d*$/.test(p.id || '')).map(p => Object.assign({ at: inst.at }, p)));
        if (!puffs.length) continue;
        const hit = withView(cam.at(t), () => { const o = P(0, 0, 0), u = (Math.hypot(...sub2(P(1, 0, 0), o)) + Math.hypot(...sub2(P(0, 1, 0), o)) + Math.hypot(...sub2(P(0, 0, 1), o))) / 3;
          const pf = puffs.map(p => { const m = [0, 1, 2].map(k => (p.box[0][k] + p.box[1][k]) / 2); return { q: P(...m), r: (p.box[1][0] - p.box[0][0]) / 2 * u }; });
          for (const id of Object.keys(W.actors)){ if (!on(id, t)) continue; const q = W.pose(id, t), e = PM.film.extent(W, id), H = W.actors[id].H, c = Math.cos(q.h), sn = Math.sin(q.h);
            if (puffs.some(p => p.at && Math.hypot(q.x - p.at[0], q.y - p.at[1]) < H * .6)) continue;   // the one at the kettle: steam past their arm is what it looks like
            const along = [-e.B * .6, 0, e.F * .6], r = e.W * .8 * u, z0 = W.base + (q.alt || 0);
            for (const a of along) for (const k of [.2, .5, .8]){ const b = P(q.x + a * c, q.y + a * sn, z0 + H * k);
              if (pf.some(f => Math.hypot(f.q[0] - b[0], f.q[1] - b[1]) < f.r + r)) return id; } }
          return null; });
        if (hit) return hit; }
      return null; }
    const sub2 = (a, b) => [a[0] - b[0], a[1] - b[1]];
    function subjectsOf(s, t){ const ids = s.pair || (s.listener ? [s.who, s.listener] : s.who ? [s.who] : []); return ids.filter(id => on(id, t)); }
    function shows(cam, ids, t){
      const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), mx = vb[2] * .03, my = vb[3] * .03;
        return ids.every(id => cam.frames.every(k => { const q = P(...W.pos(id, t, k)); return q[0] > vb[0] + mx && q[0] < vb[0] + vb[2] - mx && q[1] > vb[1] + my && q[1] < vb[1] + vb[3] - my; })); });
    }
    // how full the frame is: the set's board across the width, the subject (feet to head) up the height (0..1)
    function fillOf(cam, ids, t){
      const c = cam.at(t), [x0, y0, x1, y1] = W.bounds;
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH);
        const xs = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([x, y]) => P(x, y, W.base)[0]);
        const set = Math.max(0, Math.min(Math.max(...xs), vb[0] + vb[2]) - Math.max(Math.min(...xs), vb[0])) / vb[2];
        let subj = 0; for (const id of ids){ const a = P(...W.pos(id, t, .02)), b = P(...W.pos(id, t, 1.0)); subj = Math.max(subj, Math.abs(a[1] - b[1]) / vb[3]); }
        return { set, subj }; });
    }
    const FILL = { establish: .4, subject: .25, full: .9, paper: .25 };
    const FACE_MIN = o.face_min || .075;                // a speaker's face (chin to brow) at least 7.5% of the frame height: at 5.8% a line played on a wide (review of f13feda, gap 3; was 5%)
    // how much of the frame is blank paper: a 16 x 9 grid of screen points, each covered when its line of sight meets the
    // board's top or a prop that is drawn (not behind the camera, not a cutaway wall turned to it)
    function paperOf(cam, t){
      if (W.world !== false) return 0;                   // the world round the set fills every frame (stage.js); bin/film measures the pixels
      const c = cam.at(t);
      return withView(c, () => {
        const vb = frameBox(c.c, c.e, VW, VH), V = viewVec(c), near = dot(V, c.c) + 2.5 * c.e + 12, boxes = [];
        for (const { inst, parts } of builtAt(t)){
          for (const q of parts){ if (!q.box || q.flat || dot(V, boxMid(q.box)) > near) continue;
            if ((inst.cutaway || q.cutaway) && q.normal && (q.normal[0] * V[0] + q.normal[1] * V[1]) / (Math.hypot(V[0], V[1]) || 1) > .2) continue;
            boxes.push(q.box); } }
        const o = P(0, 0, W.base), ex = sub(P(1, 0, W.base), o), ey = sub(P(0, 1, W.base), o), det = ex[0] * ey[1] - ex[1] * ey[0];
        const [x0, y0, x1, y1] = W.bounds; let paper = 0, n = 0;
        for (let i = 0; i < 16; i++) for (let j = 0; j < 9; j++){
          const sx = vb[0] + vb[2] * (i + .5) / 16, sy = vb[1] + vb[3] * (j + .5) / 9; n++;
          if (Math.abs(det) < 1e-9){ paper++; continue; }
          const dx = sx - o[0], dy = sy - o[1], gx = (dx * ey[1] - dy * ey[0]) / det, gy = (ex[0] * dy - ex[1] * dx) / det, G = [gx, gy, W.base];
          if (gx >= x0 && gx <= x1 && gy >= y0 && gy <= y1) continue;                    // the board
          const hit = boxes.some(([lo, hi]) => { let a0 = -1e9, a1 = 1e9;
            for (let k = 0; k < 3; k++){ if (Math.abs(V[k]) < 1e-9){ if (G[k] < lo[k] || G[k] > hi[k]) return false; continue; }
              let a = (lo[k] - G[k]) / V[k], z = (hi[k] - G[k]) / V[k]; if (a > z) [a, z] = [z, a]; a0 = Math.max(a0, a); a1 = Math.min(a1, z); if (a0 > a1) return false; }
            return true; });
          if (!hit) paper++;
        }
        return paper / n; });
    }
    function blocked(cam, ids, t){             // a solid (not cutaway) prop between the camera and a subject's head
      const c = cam.at(t), V = viewVec(c), hit = [];
      for (const id of ids) for (const k0 of [.85, .45]){ const s = W.pos(id, t, k0), hip = W.pos(id, t, .3);   // the head AND the waist must be seen
        const within = (q, [lo, hi]) => [0, 1, 2].every(k => q[k] > lo[k] && q[k] < hi[k]);
        const sat = (W.pose(id, t).sit || 0) > .5, chest = W.pos(id, t, .7)[2], H = W.actors[id].H, me = W.pose(id, t);
        for (const p of partsAt(t)){ if (within(s, p.box) || within(hip, p.box) || within(W.pos(id, t, .85), p.box)) continue;   // what they sit in or stand under is not in the way
          if (k0 < .5 && sat && p.box[1][2] < chest && Math.hypot(Math.max(p.box[0][0] - me.x, 0, me.x - p.box[1][0]), Math.max(p.box[0][1] - me.y, 0, me.y - p.box[1][1])) < .5 * H) continue;   // the table they sit at hides their lap, not them (P45)
          const [lo, hi] = p.box; let a0 = 0, a1 = 1e4, ok = true;
          for (let k = 0; k < 3 && ok; k++){ if (Math.abs(V[k]) < 1e-9){ if (s[k] < lo[k] || s[k] > hi[k]) ok = false; continue; }
            let a = (lo[k] - s[k]) / V[k], z = (hi[k] - s[k]) / V[k]; if (a > z) [a, z] = [z, a]; a0 = Math.max(a0, a); a1 = Math.min(a1, z); if (a0 > a1) ok = false; }
          if (ok && a1 > 1) hit.push(p.id); } }
      return [...new Set(hit)];
    }
    // another actor between the subject's head and the camera (a child behind a grown-up's shoulder)
    function hiddenBy(cam, who, t){
      const c = cam.at(t), V = viewVec(c), h = W.pos(who, t, .85), vxy = V[0] * V[0] + V[1] * V[1];
      if (vxy < 1e-6) return null;
      for (const [id, a] of Object.entries(W.actors)){ if (id === who) continue; const q = W.pose(id, t); if (q.off) continue;
        const lam = ((q.x - h[0]) * V[0] + (q.y - h[1]) * V[1]) / vxy; if (lam < 2) continue;
        const d = Math.hypot(h[0] + lam * V[0] - q.x, h[1] + lam * V[1] - q.y), z = h[2] + lam * V[2];
        if (d < a.H * .2 && z < W.pos(id, t, 1.05)[2]) return id; }
      return null; }
    // someone whose body is in the frame but whose head is cut off by its top edge
    function headCut(cam, t){
      const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH);
        for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || q.fade < .5) continue;
          const feet = P(...W.pos(id, t, .05)), top = P(...W.pos(id, t, 1.02)), mid = P(...W.pos(id, t, .5));
          const inX = mid[0] > vb[0] && mid[0] < vb[0] + vb[2], bodyIn = mid[1] > vb[1] && mid[1] < vb[1] + vb[3];
          if (inX && bodyIn && top[1] < vb[1] && feet[1] > vb[1]) return id; }
        return null; });
    }
    function legCut(cam, t, skip = []){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), bot = vb[1] + vb[3];
        for (const id of castIds){ if (skip.includes(id) || !PM.film.HAS_FACE.includes(W.actors[id].ch.kind)) continue; const q = W.pose(id, t);
          if (q.off || (q.fade != null && q.fade < .5)) continue;
          const ft = P(...W.pos(id, t, 0)), kn = P(...W.pos(id, t, .3)), hd = P(...W.pos(id, t, .9));
          if (hd[0] < vb[0] || hd[0] > vb[0] + vb[2] || hd[1] > bot) continue;                       // not in the shot
          if (ft[1] > bot - .02 * vb[3] && kn[1] < bot) return id; }                                   // the bottom between the knees and the shoes
        return null; }); }
    // the speaker's face toward the camera (within 100 degrees of where they face), so a line is never said with the back to us
    // the face toward the camera: where the HEAD points (the body's heading turned toward lookAt, as the kinds draw it)
    function faceSeen(cam, who, t, deg = 65){ return PM.film.faceToward(W, who, t, cam.at(t).yaw, deg); }
    // a speaker's face is shown when the camera sees at least as much of it as a level camera 63 degrees round (a margin
    // under the 65 measured): from above the face must turn further toward us (tea 14 s: 60 degrees round from 38 up; P41)
    const SPEAK = Math.cos(63 * PM.film.DEG);
    function faceShown(cam, who, t){ return PM.film.faceShare(W, who, t, cam.at(t)) >= SPEAK; }
    // a conversation shot shows both faces, the listener's too, at least side-on (a profile two-shot is fine): only the
    // speaker was judged, and high two-shots showed the listener's back (demo-life 5.6 s Leo, park-day 20.1 s Nana,
    // demo-cams 4 s and 11.5 s Sam; docs/gaps.md E16). The shoulder of an over-the-shoulder shot is the exception, and the
    // explain row then says why. -> the first person of the pair whose back is to us, or null
    const LISTEN = .08;   // a listener at least in profile (a true profile scores 0.00; demo-cams Sam at 0.05, four degrees short of past it on screen, read three-quarter back; lead, review of f13feda 0a)
    function pairBack(cam, s, ts){ if (s.idiom !== 'conversation' || !s.pair) return null;
      const shoulder = cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [];
      for (const id of s.pair){ if (!W.actors[id] || !faced(W.actors[id].ch.kind) || shoulder.includes(id)) continue;
        for (const t of ts){ const q = W.pose(id, t), c = cam.at(t); if (q.off || q.fade < .5 || moving(id, t) || !PM.film.faceInFrame(W, c, id, t)) continue;
          const f = PM.film.faceShare(W, id, t, c); if (f < LISTEN) return [id, f]; } }
      return null; }
    // the fastest the camera turns over a span, in degrees a second (over each 0.1 s); the ceilings: SWING anywhere,
    // SWING_LINE while someone speaks
    const SWING = 60, SWING_LINE = 25;
    function swing(cam, t0, t1){ let deg = 0, at = t0;
      for (let t = t0 + .05; t + .1 <= t1 - .05 + 1e-9; t += .05){ const d = angleBetween(cam.at(t), cam.at(t + .1)) / .1; if (d > deg){ deg = d; at = t; } }
      return { deg, t: at }; }
    // the share of a span's moments (every 0.25 s) with the face shown or the person walking away from the camera
    function faceShare(cam, id, t0, t1){ let n = 0, ok = 0;
      for (let t = t0 + .1; t < t1 - .05; t += .25){ const q = W.pose(id, t); if (q.off) continue; n++;
        if (faceShown(cam, id, t)){ ok++; continue; }
        const v = W.vel(id, t), sp = Math.hypot(v[0], v[1]), V = viewVec(cam.at(t));
        if (sp > W.actors[id].H * .15 && (v[0] * V[0] + v[1] * V[1]) / (sp * (Math.hypot(V[0], V[1]) || 1)) < -.3) ok++; }   // walking away from us
      return n ? ok / n : 1; }
    // solid props between the camera and the subjects, taking up the frame (a wall, a roof right in front of the lens)
    function foreground(cam, ids, t){
      const c = cam.at(t); if (!ids.length) return 0;
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), V = viewVec(c), dSub = Math.max(...ids.map(id => dot(V, W.pos(id, t, .5))));
        let area = 0;
        for (const p of partsAt(t)){ if (dot(V, boxMid(p.box)) <= dSub + 4) continue;     // only what stands in front of the subjects
          const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
          const xs = pts.map(q => q[0]), ys = pts.map(q => q[1]);
          const w = Math.max(0, Math.min(Math.max(...xs), vb[0] + vb[2]) - Math.max(Math.min(...xs), vb[0])), h = Math.max(0, Math.min(Math.max(...ys), vb[1] + vb[3]) - Math.max(Math.min(...ys), vb[1]));
          area += w * h * .6; }                                                       // .6: a box's outline is about 60% of its bounding rectangle
        return area / (vb[2] * vb[3]); });
    }
    // the actions a shot must show (point, wave, nod, jump, fly): who does it and to whom, at the moments the gesture
    // really plays (its pose is on), inside the shot (park-day: Leo pointed at Pip and waved, Pip nodded and flew off,
    // Nana waved, all out of shot: docs/gaps.md P22)
    const ACT = { point: 'point', wave: 'wave', nod: 'nod', jump: 'jump', fly: null };
    const acts = beats.filter(b => b.do in ACT).map(b => { const tg = [b.s.params.to, b.s.params.at].find(v => typeof v === 'string'), id = tg && tg.split('.')[0];
      return Object.assign({}, b, { target: id && W.actors[id] && id !== b.who ? id : null }); });
    const playing = (a, t) => { if (t < a.t0 || t > a.t1) return false; const k = ACT[a.do]; if (!k) return true;
      const v = W.pose(a.who, t)[k] || 0; return k === 'jump' ? v > .05 * W.actors[a.who].H : v > .3; };
    // the moments of every action inside a shot that the picture rules must also look at: its start, its peak (the jump at
    // its top, a wave or point at full stretch) and its end. A shot judged only at its own start, middle and end missed
    // Leo's jump into the pond's outline (park 22.7 s; docs/gaps.md P30)
    const peakOf = a => { const k = ACT[a.do]; if (a.do === 'jump' || !k) return (a.t0 + a.t1) / 2; let best = a.t0, v = -1;
      for (let t = a.t0; t <= a.t1; t += .05){ const x = W.pose(a.who, t)[k] || 0; if (x > v + 1e-6){ v = x; best = t; } } return best; };
    const keyMemo = new Map();
    // every 0.125 s of a shot (a foot passes a prop's edge between the shot's own moments: park 10 s,
    // Nana's shoe on the bench back as she walked behind it; docs/gaps.md P54)
    const walkTimes = s => Array.from({ length: Math.max(0, Math.floor((s.t1 - s.t0 - .2) / .125) + 1) }, (_, k) => s.t0 + .1 + .125 * k);   // all through the shot, every 0.125 s (standing too: Leo behind the bin)
    function keyTimes(s){ const k = s.t0.toFixed(3) + '|' + s.t1.toFixed(3); if (keyMemo.has(k)) return keyMemo.get(k);
      const out = acts.filter(a => a.t1 > s.t0 + .1 && a.t0 < s.t1 - .1).flatMap(a => a.do === 'fly'   // a flight moves all the time: every 0.05 s of it
        ? Array.from({ length: Math.ceil((a.t1 - a.t0) / .05) + 1 }, (_, k) => Math.min(a.t1 - .1, a.t0 + .1 + .05 * k)) : [a.t0 + .1, peakOf(a), a.t1 - .1]).filter(t => t > s.t0 + .05 && t < s.t1 - .05);
      keyMemo.set(k, out); return out; }
    function actionsIn(s){
      return acts.filter(a => Math.min(a.t1, s.t1) - Math.max(a.t0, s.t0) >= .25).map(a => { const lo = Math.max(a.t0, s.t0), hi = Math.min(a.t1, s.t1);
        return { a, ids: [a.who, a.target].filter(Boolean), times: [lo + .15, (lo + hi) / 2, hi - .15].filter(t => playing(a, t)) }; }).filter(x => x.times.length); }
    const whole = (cam, id, t) => { const c = cam.at(t); return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), r = PM.film.bodyRect(W, id, t);
      return r[0] >= vb[0] && r[2] <= vb[0] + vb[2] && r[1] >= vb[1] && r[3] <= vb[1] + vb[3]; }); };   // all of them in the frame
    const extrasOf = (s, who) => [...new Set(actionsIn(s).flatMap(x => x.ids))].filter(id => ![].concat(who || []).includes(id));
    // a small one (a bird, a cat) drawn on someone's head or shoulders: reads as perched there (park-day 10 s: Pip on the
    // rock just above Nana's head; docs/gaps.md P23)
    function perched(cam, t){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), inF = r => r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3];
        for (const a of castIds){ const qa = W.pose(a, t); if (qa.off || (qa.fade != null && qa.fade < .5)) continue; const ra = PM.film.bodyRect(W, a, t); if (!inF(ra)) continue;
          for (const b of castIds){ if (b === a || !PM.film.HAS_FACE.includes(W.actors[b].ch.kind) || W.actors[a].H > .6 * W.actors[b].H) continue;
            const qb = W.pose(b, t); if (qb.off || (qb.fade != null && qb.fade < .5)) continue; const rb = PM.film.bodyRect(W, b, t), h = rb[3] - rb[1], cx = P(...W.pos(b, t, .9))[0], w = rb[2] - rb[0];
            const hx0 = cx - .3 * w, hx1 = cx + .3 * w, hy0 = rb[1] - .08 * h, hy1 = rb[1] + .22 * h;
            if (inF(rb) && ra[2] > hx0 && ra[0] < hx1 && ra[3] > hy0 && ra[1] < hy1) return [a, b]; } }
        return null; }); }
    // a near prop standing between the two people of a two-shot, top to bottom: splits the frame in two (park-day 14 s: a
    // tree trunk and its canopy between Nana and Leo; docs/gaps.md P24)
    function splitBy(cam, ids, t){ if (ids.length < 2) return null; const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), V = viewVec(c), far = Math.min(...ids.map(id => dot(V, W.pos(id, t, .5))));
        const rs = ids.map(id => [id, PM.film.bodyRect(W, id, t)]).sort((x, y) => (x[1][0] + x[1][2]) - (y[1][0] + y[1][2]));
        for (let i = 0; i + 1 < rs.length; i++){ const [la, L] = rs[i], [rb, R] = rs[i + 1], gx0 = L[2], gx1 = R[0], by0 = Math.min(L[1], R[1]), by1 = Math.max(L[3], R[3]);
          if (gx1 - gx0 < vb[2] * .01) continue;                                          // touching or overlapping: no gap to split
          const eye = Math.max(...ids.map(id => W.pos(id, t, .85)[2]));                       // the higher eye line, as they are now (seated: the seated one)
          for (const p of partsAt(t)){ if (dot(V, boxMid(p.box)) <= far + 2) continue;      // behind them both: the background
            if (p.box[1][2] < eye) continue;                                                // low furniture (a chair at a table) does not split two people
            const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
            const px0 = Math.min(...pts.map(q => q[0])), px1 = Math.max(...pts.map(q => q[0])), py0 = Math.min(...pts.map(q => q[1])), py1 = Math.max(...pts.map(q => q[1]));
            if (Math.min(px1, gx1) - Math.max(px0, gx0) > vb[2] * .01 && (Math.min(py1, by1) - Math.max(py0, by0)) / Math.max(1e-6, by1 - by0) > .6) return [p.id, la, rb]; } }
        return null; }); }
    // someone with their back to us filling the frame (park-day 2.4-6.8 s: Nana's back a third of the frame for 4 s while
    // she walked in behind the shot of Leo; the back-of-the-head rule only looks at the subject and the speaker: P25)
    function backFill(cam, id, t){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), r = PM.film.bodyRect(W, id, t);
        const w = Math.max(0, Math.min(r[2], vb[0] + vb[2]) - Math.max(r[0], vb[0])), h = Math.max(0, Math.min(r[3], vb[1] + vb[3]) - Math.max(r[1], vb[1]));
        return w * h / (vb[2] * vb[3]); }); }
    // where someone stands, read on screen: their feet at the edge of a pond (a prop drawn with the ground that nobody
    // stands in) read as standing in it, whatever the gap on the ground (park-day 12 s: Nana behind the bench over the
    // pond's ring, Leo on its far stones; docs/gaps.md S20); in front of the water with the legs in view it reads fine (talk).
    // A flat prop that blocks feet is water: drawn round, so its
    // outline is the oval inside its footprint.
    function legsHidden(c, id, t){ const s0 = W.pos(id, t, .12), V = viewVec(c);   // a solid prop between the camera and their shins
      return partsAt(t).some(({ box: [lo, hi] }) => { if ([0, 1, 2].every(k => s0[k] > lo[k] && s0[k] < hi[k])) return false; let a0 = 0, a1 = 1e4;
        for (let k = 0; k < 3; k++){ if (Math.abs(V[k]) < 1e-9){ if (s0[k] < lo[k] || s0[k] > hi[k]) return false; continue; }
          let a = (lo[k] - s0[k]) / V[k], z = (hi[k] - s0[k]) / V[k]; if (a > z) [a, z] = [z, a]; a0 = Math.max(a0, a); a1 = Math.min(a1, z); if (a0 > a1) return false; }
        return a1 > .5; }); }
    // is screen point q within a box's corners' screen box (P is affine: the middle's point +- the half sizes along the
    // screen axes), give or take a rounding margin? Off it, q is in no hull of those corners: the hull and its eight
    // projections are not needed (boot3, docs/gaps.md P-B4)
    const nearBox = PM.nearBox = (q, x0, y0, z0, x1, y1, z1, gy = 0) => { const m = P((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), hx = (x1 - x0) / 2, hy = (y1 - y0) / 2, hz = (z1 - z0) / 2;
      const ex = CAM_K * (hx * Math.abs(CAM_R[0]) + hy * Math.abs(CAM_R[1]) + hz * Math.abs(CAM_R[2])), ey = CAM_K * (hx * Math.abs(CAM_D[0]) + hy * Math.abs(CAM_D[1]) + hz * Math.abs(CAM_D[2]));
      const e = 1e-6 * (1 + Math.abs(m[0]) + Math.abs(m[1]) + ex + ey); return Math.abs(q[0] - m[0]) <= ex + e && Math.abs(q[1] - m[1]) <= ey + gy + e; };   // gy: a margin up and down (feetTouch: the feet up to .15 of a height under the edge)
    function feetOnWater(cam, t){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH);
        const ponds = []; for (const { inst, parts } of builtAt(t)) for (const p of parts) if (p.flat && p.blocks && p.box) ponds.push({ id: inst.id, box: p.box });
        if (!ponds.length) return null;
        for (const id of castIds){ const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5) || (q.sit || 0) > .05 || (q.alt || 0) > 1) continue;
          const ft = P(...W.pos(id, t, 0)), hd = P(...W.pos(id, t, 1)), h = Math.abs(ft[1] - hd[1]);
          if (!(ft[0] > vb[0] && ft[0] < vb[0] + vb[2] && ft[1] > vb[1] && ft[1] < vb[1] + vb[3])) continue;
          for (const g of ponds){ const [[x0, y0], [x1, y1]] = g.box, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
            const poly = Array.from({ length: 24 }, (_, k) => P(cx + (x1 - x0) / 2 * Math.cos(k / 24 * 2 * Math.PI), cy + (y1 - y0) / 2 * Math.sin(k / 24 * 2 * Math.PI), W.base + .5));
            let d = 1e9, inside = false;
            for (let k = 0; k < poly.length; k++){ const A = poly[k], B = poly[(k + 1) % poly.length], ab = [B[0] - A[0], B[1] - A[1]], L2 = ab[0] * ab[0] + ab[1] * ab[1] || 1e-9;
              const u = clamp(((ft[0] - A[0]) * ab[0] + (ft[1] - A[1]) * ab[1]) / L2, 0, 1); d = Math.min(d, Math.hypot(A[0] + u * ab[0] - ft[0], A[1] + u * ab[1] - ft[1]));
              if ((A[1] > ft[1]) !== (B[1] > ft[1]) && ft[0] < A[0] + (ft[1] - A[1]) * (B[0] - A[0]) / (B[1] - A[1])) inside = !inside; }
            // near the outline on screen: beyond the water (feet above its middle), or in front of it with the legs hidden behind a prop (Nana behind the bench)
            if (inside || (d < .2 * h && (ft[1] < P(cx, cy, W.base)[1] || legsHidden(c, id, t)))) return [id, g.id]; } }
        return null; }); }
    // feet that touch an outline on screen read as standing on it: a standing actor's feet on the near rim of a pond (even
    // in front of it: park-day 24-26 s, Leo on the near stones from a low camera), or at the top edge of a solid prop drawn
    // in front of them (park-day 14 s: Leo's shoes on the bin's lid; street: Sam on the bench's back rail). docs/gaps.md S25
    function feetTouch(cam, t){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), V = viewVec(c);
        for (const id of castIds){ const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5) || (q.sit || 0) > .05 || (q.alt || 0) > 1) continue;
          const ft = P(...W.pos(id, t, 0)), h = Math.abs(ft[1] - P(...W.pos(id, t, 1))[1]), dA = dot(V, W.pos(id, t, .5));
          if (!(ft[0] > vb[0] && ft[0] < vb[0] + vb[2] && ft[1] > vb[1] && ft[1] < vb[1] + vb[3])) continue;
          for (const { inst, parts } of builtAt(t)) for (const p of parts){ if (!p.box) continue; const [[x0, y0, z0], [x1, y1, z1]] = p.box;
            if (p.flat){ if (!p.blocks) continue; const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
              const poly = Array.from({ length: 24 }, (_, k) => P(cx + (x1 - x0) / 2 * Math.cos(k / 24 * 2 * Math.PI), cy + (y1 - y0) / 2 * Math.sin(k / 24 * 2 * Math.PI), W.base + .5));
              let d = 1e9; for (let k = 0; k < poly.length; k++){ const A = poly[k], B = poly[(k + 1) % poly.length], ab = [B[0] - A[0], B[1] - A[1]], L2 = ab[0] * ab[0] + ab[1] * ab[1] || 1e-9;
                const u = clamp(((ft[0] - A[0]) * ab[0] + (ft[1] - A[1]) * ab[1]) / L2, 0, 1); d = Math.min(d, Math.hypot(A[0] + u * ab[0] - ft[0], A[1] + u * ab[1] - ft[1])); }
              if (d < .1 * h) return [id, inst.id]; continue; }
            if (inst.cutaway || z1 - z0 < 1.5 || dot(V, boxMid(p.box)) <= dA) continue;          // only a solid thing nearer us than they are
            if (PF) tick(PF, 'measure: feetTouch boxes', performance.now());
            if (!(p.outline && p.outline.length) && !nearBox(ft, x0, y0, z0, x1, y1, z1, .15 * h)) continue;   // the feet beside or well off its screen box (P-B4)
            if (PF) tick(PF, 'measure: feetTouch edges', performance.now());
            const pts = []; if (p.outline && p.outline.length) for (const v of p.outline) pts.push(P(...v));   // the drawn outline (a gable roof), not its box: P66
            else for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) pts.push(P(x, y, z));
            const px0 = Math.min(...pts.map(v => v[0])), px1 = Math.max(...pts.map(v => v[0]));
            // its top edge on screen above the feet, not the top of its whole outline (a long fence's far end) P59
            let top = 1e9; for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++){ const A = pts[i], B = pts[j];
              if (A[0] === B[0] || (A[0] - ft[0]) * (B[0] - ft[0]) > 0) continue; top = Math.min(top, A[1] + (ft[0] - A[0]) / (B[0] - A[0]) * (B[1] - A[1])); }
            // on the edge, or behind a drawn solid outline (a roof) the shoes just hidden under it (Bo behind the house, 0.075 of his
            // height under the roof's slope: on the roof; P66). Not a box: a table's is open under its top (demo-worlds 2.4 s)
            const under = p.outline && p.outline.length ? .15 : .06;
            if (ft[0] > px0 && ft[0] < px1 && ft[1] - top > -.06 * h && ft[1] - top < under * h) return [id, inst.id]; } }
        return null; }); }
    // a small prop drawn at a person's head or shoulders reads as something on them (tea 13-17 s: the kettle behind Nana, a
    // black thing at her shoulder: a backpack, a camera). Small: under 12 every way; what is in a hand is not a prop then
    // (the frame draws it in the hand, not at its place: docs/gaps.md P35)
    function propAtHead(cam, t){ const c = cam.at(t), F = W.at(t);
      return withView(c, () => {
        for (const id of castIds){ if (!PM.film.HAS_FACE.includes(W.actors[id].ch.kind)) continue; const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5)) continue;
          const r = PM.film.bodyRect(W, id, t), h = r[3] - r[1], hz = [r[0] + .1 * (r[2] - r[0]), r[1], r[2] - .1 * (r[2] - r[0]), r[1] + .3 * h];   // head and shoulders
          for (const { inst, parts } of builtAt(t)){ if (inst.cutaway || !(inst.size && Math.max(...inst.size) < 12) || (F.taken[inst.id] && !F.moved[inst.id])) continue;   // a thing you could hold (kettle, mug), not a chair back behind a sitter; not one in a hand
            for (const p of parts){ if (!p.box || p.flat || /steam\d*$/.test(p.id || '')) continue; const pts = [];
              for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
              const bx = [Math.min(...pts.map(v => v[0])), Math.min(...pts.map(v => v[1])), Math.max(...pts.map(v => v[0])), Math.max(...pts.map(v => v[1]))];
              if (bx[0] < hz[2] && bx[2] > hz[0] && bx[1] < hz[3] && bx[3] > hz[1]) return [inst.id, id]; } } }
        return null; }); }
    // a prop's thin piece (a chair's rail, a pole: two of its three sizes 2.5 or less; a fitting 6 or less every way, a tap)
    // or a thing you could hold, drawn touching or through a head on screen, the back of the head too, in front or behind:
    // reads as something in the mouth or through the head (tea 17.3 s, 12308966: the sink tap at Nana's chin, a pipe out of
    // her mouth; park 20 s, 65e55d0b: the lamp post through the back of her head). What is in a hand is drawn as part of
    // them (not a prop then); the chair they sit in is let off. P43
    const thin = b => { const d = [0, 1, 2].map(k => b[1][k] - b[0][k]).sort((x, y) => x - y); return d[1] <= 2.5 || d[2] <= 6; };   // a rod or rail, or a small fitting (the tap)
    // the head as drawn: its own anchor (the body's pose point is a hand's width off when she leans or walks: the face
    // points the measured checks use sit there) with its radius, and the eyes and mouth, on screen
    function headBox(id, t, q){ let pts;
      try { const an = W.actors[id].ch.anchors(q, { base: W.base }), r = (an.top[2] - an.head[2]) / 1.25;
        pts = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => add3(an.head, d)).concat([an.eye, an.mouth].filter(Boolean)); }
      catch (e) { pts = PM.film.facePoints(W, id, t); }
      const s = pts.map(v => P(...v)), xs = s.map(v => v[0]), ys = s.map(v => v[1]), m = .05 * (Math.max(...ys) - Math.min(...ys));
      return [Math.min(...xs) - m, Math.min(...ys) - m, Math.max(...xs) + m, Math.max(...ys) + m]; }
    const seatOf = (id, t) => { const s = W.steps.find(s => s.who === id && s.r.do === 'sit' && s.start <= t + 2.5 && !W.steps.some(x => x.who === id && x.r.do === 'stand' && x.start > s.start && x.start < t));
      return s ? String(s.params.on || '').split('.')[0] : null; };
    function thinAtFace(cam, t){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), bl = builtAt(t);
        for (const id of castIds){ if (!PM.film.HAS_FACE.includes(W.actors[id].ch.kind)) continue; const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5)) continue;
          const fb = headBox(id, t, q);
          if (fb[2] < vb[0] || fb[0] > vb[0] + vb[2] || fb[3] < vb[1] || fb[1] > vb[1] + vb[3]) continue;
          const mine = seatOf(id, t);                                                                     // the chair they sit in, or are about to (no lean action exists yet)
          for (const { inst, parts } of bl){ if (inst.cutaway || inst.id === mine) continue;
            for (const p of parts){ if (!p.box || p.flat || /steam\d*$/.test(p.id || '')) continue;
              const hold = inst.size && Math.max(...inst.size) < 12;                                          // a mug, a kettle: the whole of it
              for (const b of hold ? [p.box] : [p.box, ...(p.pieces || [])].filter(thin)){ const pts = [];
                for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
                const bx = [Math.min(...pts.map(v => v[0])), Math.min(...pts.map(v => v[1])), Math.max(...pts.map(v => v[0])), Math.max(...pts.map(v => v[1]))];
                if (bx[0] < fb[2] && bx[2] > fb[0] && bx[1] < fb[3] && bx[3] > fb[1]) return [inst.id, id]; } } } }
        return null; }); }
    // a tall narrow thing (a tree trunk, a pole) drawn straight up behind a head reads as growing out of it (park 34-36 s,
    // 537ba0bc: a trunk right behind Nana's head in the closing close). Behind a head on screen, it clears the head's drawn
    // outline by 0.35 of the head's width each side where it runs past the head's top and bottom on screen (a table leg
    // or a chair's post that ends at the head is not one). P56
    const tall = b => { const d = [0, 1, 2].map(k => b[1][k] - b[0][k]); return d[2] >= 12 && d[2] >= 3 * Math.max(d[0], d[1]); };
    // rising past the head's top on screen and reaching a quarter of the way down into it: out of it. A trunk whose foot is
    // hidden behind the body ends inside the head on screen and reads as growing from it (demo-cams round 2, every
    // two-shot: tree2's trunk ending 0.8 of the way down Mira's head, passed while the rule asked for a piece past the
    // head's bottom too); a post that only reaches up to the head (a chair's, a table leg) never rises past its top. R4-1
    const risesOutOf = (ys, fb) => Math.min(...ys) < fb[1] && Math.max(...ys) > fb[1] + .25 * (fb[3] - fb[1]);
    function tallBehind(cam, t, who){ const c = cam.at(t);
      return withView(c, () => { const V = viewVec(c), vb = frameBox(c.c, c.e, VW, VH), bl = builtAt(t);
        for (const id of who){ if (!W.actors[id] || !PM.film.HAS_FACE.includes(W.actors[id].ch.kind)) continue; const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5)) continue;
          const fb = headBox(id, t, q), m = .35 * (fb[2] - fb[0]);
          if (fb[2] < vb[0] || fb[0] > vb[0] + vb[2] || fb[3] < vb[1] || fb[1] > vb[1] + vb[3]) continue;
          const fl = v => V[0] * v[0] + V[1] * v[1];                                                     // depth along the ground: a pole's middle is low, the head high
          let dh; try { dh = fl(W.actors[id].ch.anchors(q, { base: W.base }).head); } catch (e) { continue; }
          const mine = seatOf(id, t);                                                                     // the chair they sit in: its back is theirs
          for (const { inst, parts } of bl){ if (inst.cutaway || inst.id === mine) continue;
            for (const p of parts){ if (!p.box || p.flat) continue;
              for (const b of (p.pieces && p.pieces.length ? p.pieces : [p.box]).filter(tall)){ if (fl(boxMid(b)) >= dh) continue;   // in front of the head: the pole-across-a-face rule
                const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
                const xs = pts.map(v => v[0]), ys = pts.map(v => v[1]);
                if (Math.min(...xs) < fb[2] + m && Math.max(...xs) > fb[0] - m && risesOutOf(ys, fb)) return [inst.id, id]; }   // past the head's top and into it (R4-1)
              // a slanted rod (a swing's leg, P61): judged as the line it is drawn, not as its box. Steep (rising 12 or more, at
              // least 1.5 times its run), behind the head, past the head's top and bottom on screen, and within 0.35 of the
              // head's width of it across the head's height
              for (const [a, b] of p.rods || []){ const rise = Math.abs(b[2] - a[2]), run = Math.hypot(b[0] - a[0], b[1] - a[1]);
                if (rise < 12 || rise < 1.5 * run || fl([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]) >= dh) continue;
                const pa = P(...a), pb = P(...b), y0 = Math.min(pa[1], pb[1]), y1 = Math.max(pa[1], pb[1]);
                if (y0 >= fb[1] || y1 <= fb[1] + .25 * (fb[3] - fb[1])) continue;
                const xAt = y => { const k = Math.max(0, Math.min(1, (y - pa[1]) / ((pb[1] - pa[1]) || 1e-9))); return pa[0] + k * (pb[0] - pa[0]); };
                const yb = Math.min(fb[3], y1), x0 = Math.min(xAt(fb[1]), xAt(yb)), x1 = Math.max(xAt(fb[1]), xAt(yb));
                if (x0 < fb[2] + m && x1 > fb[0] - m) return [inst.id, id]; } } } }
        return null; }); }
    // a raised piece behind a head whose drawn bottom edge sits on the head's top reads as resting on it (demo-cams 7.5 s,
    // the pinned over-the-shoulder: the swing's red seat right on Mira's head, its bottom 0.06 of her head's height from
    // its top). Off the ground (its bottom 2 or more up), behind the head, 0.6 to 2.5 head widths wide on screen and across
    // at least 0.3 of its width, the bottom within 0.25 of the head's drawn height of its top. docs/gaps.md P67
    function restsOnHead(cam, t){ const c = cam.at(t);
      return withView(c, () => { const V = viewVec(c), vb = frameBox(c.c, c.e, VW, VH), bl = builtAt(t);
        for (const id of castIds){ if (!W.actors[id] || !PM.film.HAS_FACE.includes(W.actors[id].ch.kind)) continue; const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5)) continue;
          const fb = headBox(id, t, q), hw = fb[2] - fb[0], hh = fb[3] - fb[1];
          if (fb[2] < vb[0] || fb[0] > vb[0] + vb[2] || fb[3] < vb[1] || fb[1] > vb[1] + vb[3]) continue;
          let dh; try { dh = dot(V, W.actors[id].ch.anchors(q, { base: W.base }).head); } catch (e) { continue; }
          const mine = seatOf(id, t);
          for (const { inst, parts } of bl){ if (inst.cutaway || inst.id === mine) continue;
            for (const p of parts){ if (!p.box || p.flat) continue;
              for (const b of (p.pieces && p.pieces.length ? p.pieces : [p.box])){ if (b[0][2] - W.base < 2 || dot(V, boxMid(b)) >= dh) continue;   // on the ground, or in front of the head
                const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
                const x0 = Math.min(...pts.map(v => v[0])), x1 = Math.max(...pts.map(v => v[0])), bot = Math.max(...pts.map(v => v[1]));
                if (x1 - x0 >= .6 * hw && x1 - x0 <= 2.5 * hw && Math.min(x1, fb[2]) - Math.max(x0, fb[0]) >= .3 * hw && Math.abs(bot - fb[1]) < .25 * hh) return [inst.id, id]; } } } }   // a thing about a head's size (a seat), not a post (street-corner: the bench's back post, 0.35 of a head wide) nor a long rail or a shop's front
        return null; }); }
    // a prop drawn across a shop's sign reads as a fault: a post covers letters or splits the word (demo-street round 2:
    // lamp2's post across BAKERY in the opening wide, the traffic light's pole splitting CAFE at 5.5 s, its signal head
    // over CAFE from another wide). The sign's text on screen: along the facade (sign anchor toward the window anchor),
    // 0.31 of the text size (7) a letter each side, 35-43 up; any piece of another prop nearer than the sign covering 3%
    // of its inner 90% (a lamp post is 2-3 of the text's 21 across: 10%; a lantern clipping the first letter's edge is let
    // off). The street generator is unchanged: from the oblique masters a pole anywhere along the kerb can cross a sign. R4-6
    function poleOverSign(cam, t){ const c = cam.at(t);
      return withView(c, () => { const V = viewVec(c), vb = frameBox(c.c, c.e, VW, VH), bl = builtAt(t);
        for (const { inst: sh } of bl){ const txt = sh.params && typeof sh.params.sign === 'string' ? sh.params.sign : null; if (!txt || sh.cutaway) continue;
          let a; try { a = sh.anchors(sh.state0 || {}); } catch (e) { continue; } if (!a || !a.sign || !a.window) continue;
          const d = [a.window[0] - a.sign[0], a.window[1] - a.sign[1]], n = Math.hypot(...d) || 1, u = [d[0] / n, d[1] / n], half = txt.length * 7 * .31;
          const sp = [-half, half].flatMap(k => [35, 43].map(z => P(a.sign[0] + u[0] * k, a.sign[1] + u[1] * k, W.base + z)));
          const sx0 = Math.min(...sp.map(v => v[0])), sx1 = Math.max(...sp.map(v => v[0])), sy0 = Math.min(...sp.map(v => v[1])), sy1 = Math.max(...sp.map(v => v[1])), in0 = sx0 + .05 * (sx1 - sx0), in1 = sx1 - .05 * (sx1 - sx0);
          if (sx1 < vb[0] || sx0 > vb[0] + vb[2] || sy1 < vb[1] || sy0 > vb[1] + vb[3]) continue;
          const ds = dot(V, a.sign);
          for (const { inst, parts } of bl){ if (inst === sh || inst.cutaway) continue;
            for (const p of parts){ if (!p.box || p.flat) continue;
              for (const b of (p.pieces && p.pieces.length ? p.pieces : [p.box])){ if (dot(V, boxMid(b)) <= ds) continue;   // behind the sign
                const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
                const x0 = Math.min(...pts.map(v => v[0])), x1 = Math.max(...pts.map(v => v[0])), y0 = Math.min(...pts.map(v => v[1])), y1 = Math.max(...pts.map(v => v[1]));
                const ov = Math.max(0, Math.min(x1, in1) - Math.max(x0, in0)) * Math.max(0, Math.min(y1, sy1) - Math.max(y0, sy0));
                if (ov >= .03 * (in1 - in0) * (sy1 - sy0)) return [inst.id, txt]; } } } }   // a post across it (2-3 of its 21 wide) or clipping a letter, a signal head over it
        return null; }); }
    // a prop sliced by the frame's top edge just over a person's head reads as a fault: a dark stub hanging into the frame
    // over the face or the bubble (demo-worlds round 2, 6.3 s: the lamp's base cut by the top edge over Nana's line). A part
    // under 4 head widths wide (a lamp, not a wall or a counter) crossing the top edge as a stub (under 1.5 head heights of
    // it in the frame: a lamp post standing behind, its foot to the top edge, is not one), its drawn bottom above the head
    // and within 1.5 head heights of it, over it (a head width each side). R4-7
    function cutAboveHead(cam, t, who){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), bl = builtAt(t);
        for (const id of who){ if (!W.actors[id] || !PM.film.HAS_FACE.includes(W.actors[id].ch.kind) || !on(id, t)) continue;
          const fb = headBox(id, t, W.pose(id, t)), hw = fb[2] - fb[0], hh = fb[3] - fb[1];
          if (fb[1] < vb[1] || fb[3] > vb[1] + vb[3]) continue;
          for (const { inst, parts } of bl){ if (inst.cutaway) continue;
            for (const p of parts){ if (!p.box || p.flat || /steam\d*$/.test(p.id || '')) continue;
              const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
              const x0 = Math.min(...pts.map(v => v[0])), x1 = Math.max(...pts.map(v => v[0])), y0 = Math.min(...pts.map(v => v[1])), y1 = Math.max(...pts.map(v => v[1]));
              if (y0 < vb[1] && y1 > vb[1] && y1 - vb[1] < 1.5 * hh && y1 < fb[1] && fb[1] - y1 < 1.5 * hh && x0 < fb[2] + hw && x1 > fb[0] - hw && x1 - x0 < 4 * hw) return [inst.id, id]; } } }
        return null; }); }
    // two standing people drawn over each other with nothing between them: the nearer one's head drawn from 0.3 of the
    // other's height above their feet to just below them reads as standing on their toes (demo-life 5.6 s, the high
    // two-shot: Leo's head over Mira's shins); bodies overlapping (a quarter of the narrower's middle) with both pairs
    // of feet drawn level (within 0.06 of the taller's height) read as pressed into each other (demo-life 17.8 s). The
    // overlap rule (bodiesOverlap, P36) lets a pair off while they talk and the small-actor rule judges only a child
    // under 0.6 of the tallest, so neither saw Leo (0.7 of Mira) at Mira's feet. R4-8
    function toesOrPressed(cam, t){ const c = cam.at(t);
      return withView(c, () => { const V = viewVec(c), vb = frameBox(c.c, c.e, VW, VH);
        const ppl = castIds.filter(id => PM.film.HAS_FACE.includes(W.actors[id].ch.kind) && on(id, t) && !(W.pose(id, t).fade < .5) && !((W.pose(id, t).sit || 0) > .5) && !((W.pose(id, t).walk || 0) > .1)).map(id => {   // standing still: one walking past reads as passing
          const r = PM.film.bodyRect(W, id, t), ft = P(...W.pos(id, t, 0)), tp = P(...W.pos(id, t, 1)), cx = (r[0] + r[2]) / 2, hw = (r[2] - r[0]) * .3, q = W.pose(id, t);
          return { id, r: [cx - hw, tp[1], cx + hw, ft[1]], foot: ft[1], top: tp[1], h: ft[1] - tp[1], d: V[0] * q.x + V[1] * q.y }; })
          .filter(o => o.r[2] > vb[0] && o.r[0] < vb[0] + vb[2] && o.r[3] > vb[1] && o.r[1] < vb[1] + vb[3]);
        for (let i = 0; i < ppl.length; i++) for (let j = i + 1; j < ppl.length; j++){ const [n, fa] = ppl[i].d > ppl[j].d ? [ppl[i], ppl[j]] : [ppl[j], ppl[i]];
          const w = Math.min(n.r[2], fa.r[2]) - Math.max(n.r[0], fa.r[0]), hh = Math.min(n.r[3], fa.r[3]) - Math.max(n.r[1], fa.r[1]);
          if (w <= 0 || hh <= 0) continue;
          if (n.top > fa.foot - .3 * fa.h && n.top < fa.foot + .05 * fa.h) return [n.id, 'stands on the toes of', fa.id];
          if (Math.abs(n.foot - fa.foot) < .06 * Math.max(n.h, fa.h) && w > .25 * Math.min(n.r[2] - n.r[0], fa.r[2] - fa.r[0])) return [n.id, 'is pressed into', fa.id]; }
        return null; }); }
    // a small prop drawn standing on the top edge of a nearer prop it does not rest on reads as standing on that one (tea
    // 13.1-14 s, a low side two-shot: the kettle on the counter behind the fridge sat on the fridge's top edge). Its base on
    // screen inside that edge's width, from 0.3 of its own height above the edge to 0.6 below it (hidden). docs/gaps.md P38
    function propOnEdge(cam, t){ const c = cam.at(t), F = W.at(t);
      return withView(c, () => { const V = viewVec(c), bl = builtAt(t);
        for (const { inst, parts } of bl){ if (inst.cutaway || !(inst.size && Math.max(...inst.size) < 12) || (F.taken[inst.id] && !F.moved[inst.id])) continue;
          const own = parts.filter(p => p.box && !p.flat && !/steam\d*$/.test(p.id || '')); if (!own.length) continue;
          const lo = [0, 1, 2].map(k => Math.min(...own.map(p => p.box[0][k]))), hi = [0, 1, 2].map(k => Math.max(...own.map(p => p.box[1][k])));
          const mx = (lo[0] + hi[0]) / 2, my = (lo[1] + hi[1]) / 2, bp = P(mx, my, lo[2]), h = Math.abs(bp[1] - P(mx, my, hi[2])[1]), dA = dot(V, [mx, my, (lo[2] + hi[2]) / 2]);
          for (const { inst: o, parts: ps } of bl){ if (o === inst || o.cutaway || (o.size && Math.max(...o.size) < 12)) continue;   // two small things side by side (the mug before the kettle) overlap as they should
            for (const p of ps){ if (!p.box || p.flat) continue; const [[x0, y0, z0], [x1, y1, z1]] = p.box;
              if (z1 - z0 < 1.5 || dot(V, boxMid(p.box)) <= dA) continue;                                  // a solid thing nearer us than it is
              if (mx > x0 - 1 && mx < x1 + 1 && my > y0 - 1 && my < y1 + 1) continue;                          // what it stands on (or in)
              const pts = []; for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) pts.push(P(x, y, z));
              const px0 = Math.min(...pts.map(v => v[0])), px1 = Math.max(...pts.map(v => v[0])), top = Math.min(...pts.map(v => v[1]));
              if (bp[0] > px0 && bp[0] < px1 && bp[1] - top > -.3 * h && bp[1] - top < .6 * h) return [inst.id, o.id]; } } }   // its foot just above the edge, or hidden by it up to 0.6 of its height
        return null; }); }
    // a small or flying actor drawn on a prop it does not rest on, or over a person's body: reads as sitting on the prop
    // or held (park 8 s: Pip in flight drawn on the bin's lid; 19.2 s: Pip on the rock drawn over Leo's legs and hand;
    // street: Rex over Priya). Small: under 0.6 of the tallest person; flying: off the ground. docs/gaps.md P29
    const tallest = Math.max(0, ...castIds.filter(id => PM.film.HAS_FACE.includes(W.actors[id].ch.kind)).map(id => W.actors[id].H));
    const flyNear = (id, t) => W.steps.some(st => st.who === id && st.r.do === 'fly' && (Math.abs(t - st.start) < .8 || Math.abs(t - st.end) < .8));
    const insideHull = (q, pts) => { const h = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]), cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
      const lo = [], up = []; for (const p of h){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
      for (const p of [...h].reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
      const hull = lo.slice(0, -1).concat(up.slice(0, -1)); return hull.length > 2 && hull.every((a, k) => cr(a, hull[(k + 1) % hull.length], q) >= 0); };
    // a bird in flight drawn over a prop for a moment is flying past it; held there 0.2 s before and after, it reads as on it
    function overlapsOn(cam, t){ const r = overlapsAt(cam, t); if (!r || !((W.pose(r[0], t).alt || 0) > 1) || W.actors[r[1]]) return r;
      const same = x => x && x[0] === r[0] && x[1] === r[1]; return same(overlapsAt(cam, t - .2)) && same(overlapsAt(cam, t + .2)) ? r : null; }
    function overlapsAt(cam, t){ return memo(cam, 'o' + t, () => overlapsAt0(cam, t)); }
    function overlapsAt0(cam, t){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), inF = r => r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3];
        for (const a of castIds){ const qa = W.pose(a, t); if (qa.off || (qa.fade != null && qa.fade < .5)) continue;
          const small = W.actors[a].H < .6 * tallest, flying = (qa.alt || 0) > 1; if (!small && !flying) continue;
          const ra = PM.film.bodyRect(W, a, t); if (!inF(ra)) continue; const area = Math.max(1e-6, (ra[2] - ra[0]) * (ra[3] - ra[1]));
          for (const b of castIds){ if (b === a || !PM.film.HAS_FACE.includes(W.actors[b].ch.kind)) continue; const qb = W.pose(b, t); if (qb.off || (qb.fade != null && qb.fade < .5)) continue;
            const rb = PM.film.bodyRect(W, b, t), cx = (rb[0] + rb[2]) / 2, hw = (rb[2] - rb[0]) * .3;                 // the body's middle, not its loose box
            const w = Math.min(ra[2], cx + hw) - Math.max(ra[0], cx - hw), h = Math.min(ra[3], rb[3]) - Math.max(ra[1], rb[1]);
            if (w > 0 && h > 0 && w * h / area > .25) return [a, b]; }
          const ft = W.pos(a, t, 0), fs = P(...ft);
          for (const { inst, parts } of builtAt(t)){ if (inst.cutaway) continue;
            for (const p of parts){ if (!p.box || p.flat) continue; const [[x0, y0, z0], [x1, y1, z1]] = p.box; if (z1 - z0 < 1.5) continue;
              const over = ft[0] > x0 - 2 && ft[0] < x1 + 2 && ft[1] > y0 - 2 && ft[1] < y1 + 2;
              if (over && (Math.abs(ft[2] - z1) < 2.5 || flyNear(a, t))) continue;                    // resting on it, or landing / taking off
              if (over && ft[2] < z1 - 1) continue;                                                   // beside it, lower down: in it or behind it
              if (PF) tick(PF, 'measure: overlapsAt boxes', performance.now());
              if (!nearBox(fs, x0, y0, z0, x1, y1, z1)) continue;                                     // off its corners' screen box: not in their hull (P-B4)
              if (PF) tick(PF, 'measure: overlapsAt hulls', performance.now());
              if (insideHull(fs, [x0, x1].flatMap(x => [y0, y1].flatMap(y => [z0, z1].map(z => P(x, y, z)))))) return [a, inst.id]; } } }   // feet drawn on its silhouette
        return null; }); }
    // a waving hand drawn over the waver's own head reads as a hand on the head (park round 2, 30 s: seen low and from
    // the side, seated Nana's wave sat on her face, 0.5 head radii from its middle; docs/gaps.md P31)
    // two bodies drawn over each other read as bumping, and hide a face (park round 3, 8 s: Nana walked right past Leo by
    // the pond, her body over his). The middle 60% of each body's box on screen (its loose box holds arms and a swinging
    // foot) may overlap the smaller one's by at most a quarter; the shoulder of an over-the-shoulder shot is meant to
    // overlap, and so are two actors handing something over (give), one walking up to the other (its last 1.5 s), two talking
    // to each other (a line between them, half a second after it) and two sitting side by side. docs/gaps.md P36
    function bodiesOverlap(cam, t, skip = []){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), inF = r => r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3];
        const rs = castIds.filter(id => on(id, t) && !skip.includes(id) && !(W.pose(id, t).fade < .5)).map(id => { const r = PM.film.bodyRect(W, id, t), cx = (r[0] + r[2]) / 2, hw = (r[2] - r[0]) * .3;
          return [id, [cx - hw, r[1], cx + hw, r[3]]]; }).filter(([, r]) => inF(r));
        for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++){ const [a, A] = rs[i], [b, B] = rs[j];
          const both = st => [st.who, st.params && st.params.to].includes(a) && [st.who, st.params && st.params.to].includes(b);
          if (W.steps.some(st => both(st) && ((st.r.do === 'give' && t >= st.start - .3 && t <= st.end + .3)                     // handing over
              || (isMove(st.r.do) && t >= st.end - 1.5 && t <= st.end + .3)))) continue;                              // walking up to them
          if (W.steps.some(st => st.r.do === 'say' && both(st) && t >= st.start - .3 && t <= st.end + .5)) continue;                 // in a conversation: a two-shot
          if ((W.pose(a, t).sit || 0) > .5 && (W.pose(b, t).sit || 0) > .5) continue;                                          // side by side on a seat
          if (seatOf(a, t) && seatOf(a, t) === seatOf(b, t) && ((W.pose(a, t).sit || 0) > .5 || (W.pose(b, t).sit || 0) > .5)) continue;   // sitting down beside someone on the same seat (SDK)
          const w = Math.min(A[2], B[2]) - Math.max(A[0], B[0]), h = Math.min(A[3], B[3]) - Math.max(A[1], B[1]); if (w <= 0 || h <= 0) continue;
          const small = Math.min((A[2] - A[0]) * (A[3] - A[1]), (B[2] - B[0]) * (B[3] - B[1]));
          if (w * h / Math.max(1e-6, small) > .25) return [a, b]; }
        return null; }); }
    // a flight filmed against nothing but grass reads as nowhere (park round 3, 16 s: Pip alone on plain grass for 3 s):
    // while someone flies, the frame holds where they fly to, or a prop (a landmark) taking up at least 2% of it whose
    // solid core is in it. P33
    // Measured on the prop's box and on each drawn piece (a tree's trunk, branch, canopy; a rock's or a path's own box
    // stays, so small-piece props count as before), and the core is the inner half of the box (27 points at a quarter, half and three quarters along each side), not the prop box's one middle point:
    // a close shot of a small flier (park-day 20.2 s, Pip leaving the rock) held tree2's canopy over 38-60% of the frame,
    // yet the whole tree's middle (half way up the trunk) sat outside the small frame, so every close camera read as
    // "against nothing" and the shot settled for least bad (docs/gaps.md Z5 cause (c), Z6). A box round a canopy can
    // still cover the frame while none of it is drawn there: its corners are outside the balls, its core is not.
    const CORE = [.25, .5, .75];
    function landmarkIn(cam, t, a){ const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), area = vb[2] * vb[3];
        const dest = a.s.plan && a.s.plan.p1; if (dest){ const q = P(dest[0], dest[1], W.base + dest[2]); if (q[0] > vb[0] && q[0] < vb[0] + vb[2] && q[1] > vb[1] && q[1] < vb[1] + vb[3]) return true; }
        const inner = q => q[0] > vb[0] + .05 * vb[2] && q[0] < vb[0] + .95 * vb[2] && q[1] > vb[1] + .05 * vb[3] && q[1] < vb[1] + .95 * vb[3];
        for (const { inst, parts } of builtAt(t)){ if (inst.cutaway) continue;
          for (const p of parts){ if (!p.box) continue;
            for (const b of [p.box, ...(p.pieces || [])]){ const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
              const w = Math.min(Math.max(...pts.map(q => q[0])), vb[0] + vb[2]) - Math.max(Math.min(...pts.map(q => q[0])), vb[0]);
              const h = Math.min(Math.max(...pts.map(q => q[1])), vb[1] + vb[3]) - Math.max(Math.min(...pts.map(q => q[1])), vb[1]);
              if (!(w > 0 && h > 0 && w * h * .6 >= .02 * area)) continue;
              const at = (k, f) => b[0][k] + f * (b[1][k] - b[0][k]);
              if (CORE.some(fx => CORE.some(fy => CORE.some(fz => inner(P(at(0, fx), at(1, fy), at(2, fz))))))) return true; } } }
        return false; }); }
    const waveHandOf = (an, q) => q.waveHand === 'r' ? an.hand_r : an.hand_l;   // the hand a wave went up with (P65)
    // a waving or pointing hand drawn at another person's face reads as a hand in their face (demo-street 13.5 s: Sam's
    // fist by Ada's face, 1.4 head radii from its middle; demo-cams 13.5 s: Mira's wave over Sam's face, 2.3). While the
    // gesture is fully on (the arm on its way up sweeps past: 0.9 of it, as P31), every 0.1 s: the hand at least 3 of that face's head radii from its middle on screen. P65
    const HAND_FACE = 3;
    function handAtFace(cam, s){
      for (const x of actionsIn(s)) if (['wave', 'point'].includes(x.a.do) && PM.film.HAS_FACE.includes(W.actors[x.a.who].ch.kind))
        for (let t = Math.max(x.a.t0, s.t0) + .05; t < Math.min(x.a.t1, s.t1); t += .1){ const id = x.a.who, q = W.pose(id, t); if ((q[x.a.do] || 0) < .9 || q.off) continue;
          let an; try { an = W.actors[id].ch.anchors(q, { base: W.base }); } catch (e) { continue; } const hand = x.a.do === 'wave' ? waveHandOf(an, q) : an.hand_r; if (!hand) continue;
          const c = cam.at(t), hit = withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), h = P(...hand);
            if (!(h[0] > vb[0] && h[0] < vb[0] + vb[2] && h[1] > vb[1] && h[1] < vb[1] + vb[3])) return null;
            for (const b of castIds){ if (b === id || !PM.film.HAS_FACE.includes(W.actors[b].ch.kind)) continue; const qb = W.pose(b, t); if (qb.off || (qb.fade != null && qb.fade < .5)) continue;
              let bn; try { bn = W.actors[b].ch.anchors(qb, { base: W.base }); } catch (e) { continue; } if (!bn || !bn.head || !bn.top) continue;
              const r = (bn.top[2] - bn.head[2]) / 1.25, hd = P(...bn.head);
              const rs = Math.max(...[[r, 0, 0], [0, r, 0], [0, 0, r]].map(d => { const e = P(bn.head[0] + d[0], bn.head[1] + d[1], bn.head[2] + d[2]); return Math.hypot(e[0] - hd[0], e[1] - hd[1]); }));
              if (Math.hypot(h[0] - hd[0], h[1] - hd[1]) < HAND_FACE * rs) return b; }
            return null; });
          if (hit) return [id, hit, t]; }
      return null; }
    function handOnHead(cam, s){ const c0 = null;
      for (const x of actionsIn(s)) if (x.a.do === 'wave') for (let t = Math.max(x.a.t0, s.t0) + .05; t < Math.min(x.a.t1, s.t1); t += .1){ const id = x.a.who, q = W.pose(id, t); if ((q.wave || 0) < .9) continue;   // the hand sweeps: all along
        let an; try { an = W.actors[id].ch.anchors(q, { base: W.base }); } catch (e) { continue; } if (!an || !waveHandOf(an, q) || !an.head || !an.top) continue;
        const hr = (an.top[2] - an.head[2]) / 1.25, c = cam.at(t);
        const r = withView(c, () => { const h = P(...waveHandOf(an, q)), hd = P(...an.head), up = P(an.head[0], an.head[1], an.head[2] + hr);
          return Math.hypot(h[0] - hd[0], h[1] - hd[1]) / Math.max(1e-6, Math.hypot(up[0] - hd[0], up[1] - hd[1])); });
        if (r < 1.5) return id; }
      return null; }
    // a flier skimming the top edge of a prop on screen reads as perching on it (park 18 s: Pip flying low along the fence
    // top by the gate): its feet must stay outside the prop's drawn silhouette by .4 of its own drawn height, except over
    // the prop it takes off from or lands on (1.2 s round the flight's ends). Every 0.1 s of a flight. docs/gaps.md P57
    const flightTimes = s => acts.filter(a => a.do === 'fly' && a.t1 > s.t0 && a.t0 < s.t1).flatMap(a => { const out = [];
      for (let t = Math.max(a.t0, s.t0) + .05; t < Math.min(a.t1, s.t1); t += .05) out.push([a, t]); return out; });   // every 0.05 s: a brush past the lantern lasts 0.1 s
    // skims and overlapsAt are pure in (camera, flight, time) and the edit asks the same ones again (its passes re-judge
    // the same cameras: park-day 73714 skims calls for 42095 distinct, 128565 overlapsAt for 57158): memoised per camera
    const memoCam = new WeakMap(), memo = (cam, k, f) => { let m = memoCam.get(cam); if (!m){ m = new Map(); memoCam.set(cam, m); }
      if (m.has(k)) return m.get(k); const v = f(); m.set(k, v); return v; };
    const flightId = new WeakMap(); let flightN = 0; const fid = a => { if (!flightId.has(a)) flightId.set(a, ++flightN); return flightId.get(a); };
    function skims(cam, a, t){ return memo(cam, 's' + fid(a) + '|' + t, () => skims0(cam, a, t)); }
    function skims0(cam, a, t){ const q = W.pose(a.who, t); if ((q.alt || 0) <= 1) return null; const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), ft = P(...W.pos(a.who, t, 0)), hb = Math.abs(ft[1] - P(...W.pos(a.who, t, 1))[1]);
        if (!(ft[0] > vb[0] && ft[0] < vb[0] + vb[2] && ft[1] > vb[1] && ft[1] < vb[1] + vb[3])) return null;
        const pl = a.s.plan || {}, near = ([[x0, y0], [x1, y1]]) => { const on = p => p && p[0] > x0 - 2 && p[0] < x1 + 2 && p[1] > y0 - 2 && p[1] < y1 + 2;
          return (t - a.t0 < 1.2 && on(pl.p0)) || (a.t1 - t < 1.2 && on(pl.p1)); };   // rising off it, coming down onto it
        const cr = (o, u, v) => (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0]);
        for (const { inst, parts } of builtAt(t)){ if (inst.cutaway) continue;
          for (const p of parts){ if (!p.box || p.flat || near(p.box)) continue;
          for (const bx of (p.pieces && p.pieces.length ? p.pieces : [p.box])){ const [[x0, y0, z0], [x1, y1, z1]] = bx; if (z1 - z0 < 1.5 && !(p.pieces && p.pieces.length)) continue;   // a pole's pieces: its lantern, its arm
            // P is affine: the corners' screen box is the middle's point +- the half sizes along the screen axes. Beside or
            // below it by more than a rounding margin: the exact test below would skip it too, so skip it before the eight
            // projections (park-day: 4.9 million pieces; boot3, docs/gaps.md P-B4)
            // beside or below it, the test made after the hull, made first on the corners' screen box (P-B4). P is affine: that
            // box is the middle's point +- the half sizes along the screen axes, so no corner is projected; a rounding margin
            // lets through what is within it of an edge, and the exact test after the hull decides (park-day: 4.9 million pieces)
            if (PF) tick(PF, 'measure: skims boxes', performance.now());
            { const m = P((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), ex = CAM_K * ((x1 - x0) / 2 * Math.abs(CAM_R[0]) + (y1 - y0) / 2 * Math.abs(CAM_R[1]) + (z1 - z0) / 2 * Math.abs(CAM_R[2]));
              const e = 1e-6 * (1 + Math.abs(m[0]) + Math.abs(m[1]) + ex); if (ft[0] < m[0] - ex - e || ft[0] > m[0] + ex + e || ft[1] > m[1] + e) continue; }
            if (PF) tick(PF, 'measure: skims pieces', performance.now()); const pts = [x0, x1].flatMap(x => [y0, y1].flatMap(y => [z0, z1].map(z => P(x, y, z))));
            if (PF) tick(PF, 'measure: skims hulls', performance.now()); pts.sort((u, v) => u[0] - v[0] || u[1] - v[1]); const lo = [], up = [];
            for (const v of pts){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], v) <= 0) lo.pop(); lo.push(v); }
            for (const v of [...pts].reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], v) <= 0) up.pop(); up.push(v); }
            const H = lo.slice(0, -1).concat(up.slice(0, -1)); if (H.length < 3 || H.every((u, k) => cr(u, H[(k + 1) % H.length], ft) >= 0)) continue;   // inside: the drawn-on rule's
            const ys = H.map(v => v[1]), xs = H.map(v => v[0]), top = Math.min(...ys), bot = Math.max(...ys);
            if (ft[0] <= Math.min(...xs) || ft[0] >= Math.max(...xs) || ft[1] > top + .5 * (bot - top)) continue;     // beside or below it: not on its top
            let d = 1e9; for (let k = 0; k < H.length; k++){ const A = H[k], B = H[(k + 1) % H.length], ab = [B[0] - A[0], B[1] - A[1]], L2 = ab[0] * ab[0] + ab[1] * ab[1] || 1e-9;
              const u = clamp(((ft[0] - A[0]) * ab[0] + (ft[1] - A[1]) * ab[1]) / L2, 0, 1); d = Math.min(d, Math.hypot(A[0] + u * ab[0] - ft[0], A[1] + u * ab[1] - ft[1])); }
            if (d < .4 * hb) return inst.id; } } }
        return null; }); }
    function lineOf(s, t){
      if (s.pair || s.listener){ const [a, b] = (s.pair || [s.who, s.listener]).slice().sort((x, y) => castIds.indexOf(x) - castIds.indexOf(y));
        const p = W.pose(a, t), q = W.pose(b, t); return { key: `pair:${a}|${b}`, dir: [q.x - p.x, q.y - p.y] }; }
      if (!s.who) return null;
      const v = W.smooth(tt => W.vel(s.who, tt), t, .5);
      if (Math.hypot(v[0], v[1]) > W.actors[s.who].H * .15) return { key: `travel:${s.who}:${s.beat ? s.beat.s.i : ''}`, dir: v };   // each walk is its own line of action
      const near = castIds.filter(id => id !== s.who && main.has(id) && on(id, t)).map(id => ({ id, d: Math.hypot(W.pose(id, t).x - W.pose(s.who, t).x, W.pose(id, t).y - W.pose(s.who, t).y) }))
        .filter(x => x.d < 4 * W.actors[s.who].H).sort((a, b) => a.d - b.d)[0];
      if (near){ const [a, b] = [s.who, near.id].sort((x, y) => castIds.indexOf(x) - castIds.indexOf(y)), p = W.pose(a, t), q = W.pose(b, t); return { key: `pair:${a}|${b}`, dir: [q.x - p.x, q.y - p.y] }; }
      return null;
    }
    const sideOf = (line, c) => { const n = Math.hypot(...line.dir) || 1, d = [Math.cos(c.yaw * PM.film.DEG), Math.sin(c.yaw * PM.film.DEG)];
      const x = (line.dir[0] * d[1] - line.dir[1] * d[0]) / n; return Math.abs(x) < .26 ? 0 : Math.sign(x); };

    // 5. pick a camera for every shot
    // a named gesture (wave, point) whose hand the picked camera draws too small to read gets a short insert, a medium on
    // the person, cut out of that shot; the shots are then picked again (park 32 s: Nana's wave from the wide closing
    // shot was a small hand by her face; docs/gaps.md P31)
    const HAND_MIN = o.hand_min || .15;            // the hand's reach from the chest, a share of the frame height: the 28 s medium of Leo's wave read well at .23, the wide at 32 s did not at .07
    const reachOf = (cam, a, t) => { const q = W.pose(a.who, t); let an; try { an = W.actors[a.who].ch.anchors(q, { base: W.base }); } catch (e) { return 1; }
      const hand = a.do === 'wave' ? waveHandOf(an, q) : an.hand_r; if (!hand || !an.chest) return 1; const c = cam.at(t);
      return withView(c, () => { const vb = frameBox(c.c, c.e, VW, VH), h = P(...hand), ch = P(...an.chest); return Math.hypot(h[0] - ch[0], h[1] - ch[1]) / vb[3]; }); };
    const smallHand = (cam, s) => actionsIn(s).filter(x => ['wave', 'point'].includes(x.a.do) && PM.film.HAS_FACE.includes(W.actors[x.a.who].ch.kind)
      && (!s.insert || x.a === s.beat)).find(x => { const t = peakOf(x.a); return t >= s.t0 && t <= s.t1 && reachOf(cam, x.a, t) < HAND_MIN; });
    // what an edit rule (src/rules/*.js) may call: the edit's own measures, made once per edit (docs/gaps.md M5)
    const RULE_KIT0 = { W, VW, VH, D, FACE_MIN, FILL, SWING, SWING_LINE, main, on, castIds, withView, viewVec, builtAt, keyTimes, walkTimes, headBox, faceSeen,
      shows, blocked, hiddenBy, headCut, faceShown, legCut, steamOnBody, partsAt, pairBack, faceShare, foreground, actionsIn, whole, perched,
      overlapsOn, handOnHead, handAtFace, bodiesOverlap, smallHand, flightTimes, skims, landmarkIn, splitBy, backFill, feetOnWater, feetTouch,
      propAtHead, propOnEdge, toesOrPressed, thinAtFace, restsOnHead, tallBehind, cutAboveHead, poleOverSign, swing, paperOf, fillOf };
    const RULE_KIT = PF ? Object.fromEntries(Object.entries(RULE_KIT0).map(([k, v]) => [k, typeof v === 'function' && k !== 'builtAt' ? timed(PF, 'measure (from a rule): ' + k, v) : v])) : RULE_KIT0;
    const RULES = ruleOrder();                                  // once per edit: the rules do not change while it runs (was sorted on every judge)
    const CUTS = ruleOrder('cut');                              // the cut's own rules (src/cuts/*.js): a camera against the shot before, the line, the pin after
    let sides, sideDir, explain, edit, prev, prevLine;
    const shots0 = shots.slice(), applied = [], noIns = new Set();     // an insert that finds no clean angle is taken back out
    // the face-best pick (P64) is greedy: another camera there can leave a later shot with no clean angle (park 30.8 s after
    // Leo's wave at 25.9 s, docs/gaps.md E15). Then the next pass takes the idiom's first passing camera at the last such
    // shot before it, and the cut with the fewest least-bad shots is kept
    const plainFace = new Set(); let bestRun = null;
    const refined = new Map(), turnedDown = new Set(), JM = new WeakMap(), OVER = {}, TRY_NEW = o.cascade_judges || 40; let budget = null;   // the fine search's outcome per shot and situation (camera name, or null: none passed), kept across the passes below
    for (let pass = 0; pass < 4; pass++){
    sides = {}; sideDir = {}; explain = []; edit = []; prev = null; prevLine = null; const inserts = [], faceTurns = [], pairLocked = new Set();
    for (const s of shots) if (s.pin){ const tm = (s.t0 + s.t1) / 2, ln = lineOf(s, tm); if (ln && sides[ln.key] == null){ sides[ln.key] = sideOf(ln, s.pin.cam.at(tm)) || null; if (ln.key.startsWith('pair:')) pairLocked.add(ln.key); } }   // a pinned shot sets the side of its line (ideas-cams), again on every pass
    const LOOK = o.cascade === false ? 0 : (o.cascade_back || 2);   // the cascade's lookback (shots); cascade: false turns it off
    // one shot's camera (forbid: cameras this shot may not take: the cascade below re-plans an earlier shot without them)
    const planShot = (s, forbid, first, noFine) => {
      IDIOM = s.idiom;
      TH = o.thirds && (s.pair || s.listener) ? (s.pair || [s.who, s.listener]).slice().sort((x, y) => castIds.indexOf(x) - castIds.indexOf(y)) : null;
      const ts = [s.t0 + .05, (s.t0 + s.t1) / 2, s.t1 - .05], ids = ts.map(t => subjectsOf(s, t));
      const line = s.noLine || s.idiom === 'using' ? null : (lineOf(s, (s.t0 + s.t1) / 2) || (prevLine && prevLine.key.startsWith('pair:') ? prevLine : null));   // a walk's line ends with the walk; a solo prop-use shot has no pair line
      // a walk that bends (stepping stones turning 90 degrees to the mailbox) turns its line with it: the side held is
      // the side the shot before stood on, measured against the walk's way NOW, at the cut; a sign kept from the
      // walk's first leg named the other half of the set (miras-letter 8.82 s: yaw 300 held on the first leg read as
      // crossing on the last, so only cameras behind the box saw her face; docs/gaps.md RS6c). Not after a least-bad
      // shot: its camera is a forced compromise, the side stays the one the last clean shot set (tea-time 4.78 s).
      // A corner past 80 degrees (tea-time 4.78 s: walking north then turning west-south round the table) starts a new leg
      // so the previous leg's camera does not lock the new leg onto the wall side (WD3)
      let corner = false;
      if (line && sides[line.key] != null && sideDir[line.key] && line.key.startsWith('travel:') && prev && !prev.establish && !prev.leastBad){
        const at = line, a = sideDir[line.key], b = at.dir, c = (a[0] * b[0] + a[1] * b[1]) / ((Math.hypot(...a) * Math.hypot(...b)) || 1);
        if (c < Math.cos(60 * PM.film.DEG)){ sides[line.key] = null; sideDir[line.key] = at.dir; corner = true; }
        else if (c < Math.cos(10 * PM.film.DEG)){ sides[line.key] = sideOf(at, prev.cam.at(s.t0)) || null; sideDir[line.key] = at.dir; } }
      // a conversation's opening shot sets its own side of the pair's line: a solo shot before the talk (tea-time 9.67 s
      // arrived solo Nana near the cat) must not lock the pair's line onto the listener's back (WD3)
      if (s.idiom === 'conversation' && line && line.key.startsWith('pair:') && !pairLocked.has(line.key)){ delete sides[line.key]; delete sideDir[line.key]; }
      if (!corner && line && sides[line.key] == null && prev && !prev.establish && !['conversation', 'establish'].includes(s.idiom)){ sides[line.key] = sideOf(line, prev.cam.at(s.t0)) || null; sideDir[line.key] = line.dir; }   // a scene's first shot sets its own side; the far opening view sets none
      const rejected = []; let pick = null, best = null; const scored = [];
      // a rule plugin's fault weighs its `weight` when nothing passes (a picture rule: 6, as the built-in picture rules below; RS, rs3)
      const ruleWeight = new Map();
      const banned = new Set(((o.exclude || {})[s.t0.toFixed(2)]) || []);    // cameras a measured render turned down for this shot
      // the picture rules for this shot: in frame, nothing in the way, faces seen, frame full, no paper
      // a camera's picture rules for this shot depend on the shot and the camera only (not on the shots before): judged
      // once per shot (JM), so the cascade's re-plans and the edit's later passes do not judge it again
      const judge = (cam, quick = false) => { let m = JM.get(s); if (!m) JM.set(s, m = new Map()); const k = (quick ? 'q|' : 'f|') + cam.name; let hit = m.get(k);
        if (!hit){ if (budget != null && --budget < 0) throw OVER; const t0 = PF && performance.now(); try { const why = judge0(cam, quick); hit = { why: why.slice(), missing: why.missing, quick: quick && !why._full, w: why.map(x => ruleWeight.get(x)) }; m.set(k, hit); }
          finally { if (PF) tick(PF, 'edit: judge (all rules of one camera)', t0); } }
        hit.w.forEach((v, i) => { if (v) ruleWeight.set(hit.why[i], v); }); const out = hit.why.slice(); if (hit.missing) out.missing = hit.missing; if (hit.quick) out._quick = true; return out; };
      const judge0 = (cam, quick = false) => {
        const why = [];
        // a single-subject shot in a conversation/speaker scene (closeup/medium, not two_shot/over_shoulder) frames the
        // speaker, not a listener standing across the room (SDK validation: every speaker closeup/medium failed loses_subject)
        const cids = (s.idiom === 'speaker' || (s.idiom === 'conversation' && !['two_shot', 'over_shoulder'].includes(cam.preset))) && cam.preset !== 'over_shoulder' && cam.preset !== 'two_shot' && s.who
          ? ts.map(t => (on(s.who, t) ? [s.who] : [])) : ids;
        if (quick && s.idiom !== 'establish'){                    // the search round the subject: the cheapest rules first, and stop at the first broken one
          const sp = s.beat && W.actors[s.beat.who] && (s.beat.do === 'say' || ['conversation', 'speaker'].includes(s.idiom)) && !(s.ending && s.beat.t1 < s.t0 + .3) ? s.beat.who : null;
          for (const id of [...new Set([s.who, sp].filter(Boolean))]) if (W.actors[id] && PM.film.HAS_FACE.includes(W.actors[id].ch.kind)
              && ![ts[1], s.t1 - .25, ts[2]].every(t => W.pose(id, t).off || faceSeen(cam, id, t, 95))) return [`shows the back of ${id}'s head`];
          if (sp && !ts.slice(1).every(t => faceShown(cam, sp, t))) return [`${sp} speaks with their back to us`];
          if (!ts.every((t, i) => !cids[i].length || shows(cam, cids[i], t))) return ['loses the subject out of frame']; }
        why._full = true;
        const speaker = s.beat && W.actors[s.beat.who] && (s.beat.do === 'say' || ['conversation', 'speaker'].includes(s.idiom)) && !(s.ending && s.beat.t1 < s.t0 + .3) ? s.beat.who : null;   // the closing shot after the last line: no one is speaking
        const lineTs = speaker && s.beat.do === 'say' ? [s.beat.t0 + .3, (s.beat.t0 + s.beat.t1) / 2].filter(t => t > s.t0 && t < s.t1) : [];   // the line's own moments too
        // every picture rule is a plugin: src/rules/*.js, PM.define('rule', NAME, {doc, order, when(ctx), judge(ctx) -> [why, ...]}),
        // run by `order` (the core rules' places, 100-500; a rule without one runs after them, by name); a new rule is one file
        // there (or a film's own plugin), never an edit here (docs/gaps.md M5). ctx: the shot (s, ts, ids, speaker, lineTs, TH)
        // and the edit's measures (RULE_KIT). A rule's `weight` is what its fault weighs when nothing passes (least bad).
        { const rc = Object.assign(Object.create(RULE_KIT), { cam, s, ts, ids: cids, speaker, lineTs, TH });
          for (const r of RULES){ const t0 = PF && performance.now(); if (r.when && !r.when(rc)){ if (PF) tick(PF, 'rule: ' + r.__name, t0); continue; } const got = r.judge(rc) || []; if (PF) tick(PF, 'rule: ' + r.__name, t0);
            for (const w of [].concat(got)){ why.push(w); if (r.weight) ruleWeight.set(w, r.weight); } if (got.missing) why.missing = got.missing; } }
        return why; };
      // the cut's own rules (src/cuts/*.js, PM.define('cut', NAME, {doc, order, when(ctx), judge(ctx) -> [why]})): unlike the
      // picture rules they read the shot before (prev), the line and its side, and the pin after, so they are judged on
      // every try, never kept per camera (JM). ctx: cam, s, ts, prev, line, sides, o (the edit's options), pin (a pinned
      // shot: its blend in is the author's, the pin after is its own), angleBetween, sideOf
      const cutFaults = (cam, pin) => { const cc = { W, cam, s, ts, prev, line, sides, o, pin, angleBetween, sideOf }, out = [];
        for (const r of CUTS){ if (r.when && !r.when(cc)) continue; for (const w of [].concat(r.judge(cc) || [])) out.push(w); }
        return out; };
      if (s.pin){ const pinFaults = (cam, quick) => { const faults = [...new Set(judge(cam, quick))]; if (quick && faults.length) return faults;
        faults.push(...cutFaults(cam, true));            // the cut's rules (src/cuts), as a pin: no blend-in jump check, no pin after
        return faults; };
        let cam = s.pin.cam, faults = pinFaults(cam), adjusted = null;
        // an author's shot that breaks a rule is adjusted within the author's intent (src/cameras/_adjust.js): the same camera
        // turned, raised or pulled in or out, nearest first; the first that passes, else the authored one (exact: true: never)
        if (faults.length && !s.pin.exact && PM.film.adjustOffsets){ let full = 0, best = null; const base = cam, w = f => f.length + f.reduce((a, x) => { const h = RW.find(r => r.test(x)); return a + (h ? h.weight : (ruleWeight.get(x) || 0)); }, 0), w0 = w(faults);
          // a back of the head: the turns toward the face first (the face share each turn gives at the shot's middle, the
          // nearest first among equals), so a walk filmed from behind is turned round before the budget goes on near angles
          const who = s.who && W.actors[s.who] && PM.film.HAS_FACE.includes(W.actors[s.who].ch.kind) ? s.who : null, back = who && faults.some(f => /back of .*head|back to us|back fills/.test(f));
          const share = dy => { const c = base.at(ts[1]); return Math.round(4 * PM.film.faceShare(W, who, ts[1], Object.assign({}, c, { yaw: c.yaw + dy }))) / 4; }, memoS = {};
          const offs = PM.film.adjustOffsets(), order = back ? offs.map((x, i) => [x, -(memoS[x[0]] ??= share(x[0])), i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]).map(x => x[0]) : offs;
          for (const [dyaw, dpitch, scale] of order){      // fewer faults, weighed as the least-bad pick weighs them, when none passes
            const c = make('adjust', { base: base.preset, of: base.params, dyaw, dpitch, scale, from: base.name }, `${base.name}_${dyaw}_${dpitch}_${scale}`); if (!c) continue; c._variant = true;
            if (pinFaults(c, true).length && (best || full >= 12)) continue;   // the cheap stop, once something better is in hand
            // short of passing, only fewer of the faults it had (numbers aside): a back traded for a box in her face is not
            // better (miras-letter 9.7 s at_box -90: the drawn frame hid 67-100% of her face)
            const kind = x => x.replace(/[\d.]+/g, '#'), had = new Set(faults.map(kind));
            const f = pinFaults(c), v = w(f); if (v < w0 && f.every(x => had.has(kind(x))) && (!best || v < best.v)) best = { c, f, v, a: { from: base.name, dyaw, dpitch, scale, faults } };
            if (!f.length || ++full >= (o.adjust_judges || 40)) break; }
          if (best){ cam = best.c; faults = best.f; adjusted = best.a; } }
        // a non-exact pin that still fails because its subject turns round inside it (miras-letter 9.7-12.9 s at_box:
        // Mira walks south -90 -> 188 then turns 180 deg to +90 to open the box, WD4/WD7): split at a step boundary
        // where the subject reverses (>80 deg) and adjust each half independently within the author's camera
        if (faults.length && !s.pin.exact && PM.film.adjustOffsets && s.who && W.actors[s.who] && s.t1 - s.t0 >= 2 * o.min_shot - .1){
          const base = s.pin.cam, minH = o.min_shot - .1;
          const splits = [...new Set(W.steps.filter(st => st.who === s.who).flatMap(st => [st.start, st.end]))]
            .filter(t => t >= s.t0 + minH && t <= s.t1 - minH).sort((a, b) => a - b);
          const turnAt = t => { const h1 = W.pose(s.who, (s.t0 + t) / 2).h, h2 = W.pose(s.who, (t + s.t1) / 2).h;
            return Math.abs(Math.atan2(Math.sin(h2 - h1), Math.cos(h2 - h1))) / PM.film.DEG; };
          const tSplit = splits.find(t => turnAt(t) > 80);
          if (tSplit != null){
            const adjHalf = (hs, hprev, checkNext) => {
              const hts = [hs.t0 + .05, (hs.t0 + hs.t1) / 2, hs.t1 - .05], hids = hts.map(t => subjectsOf(hs, t));
              const hline = lineOf(hs, (hs.t0 + hs.t1) / 2);
              const hjudge = (c, q) => {
                const why = [];
                if (q){ const sp = null;
                  if (W.actors[hs.who] && PM.film.HAS_FACE.includes(W.actors[hs.who].ch.kind)
                      && ![hts[1], hs.t1 - .25, hts[2]].every(t => W.pose(hs.who, t).off || faceSeen(c, hs.who, t, 95))) return [`shows the back of ${hs.who}'s head`];
                  if (!hts.every((t, i) => !hids[i].length || shows(c, hids[i], t))) return ['loses the subject out of frame']; }
                const rc = Object.assign(Object.create(RULE_KIT), { cam: c, s: hs, ts: hts, ids: hids, speaker: null, lineTs: [], TH });
                for (const rule of RULES){ if (rule.when && !rule.when(rc)) continue; for (const x of [].concat(rule.judge(rc) || [])) why.push(x); }
                return [...new Set(why)]; };
              const hfaults = (c, q) => { const f = hjudge(c, q); if (q && f.length) return f;
                const cc = { W, cam: c, s: hs, ts: hts, prev: hprev, line: hline, sides, o, pin: true, angleBetween, sideOf };
                for (const rule of CUTS){ if (rule.when && !rule.when(cc)) continue; for (const x of [].concat(rule.judge(cc) || [])) f.push(x); }
                return f; };
              const f0 = hfaults(base, false);
              if (!f0.length) return { cam: base, faults: [], adjusted: null, line: hline, ts: hts, ids: hids };
              const who = PM.film.HAS_FACE.includes(W.actors[hs.who].ch.kind) ? hs.who : null;
              const bk = who && f0.some(f => /back of .*head|back to us|back fills/.test(f));
              const sh = dy => { const c = base.at(hts[1]); return Math.round(4 * PM.film.faceShare(W, who, hts[1], Object.assign({}, c, { yaw: c.yaw + dy }))) / 4; }, ms = {};
              const offs = PM.film.adjustOffsets(), ord = bk ? offs.map((x, i) => [x, -(ms[x[0]] ??= sh(x[0])), i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]).map(x => x[0]) : offs;
              let full = 0, clean = null;
              const sepNext = c => { if (!checkNext || !hs.nextPin || hs.nextPin.blend) return 1e9;
                const pa = c.at(hs.t1), na = hs.nextPin.cam.at(hs.t1), a = angleBetween(pa, na), sz = Math.max(pa.e / na.e, na.e / pa.e);
                return (a >= o.angle || sz >= (o.size_change || 1.8)) ? 1e6 + a : a / o.angle + sz / (o.size_change || 1.8); };
              for (const [dyaw, dpitch, scale] of ord){
                const c = make('adjust', { base: base.preset, of: base.params, dyaw, dpitch, scale, from: base.name }, `${base.name}_${dyaw}_${dpitch}_${scale}`); if (!c) continue; c._variant = true;
                if (hfaults(c, true).length && (clean || full >= 12)) continue;
                const f = hfaults(c, false);
                if (!f.length){ const sp = sepNext(c), cand = { cam: c, faults: [], adjusted: { from: base.name, dyaw, dpitch, scale, faults: f0 }, line: hline, ts: hts, ids: hids, sp };
                  if (!clean || sp > clean.sp) clean = cand;
                  if (sp >= 1e6) break; }
                if (++full >= (o.adjust_judges || 40)) break; }
              return clean; };
            const s1 = Object.assign({}, s, { t1: tSplit, nextPin: null }), s2 = Object.assign({}, s, { t0: tSplit });
            const h1 = adjHalf(s1, prev, false);
            const h2 = h1 ? adjHalf(s2, { cam: h1.cam, establish: false, line: h1.line, t1: tSplit, pinned: true }, true) : null;
            if (h1 && h2){
              for (const [sub, h, blend] of [[s1, h1, s.pin.blend], [s2, h2, null]]){
                edit.push(blend ? [+sub.t0.toFixed(3), h.cam.name, { blend }] : [+sub.t0.toFixed(3), h.cam.name]);
                explain.push({ t0: +sub.t0.toFixed(2), t1: +sub.t1.toFixed(2), idiom: 'pin', subject: sub.who, beat: null, camera: h.cam.name, preset: h.cam.preset, made: false, pinned: true, exact: false,
                               line: h.line ? h.line.key : null, why: h.adjusted ? `pinned by the author (split at ${tSplit.toFixed(2)} s across subject turn); ${h.adjusted.from} adjusted (turned ${h.adjusted.dyaw} degrees, ${h.adjusted.dpitch} higher, ${h.adjusted.scale}x the view) so it passes every rule: as written, ${h.adjusted.faults.join('; ')}` : `pinned by the author (split at ${tSplit.toFixed(2)} s across subject turn); passes every rule`,
                               faults: [], adjusted: h.adjusted, rejected: [], alternates: [], fill: (fl => ({ set: +fl.set.toFixed(2), subject: +fl.subj.toFixed(2), paper: +paperOf(h.cam, h.ts[1]).toFixed(2) }))(fillOf(h.cam, h.ids[1], h.ts[1])) }); }
              prev = { cam: h2.cam, establish: false, judge, line: h2.line, t1: s.t1, pinned: true }; prevLine = h2.line;
              return; } } }
        edit.push(s.pin.blend ? [+s.t0.toFixed(3), cam.name, { blend: s.pin.blend }] : [+s.t0.toFixed(3), cam.name]);
        explain.push({ t0: +s.t0.toFixed(2), t1: +s.t1.toFixed(2), idiom: 'pin', subject: s.who, beat: null, camera: cam.name, preset: cam.preset, made: false, pinned: true, exact: !!s.pin.exact,
                       line: line ? line.key : null, why: adjusted ? `pinned by the author; ${adjusted.from} adjusted (turned ${adjusted.dyaw} degrees, ${adjusted.dpitch} higher, ${adjusted.scale}x the view) ${faults.length ? 'to fewer faults (see faults)' : 'so it passes every rule'}: as written, ${adjusted.faults.join('; ')}`
                         : faults.length ? `pinned by the author (the rules would object ${faults.length} time${faults.length > 1 ? 's' : ''}: see faults)` : 'pinned by the author; passes every rule',
                       faults, adjusted, rejected: [], alternates: [], fill: (fl => ({ set: +fl.set.toFixed(2), subject: +fl.subj.toFixed(2), paper: +paperOf(cam, ts[1]).toFixed(2) }))(fillOf(cam, ids[1], ts[1])) });
        prev = { cam, establish: false, judge, line, t1: s.t1, pinned: true }; prevLine = line;
        return; }
      const queue0 = first ? first.slice() : candidates(s).filter(Boolean);
      // variety: true tries unused camera angles and fresh presets before repeating an already-used camera
      const queue = (o.variety && !first && edit.length) ? (() => {
        const used = new Set(edit.map(e => e[1])), recent = explain.slice(-2).map(e => e.preset);
        const rank = c => (used.has(c.name) ? 2 : 0) + (recent.includes(c.preset) ? 1 : 0);
        return queue0.map((c, i) => [c, rank(c), i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]).map(x => x[0]);
      })() : queue0;
      const tried = new Set(); const jumpOnly = [], cutOnly = [];   // first: the cascade's hold-on try, only those cameras
      // a shot of one person doing something (using, arrived, a gesture): of the idiom's own cameras that pass every rule, the
      // one that shows their face best (face share x face size), not merely the first in the list (tea 9.7-14.2 s at 507aa2a:
      // a medium opened up to take in the cat passed first, her face 8% of the frame and turning away, over the eye-level
      // front view, 15% and facing us; P64). The search round the subject still takes the first that passes
      const facePick = ['using', 'arrived', 'gesture'].includes(s.idiom) && s.who && W.actors[s.who] && PM.film.HAS_FACE.includes(W.actors[s.who].ch.kind), passers = [], backOnly = []; let pairHit = false, backNote = null;
      const faceScore = cam => ts.reduce((a, t) => a + (W.pose(s.who, t).off ? 0 : Math.max(0, PM.film.faceShare(W, s.who, t, cam.at(t))) * PM.film.faceSize(W, cam.at(t), s.who, t)), 0) / ts.length;
      // automatic coverage: when no camera the film offers or the idioms make passes, search round the subject itself:
      // every 15 degrees, three distances, two heights, cheapest checks first (the measured render then judges the pick)
      let searched = !!first;
      const searchRound = () => { searched = true; const tm = (s.t0 + s.t1) / 2, pair = s.pair && s.pair.length === 2;
        const preset = pair ? 'two_shot' : (['moving', 'arriving'].includes(s.idiom) ? 'wide' : 'medium'), who = pair ? s.pair : s.who;
        if (!who) return [];
        // a pair that no angle can hold together: the speaker alone, round them too
        if (pair && !s._single){ const solo = Object.assign({}, s, { pair: null, _single: true }); const r1 = searchFor(s, preset, who), r2 = searchFor(solo, 'medium', s.who); return [...r1, ...r2]; }
        return searchFor(s, preset, who); };
      const searchFor = (s, preset, who) => { const tm = (s.t0 + s.t1) / 2, pair = Array.isArray(who);
        const base = make(preset, { who }, `${pair ? who.join('_') : who}_base_${preset}`); if (!base) return [];
        const e0 = base.at(tm).e, out = [];
        // three distances round the subject, and two sized against the shot before (1.9 times closer or wider), so a near
        // angle that is the only clear one can still be a clean cut by changing size
        const pe = prev ? prev.cam.at(s.t0).e : null, ds = [e0 * .85, e0 * 1.25, e0 * 1.75, ...(pe ? [pe / 1.9, pe * 1.9] : [])];
        const ex = s.insert ? [...new Set(actionsIn(s).filter(x => x.a !== s.beat && x.a.do !== 'fly').flatMap(x => x.ids))].filter(id => id !== who) : extrasOf(s, who);   // an insert: its person, and whoever else gestures then                     // everyone in an action during the shot is taken in whole
        // a pair: the grid's 15-degree steps miss the narrow side-on window where two people facing each other both show
        // their faces (E16): the both-faces yaws join the grid
        const both = pair ? bothFaces(s, who[0], who[1], { yaws: true }) : [];
        const ctx = { preset, who, pair, ex, e0, pe, ds, both };
        for (const y of [...both, ...Array.from({ length: 24 }, (_, k) => 15 * k)]) for (const d of ds) for (const pitch of [16, 38]){ const c = gridCam(ctx, y, d, pitch); if (c) out.push(c); }
        return out; };
      // one camera of the search round the subject (ctx: who, preset, extras taken in whole), at a yaw, distance and height
      const gridCam = (ctx, y, d, pitch) => { const { preset, who, pair, ex } = ctx;
        const c = make(preset, Object.assign({ who, yaw: y, distance: d, pitch, avoid: false }, ex.length ? { include: ex } : {}), `${pair ? who.join('_') : who}_${preset}_g${y}_${Math.round(d)}_${pitch}${ex.length ? '_i' + ex.join('_') : ''}`);
        if (c){ c._variant = true; c._inc = false; c._grid = true; c._ctx = ctx; c._g = [y, d, pitch]; }
        return c; };
      // a camera's faults for this shot: the picture rules, then the cut's own (jump cut, the line, the pin after)
      const faultsOf = (cam, quick) => { const why = judge(cam, quick);
        why.push(...cutFaults(cam, false));
        return why; };
      const scoreOf = why => (why._quick ? 100 : 0) + why.length + why.reduce((a, w) => { const hit = RW.find(x => x.test(w)); return a + (hit ? hit.weight : (ruleWeight.get(w) || 0)); }, 0);
      const drain = () => { while (queue.length || (!searched && !passers.length)){ if (!queue.length){ queue.push(...searchRound()); if (!queue.length) break; continue; }
        const cam = queue.shift(); if (tried.has(cam.name)) continue; tried.add(cam.name);
        if (banned.has(cam.name)){ rejected.push({ camera: cam.name, why: 'measured: ' + ((o.reasons || {})[s.t0.toFixed(2) + '|' + cam.name] || 'too much blank paper') }); continue; }
        if (prev && cam === prev.cam){ rejected.push({ camera: cam.name, why: 'the camera of the shot before' }); continue; }
        if (forbid && forbid(cam)){ rejected.push({ camera: cam.name, why: 'left out: from it a later shot had no clean angle' }); continue; }
        const why = faultsOf(cam, !!cam._grid);
        // only the listener's back (E16): kept as the last choice before a least-bad one, and the explain row says so
        if (why.some(w => / back in a two-shot /.test(w))) pairHit = true;
        // a retried pair shot (plainFace) takes the first such camera, as the cut did before the rule (E16)
        if (why.length && why.every(w => / back in a two-shot /.test(w)) && plainFace.has(s.t0.toFixed(2))){ pick = cam; backNote = `passes every other rule; ${why.join('; ')}: both faces left a later shot with no clean angle`; break; }
        if (why.length && why.every(w => / back in a two-shot /.test(w))){ backOnly.push([cam, why]); rejected.push({ camera: cam.name, why: why.join('; ') }); continue; }
        if (!why.length){ if (!facePick || cam._grid){ pick = cam; break; } passers.push(cam); continue; }   // one person: look on through the idiom's own list
        // framing only (someone cut by the edge, a near prop, too far): the same angle wider or tighter, next in line
        if (cam.auto && !cam._variant && why.every(w => /frame edge|near prop|too far out| back in a two-shot /.test(w))){ const e0 = cam.at((s.t0 + s.t1) / 2).e;
          for (const [k, tag] of [[1.6, 'w'], [.7, 't']]){ const v = make(cam.preset, Object.assign({}, cam.params, { distance: e0 * k }), `${cam.name}_${tag}`.replace(/^auto_[a-z_]+?_/, ''));
            if (v){ v._variant = true; queue.unshift(v); } } }
        // someone beside the subject cut by the edge (a dog at the heels): the same angle opened up to take them in whole
        if (cam.auto && !cam._inc && why.every(w => /frame edge|near prop|too far out|out of the action| back in a two-shot /.test(w))){
          const cut = [...why.filter(w => /^cuts .* by the frame edge$/.test(w)).flatMap(w => w.replace(/^cuts | by the frame edge$/g, '').split(', ')), ...(why.missing || [])].filter(id => W.actors[id]);
          const v = cut.length && make(cam.preset, Object.assign({}, cam.params, { include: [...new Set([...(cam.params.include || []), ...cut])] }), `${cam.name}_inc`.replace(/^auto_[a-z_]+?_/, ''));
          if (v){ v._inc = true; v._variant = cam._variant; queue.unshift(v); } }
        if (why.length && why.every(w => /^only \d+ degrees/.test(w))) jumpOnly.push(cam);
        if (why.length && why.every(w => /^only \d+ degrees|^crosses the line/.test(w))) cutOnly.push(cam);   // clear but for the cut from the shot before: held on from there, it would pass (the cascade below)   // clear in every way but too close to the shot before
        rejected.push({ camera: cam.name, why: why.join('; ') });
        // when nothing passes, the picture rules outrank the style rules: in frame, then no paper and not too far, then the rest
        const score = scoreOf(why);   // picture rules, then the line, then the jump cut; a jump into a pin weighs like a picture rule (the pin cannot move: only this shot can avoid it)
        if (!best || score < best.score) best = { cam, score, why };
        scored.push({ cam, score });
      } };
      drain();
      if (!pick && passers.length){ pick = plainFace.has(s.t0.toFixed(2)) ? passers[0] : passers.map((c, i) => [c, faceScore(c), i]).sort((a, b) => b[1] - a[1] + 1e-9 * (a[2] - b[2]))[0][0];
        if (pick !== passers[0]) faceTurns.push(s.t0); }
      let note = backNote || 'passes every rule';
      // the only clear angle is too close to the shot before: film both with it (one shot, no jump cut), if it suits that shot too
      // the only clear angles are too close to the shot before: film both with one of them (one shot, no jump cut), if it
      // suits that shot too and does not jump-cut from the shot before that
      const holdTooLong = !!(o.max_hold && prev && edit.length && (s.t1 - edit[edit.length - 1][0]) > o.max_hold);
      if (!pick && jumpOnly.length && prev && !prev.establish && !prev.pinned && !holdTooLong && prev.judge){
        const ok = jumpOnly.find(c => prev.judge(c).length === 0 && (edit.length < 2 || (() => { const t = edit[edit.length - 1][0], pa = cams[edit[edit.length - 2][1]].at(t), na = c.at(t);
          return angleBetween(pa, na) >= o.angle || Math.max(pa.e / na.e, na.e / pa.e) >= (o.size_change || 1.8); })()));
        if (ok){ const last = explain[explain.length - 1]; edit[edit.length - 1][1] = ok.name; last.camera = ok.name; last.preset = ok.preset; last.made = !!ok.auto;
          last.t1 = +s.t1.toFixed(2); last.why += `; one camera through ${s.idiom} at ${s.t0.toFixed(1)} s (the only clear angles for it were too close to cut to)`;
          if (s === shots[shots.length - 1]){ last.subject = s.pair ? s.pair.join(' + ') : s.who; last.beat = s.beat ? s.beat.label : last.beat; }   // the last shot, merged into the one before: it passes the ending's rules, so the film ends on its person
          prev = Object.assign({}, prev, { cam: ok }); return; }
        s._mergeWhy = [`none of ${jumpOnly.length} near angles also suits the shot before`];
        // or film the shot before from another angle that passes its own rules (and does not jump-cut from the shot before
        // it, nor cross its line), far enough from one of the clear angles here to cut to it (tea: Nana sits down, then the
        // only clear angles for her line were 3 degrees from the sitting shot)
        const tp = edit[edit.length - 1][0], gone = new Set(((o.exclude || {})[(+tp).toFixed(2)]) || []);
        const apart = (a, b, t) => { const pa = a.at(t), na = b.at(t); return angleBetween(pa, na) >= o.angle || Math.max(pa.e / na.e, na.e / pa.e) >= (o.size_change || 1.8); };
        let tries = 0, alt = null, to = null;
        for (const c of Object.values(cams)){ if (c === prev.cam || gone.has(c.name) || jumpOnly.includes(c)) continue;
          const j = jumpOnly.find(j => apart(c, j, s.t0)); if (!j) continue;
          if (edit.length >= 2 && !apart(cams[edit[edit.length - 2][1]], c, tp)) continue;
          if (prev.line && sides[prev.line.key] && [tp, prev.t1].some(t => { const sd = sideOf(prev.line, c.at(t)); return sd && sd !== sides[prev.line.key]; })) continue;
          if (++tries > 300) break;
          if (prev.judge(c).length === 0){ alt = c; to = j; break; } }
        if (alt){ const last = explain[explain.length - 1]; edit[edit.length - 1][1] = alt.name; last.camera = alt.name; last.preset = alt.preset; last.made = !!alt.auto;
          last.why += `; re-filmed from another angle so the cut to ${s.idiom} at ${s.t0.toFixed(1)} s is not a jump cut`;
          prev = Object.assign({}, prev, { cam: alt }); pick = to; s._mergeWhy = null; } }
      // the same camera passes every picture rule for this action too: hold the shot, unless the fine search below finds a
      // new angle that passes (docs/gaps.md FIN4: demo-chars held one medium of Mira through Bo's and Lin's lines, 2.4-13.6 s,
      // because holding came before the finer search); a listener's back never beats holding, as before
      const canHold = !pick && prev && !prev.establish && !prev.pinned && !holdTooLong && !(forbid && forbid(prev.cam)) && judge(prev.cam).length === 0;
      if (pick && pairHit && !plainFace.has(s.t0.toFixed(2))) faceTurns.push(s.t0);   // both faces won over a listener's back: retried like E15 when a later shot is left least-bad
      if (!pick && !canHold && backOnly.length){ pick = backOnly[0][0]; note = `passes every other rule; ${backOnly[0][1].join('; ')}: no camera showed both faces`; }
      // coarse to fine (docs/gaps.md Z5): nothing passed after the idiom's cameras and the 15-degree grid round the subject.
      // The window between "far enough to clear the props" and "close enough not to be too far out" is often narrower than
      // the grid's steps (15 degrees, three distances, two heights), so the search goes finer, but only near the cameras
      // that came closest: the fine lattice of the same search (every 7.5 degrees; .6, .85, 1.1, 1.25, 1.75, 2.4 times the
      // base distance and the two against the shot before; heights 6, 16, 38, 60), each point ranked by how far it is from
      // the nearest of the k best grid cameras (judged in full: the quick stop scores a camera by its first fault only),
      // plus those cameras' wider/tighter variants the grid never made; at most N cameras, in that order. The
      // first that passes every rule is taken (a listener's back only, as before, beats a least-bad pick); the rules are
      // the same ones. Deterministic: ties go by rank, then lattice order. When nothing passes, the shot keeps the coarse
      // search's least-bad pick, its alternates and its rejected list, as if the fine search had not run
      // a later pass of the edit (a retried pair shot, a dropped insert) meets the same shot in the same situation again: the
      // same outcome, without searching again (a camera found is judged again all the same)
      const rkey = !pick && best ? JSON.stringify([s.t0, s.t1, s.idiom, s.who, s.pair, prev && prev.cam.name, line && line.key, line && sides[line.key], s.nextPin && s.nextPin.cam.name, plainFace.has(s.t0.toFixed(2)), [...banned], forbid ? forbid.key : null]) : null;
      if (rkey && !noFine && !(refined.has(rkey) && refined.get(rkey) === null)){
        const keep = { best, scored: scored.length, rejected: rejected.length, pairHit, jumpOnly: jumpOnly.length, backOnly: backOnly.length };
        const PL = [6, 16, 38, 60], K = 6, N = 120;
        if (refined.has(rkey)) queue.push(cams[refined.get(rkey)]); else {
        const seeds = scored.map((x, i) => [x, i]).filter(([x]) => x.cam._ctx).sort((a, b) => a[0].score - b[0].score || a[1] - b[1]).slice(0, 2 * K)
          .map(([x], i) => [x.cam, scoreOf(faultsOf(x.cam, false)), i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]).slice(0, K).map(([c]) => c);
        const yd = (a, b) => { const d = Math.abs(((a - b) % 360 + 360) % 360); return Math.min(d, 360 - d); };
        const pts = [];
        seeds.forEach((c, r) => { const [y, d, p] = c._g; pts.push([.5, r, pts.length, c._ctx, y, d * 1.6, p], [.5, r, pts.length + 1, c._ctx, y, d * .7, p]); });   // wider and tighter, as the idiom's cameras get
        for (const ctx of [...new Set(seeds.map(c => c._ctx))]){ const { e0, pe, both } = ctx, mine = seeds.map((c, r) => [c, r]).filter(([c]) => c._ctx === ctx);
          const ds = [e0 * .6, e0 * .85, e0 * 1.1, e0 * 1.25, e0 * 1.75, e0 * 2.4, ...(pe ? [pe / 1.9, pe * 1.9] : [])], coarse = new Set(ctx.ds);
          for (const y of [...both, ...Array.from({ length: 48 }, (_, k) => 7.5 * k)]) for (const d of ds) for (const p of PL){
            if ((both.includes(y) || y % 15 === 0) && coarse.has(d) && (p === 16 || p === 38)) continue;   // the coarse grid had it
            let m = Infinity, rr = 0;
            for (const [c, r] of mine){ const [sy, sd, sp] = c._g, v = yd(y, sy) / 7.5 + Math.abs(Math.log(d / sd)) / Math.log(1.25) + Math.abs(PL.indexOf(p) - PL.indexOf(sp)); if (v < m){ m = v; rr = r; } }
            pts.push([m, rr, pts.length, ctx, y, d, p]); } }
        // non-grid idiom seeds (follow, tracking, over_shoulder) also get a small local refinement (WD3: tea-time 2.4 s
        // auto_follow_nana_in80_high failed only too-far-out 22%; pitch -2 and 0.9x distance passes every rule)
        const idiomSeeds = scored.map((x, i) => [x, i]).filter(([x]) => x.cam.auto && !x.cam._ctx && !x.cam._variant && x.cam.params && x.cam.preset !== 'master')
          .sort((a, b) => a[0].score - b[0].score || a[1] - b[1]).slice(0, 6).map(([x]) => x.cam);
        for (const ic of idiomSeeds){ const tm = (s.t0 + s.t1) / 2, ca = ic.at(tm), e0 = ca.e, p0 = ca.pitch;
          for (const dy of [0, 7.5, -7.5]) for (const dp of [0, -2, -4, 4, -8]) for (const k of [.9, .92, .85, 1.1]){
            const prm = Object.assign({}, ic.params, { pitch: Math.max(6, Math.min(65, Math.round(p0 + dp))), distance: +(e0 * k).toFixed(2) });
            if (ic.params.yaw != null) prm.yaw = ic.params.yaw + dy; else if (dy && ic.params.turn != null) prm.turn = ic.params.turn + dy;
            const v = make(ic.preset, prm, `${ic.name}_r${dy}_${dp}_${Math.round(k * 100)}`.replace(/^auto_[a-z_]+?_/, ''));
            if (v){ v._variant = true; queue.push(v); } } }
        pts.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]);
        for (const [, , , ctx, y, d, p] of pts.slice(0, N)){ const c = gridCam(ctx, y, d, p); if (c) queue.push(c); } }
        drain();
        if (!pick && !canHold && backOnly.length > keep.backOnly){ pick = backOnly[keep.backOnly][0]; backNote = `passes every other rule; ${backOnly[keep.backOnly][1].join('; ')}: no camera showed both faces`; }
        refined.set(rkey, pick ? pick.name : null);
        if (pick) note = backNote || 'passes every rule';
        else { best = keep.best; scored.length = keep.scored; rejected.length = keep.rejected; pairHit = keep.pairHit; jumpOnly.length = keep.jumpOnly; backOnly.length = keep.backOnly; } }
      if (!pick && canHold){   // no good new angle, the fine search included: do not cut, hold the shot
        const last = explain[explain.length - 1]; last.t1 = +s.t1.toFixed(2); last.why += `; held on through ${s.idiom} at ${s.t0.toFixed(1)} s (no new angle passed every rule)`;
        return; }
      // a least-bad shot: the cameras it could hold on from, were the shot before filmed with them (the cascade below): those
      // clear but for the cut from the shot before, and the shot before's own camera wider, tighter or opened up to take in
      // this shot's people (never made: the camera of the shot before is passed over before its variants are)
      let hold = null;
      if (!pick && best){ hold = cutOnly.slice(0, 12);
        if (LOOK && prev && prev.cam.auto && !prev.establish && !prev.pinned){ const pc = prev.cam, e0 = pc.at(ts[1]).e, inc = [...new Set([...(s.pair || [s.who]), ...ids[1]])].filter(id => W.actors[id]);
          for (const [prm, tag] of [[{ distance: e0 * 1.6 }, 'w'], [{ distance: e0 * .7 }, 't'], [{ include: [...new Set([...(pc.params.include || []), ...inc])] }, 'inc']]){
            const v = make(pc.preset, Object.assign({}, pc.params, prm), `${pc.name}_${tag}`.replace(/^auto_[a-z_]+?_/, ''));
            if (v && v !== pc && !hold.includes(v) && judge(v).length === 0) hold.push(v); } } }
      s._hold = hold;
      if (!pick && best){ pick = best.cam; note = `nothing passed every rule; least bad: ${best.why.join('; ')}${s._mergeWhy ? `; not one camera with the shot before: ${s._mergeWhy.join('; ') || 'it would jump-cut from the shot before that'}` : ''}`; }
      if (!pick){ const any = candidates(s).filter(Boolean)[0];          // every camera turned down by the measured render: keep the first, and say so
        if (!any) throw Object.assign(new Error(`no camera can film ${s.idiom} at ${s.t0.toFixed(1)} s`), { tier: 'shot' });   // a shot problem, though its words read like lint (M6)
        pick = any; note = `nothing passed every rule; least bad: every camera was turned down by the measured render (${((o.reasons || {})[s.t0.toFixed(2) + '|' + any.name]) || 'blank paper'})`; }
      // a conversation over the listener's shoulder shows their back by design: say so (E16)
      if (s.idiom === 'conversation' && s.pair && pick.preset === 'over_shoulder'){ const sh = [].concat(pick.who || []).filter(id => s.pair.includes(id));
        if (sh.length) note += `; over ${sh[0]}'s shoulder: no two-shot showed both faces`; }
      if (line && sides[line.key] == null){ sides[line.key] = sideOf(line, pick.at((s.t0 + s.t1) / 2)) || null; sideDir[line.key] = line.dir; }
      if (line && line.key.startsWith('pair:') && ['conversation', 'speaker'].includes(s.idiom) && sides[line.key] != null) pairLocked.add(line.key);
      edit.push([+s.t0.toFixed(3), pick.name]);
      if (s.reestablish) note += '; re-establishing wider shot for visual rhythm';
      if (s.onAction) note += `; cut ${s.onAction.by} s into ${s.beat.who}'s ${s.beat.do} (cut on action, from ${s.onAction.from.toFixed(3)} s)`;
      explain.push({ t0: +s.t0.toFixed(2), t1: +s.t1.toFixed(2), idiom: s.idiom, subject: s.pair && ['two_shot', 'over_shoulder'].includes(pick.preset) ? s.pair.join(' + ') : s.who, beat: s.beat ? s.beat.label : null,
                     camera: pick.name, preset: pick.preset, made: !!pick.auto, line: line ? line.key : null, why: note, rejected: rejected.slice(0, 200),
                     // a least-bad pick: the next best, so the measured render can look at them in the same round (docs/gaps.md E13)
                     alternates: note.startsWith('nothing passed') ? scored.filter(x => x.cam !== pick).sort((a, b) => a.score - b.score).slice(0, 8).map(x => x.cam.name) : [],
                     fill: (fl => ({ set: +fl.set.toFixed(2), subject: +fl.subj.toFixed(2), paper: +paperOf(pick, ts[1]).toFixed(2) }))(fillOf(pick, ids[1], ts[1])) });
      prev = { cam: pick, establish: s.idiom === 'establish', judge, line, t1: s.t1, leastBad: note.startsWith('nothing passed') }; prevLine = line;
    };
    // the cascade (docs/gaps.md Z5c): a shot left least bad, though an EARLIER shot's camera is what left it no clean
    // angle (the side of the line it set, a camera to hold on, a jump cut). The previous 1-2 shots are planned again, one
    // at a time (the nearest first): first with only the cameras this shot could hold on from (s._hold), then with the
    // camera it took left out together with every camera a cut would count as the same angle (within `angle` degrees,
    // under 1.8x the size); each time the shots after it up to this one are planned again (without the fine search,
    // which bounds the cost; a try turned down is remembered across the edit's passes). The change is kept only when the least-bad count drops and no shot settles for a
    // listener's back that did not before; otherwise everything is put back as it was (the snapshot before each shot).
    // Deterministic; no rule changed
    const lbRows = () => explain.reduce((a, r) => a + (r.why.startsWith('nothing passed') ? 1 : 0), 0);
    const backRows = () => explain.reduce((a, r) => a + (r.why.startsWith('passes every other rule') ? 1 : 0), 0);
    const snap = () => ({ sides: Object.assign({}, sides), sideDir: Object.assign({}, sideDir), explain: explain.map(r => Object.assign({}, r)),
                          edit: edit.map(e => e.slice()), prev, prevLine, faceTurns: faceTurns.length, merge: shots.map(x => x._mergeWhy) });
    const restore = z => { sides = Object.assign({}, z.sides); sideDir = Object.assign({}, z.sideDir); explain = z.explain.map(r => Object.assign({}, r));
      edit = z.edit.map(e => e.slice()); prev = z.prev; prevLine = z.prevLine; faceTurns.length = z.faceTurns; shots.forEach((x, k) => { x._mergeWhy = z.merge[k]; }); };
    const snaps = [];
    for (let i = 0; i < shots.length; i++){
      snaps[i] = snap(); const n0 = lbRows(); planShot(shots[i], null);
      if (!LOOK || shots[i].pin || lbRows() <= n0) continue;
      const after = snap(), nAfter = lbRows(), bAfter = backRows(), hold0 = shots[i]._hold;   // a try re-plans this shot too: its hold-on cameras as first planned
      for (let back = 1; back <= LOOK; back++){
        const j = i - back; if (j < 1) break;                                 // never the opening view
        if (shots[j].pin) break;                                              // the author's pin stays, and so does what came before it
        const cut = snaps[j + 1].edit.filter(e => e[0] <= shots[j].t0 + 1e-3).pop(); if (!cut) continue;
        const sj = shots[j], tm = (sj.t0 + sj.t1) / 2, was = cams[cut[1]].at(tm);
        const same = c => { if (c.name === cut[1]) return true; const a = c.at(tm); return angleBetween(a, was) < o.angle && Math.max(a.e / was.e, was.e / a.e) < (o.size_change || 1.8); };
        const hold = hold0 && hold0.length ? hold0 : null, holds = new Set((hold || []).map(c => c.name));
        const tries = [...(hold ? [Object.assign(c => !holds.has(c.name), { key: 'hold:' + [...holds].join(','), first: hold })] : []), ...(back === 1 ? [Object.assign(same, { key: 'angle:' + cut[1] })] : [])];   // another angle: the shot just before only (two back cleared none, at twice the cost)
        let ok = false;
        for (const forbid of tries){
          const tkey = JSON.stringify([shots.slice(j, i + 1).map(x => [x.t0, x.t1, x.idiom, x.who]), forbid.key, snaps[j].prev && snaps[j].prev.cam.name, snaps[j].sides, snaps[j].edit.slice(-2), [...plainFace]]);
          if (turnedDown.has(tkey)) continue;
          const kept = snaps.slice(j, i + 1);
          restore(snaps[j]);
          // a try judges at most TRY_NEW cameras not judged before (the picture rules are remembered per shot): one that
          // would search far afield is turned down unfinished (cost bound: page boot <= 1.2x, docs/gaps.md Z5c)
          let done = true; budget = TRY_NEW;
          try { for (let k = j; k <= i; k++){ if (k > j) snaps[k] = snap(); planShot(shots[k], k === j ? forbid : null, k === j ? forbid.first : null, true); } }
          catch (e){ if (e !== OVER) throw e; done = false; } finally { budget = null; }
          if (done && lbRows() < nAfter && backRows() <= bAfter){
            const row = explain.filter(r => r.t0 <= +sj.t0.toFixed(2) + 1e-6).pop();
            if (row) row.why += forbid.first ? `; held on so the shot at ${shots[i].t0.toFixed(1)} s has a clean angle (from ${cut[1]} it had none)` : `; not ${cut[1]}: from there the shot at ${shots[i].t0.toFixed(1)} s had no clean angle`;
            ok = true; break; }
          turnedDown.add(tkey); snaps.splice(j, kept.length, ...kept); restore(after); }
        if (ok) break; }
    }
    // every named gesture, against the camera the cut shows at its peak (a shot held on through the next one included)
    const talking = (t0, t1) => W.steps.some(st => st.r.do === 'say' && st.start < t1 && st.end > t0);   // a line owns its shot: no insert in it
    for (const a of acts.filter(a => ['wave', 'point'].includes(a.do) && PM.film.HAS_FACE.includes(W.actors[a.who].ch.kind))){
      const t = peakOf(a), k = edit.findIndex((e, j) => t >= e[0] && (j + 1 === edit.length || t < edit[j + 1][0])); if (k < 0) continue;
      const s = shots.find(x => t >= x.t0 && t < x.t1); if (!s || s.insert || s.idiom === 'establish' || talking(Math.max(s.t0, a.t0), Math.min(s.t1, a.t1))) continue;
      if (!o.hand && !noIns.has(a) && reachOf(cams[edit[k][1]], a, t) < HAND_MIN && !inserts.some(x => x[0] === s)) inserts.push([s, a]); }
    const failed = applied.filter(a => explain.some(r => r.idiom === 'insert' && r.beat === a.label && r.why.startsWith('nothing passed')));
    if (!inserts.length && !failed.length){
      const bad = explain.filter(r => r.why.startsWith('nothing passed')).map(r => r.t0), n = bad.length;
      if (!bestRun || n < bestRun.n) bestRun = { n, edit, explain };
      const before = n ? faceTurns.filter(t => t < bad[0] - 1e-6 && !plainFace.has(t.toFixed(2))) : [];
      if (before.length && pass < 3){ plainFace.add(before[before.length - 1].toFixed(2)); continue; }
      edit = bestRun.edit; explain = bestRun.explain; break; }
    if (pass === 3) break;
    if (failed.length){ failed.forEach(a => noIns.add(a)); shots.splice(0, shots.length, ...shots0);   // start again from the shots before any insert
      inserts.length = 0; for (const a of applied.filter(a => !noIns.has(a))){ const t = peakOf(a), s = shots.find(x => t >= x.t0 && t < x.t1); if (s) inserts.push([s, a]); }
      applied.length = 0; }
    for (const [s, a] of inserts){ const i = shots.indexOf(s); if (i < 0) continue; const m = o.min_shot + 1e-3; applied.push(a);
      let i0 = Math.max(s.t0, a.t0), i1 = Math.min(s.t1, Math.max(a.t1, i0 + m + 1e-3));
      if (i1 - i0 < m) i0 = Math.max(s.t0, i1 - m - 1e-3);
      if (i1 - i0 < m) continue;                                          // the shot is too short to hold an insert
      if (i0 - s.t0 < m) i0 = s.t0; if (s.t1 - i1 < m) i1 = s.t1;
      const ins = { t0: i0, t1: i1, idiom: 'insert', who: a.who, beat: a, prefer: ['medium', 'closeup'], insert: true, ending: s.ending && i1 === s.t1 };
      const pieces = [...(i0 > s.t0 ? [Object.assign({}, s, { t1: i0, ending: false })] : []), ins, ...(i1 < s.t1 ? [Object.assign({}, s, { t0: i1 })] : [])];
      shots.splice(i, 1, ...pieces); }
    }
    return { edit, explain, made, madeCams };
  }
  PM.autoEdit.builtFor = builtFor;
})();
