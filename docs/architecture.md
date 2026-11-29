# praisonai-motion film engine: architecture and contracts (16 Nov 2026)

Goal: anyone can make a whole film (any characters, any environments, many camera angles) from ONE YAML file, and
anyone can extend the engine by DROPPING IN ONE FILE. The core renderer (`src/engine.js`) stays
self-contained.

```
film.yaml ──► bin/film (Python: load, merge library, validate, compile to JSON)
                 │
                 ▼
        generated page: core.js + src/*.js + every plugin file + the compiled spec
                 │   window.__seek(edit | 'cam:NAME', t)   (pure function of t)
                 ▼
        bin/render / auto-video `motion scene render`  ──► MP4, stills, contact sheet
```

## 1. Plugins: one file each, found by folder

| Folder | Registers | One file = |
|---|---|---|
| `src/kinds/` | `PM.define('kind', NAME, {...})` | a body rig: `human`, `dog`, `cat`, `bird`, `robot`, ... |
| `src/props/` | `PM.define('prop', NAME, {...})` | a thing in the world: `house`, `tree`, `bench`, `table`, `car`, ... |
| `src/sets/` | `PM.define('ground', NAME, {...})` | a floor or terrain: `grass`, `street`, `floor`, `sand`, ... |
| `src/actions/` | `PM.define('action', NAME, {...})` | something an actor does: `walk`, `sit`, `wave`, `say`, `give`, ... |
| `src/cameras/` | `PM.define('camera', NAME, {...})` | a camera preset: `master`, `follow`, `closeup`, `two_shot`, `over_shoulder`, ... |
| `library/characters/*.yaml` | (data) | a ready-made character anyone can cast by name |
| `library/sets/*.yaml` | (data) | a ready-made environment (ground + placed props) |
| `src/parts/<folder>/` | `PM.define('part', NAME, {...})` | a hairstyle or accessory (section 5.4) |
| `styles/<name>/` (+ user dir / Python `entry_points`) | `PM.define('style', NAME, {...})` | a modular Visual Style Pack (see [styles.md](styles.md)): `PM.draw` dispatch (`src/draw.js`), 6-slot runtime (`src/style.js`), optional deterministic 2D canvas post-stage (`src/canvas.js`) |
| `library/palettes`, `styles`, `outfits`, `pools`, `species` | (data) | colour names and themes, body styles, outfits, seed choices, animals (section 7) |

`bin/film` puts every `*.js` file in those folders (sorted) into the page after `src/registry.js`, then any
`plugins: [path.js]` the film lists. A film project can therefore add its own prop without touching the package.
A name defined twice is an error that names both files.

`src/registry.js` owns `PM` (`window.PM`): `PM.define(type, name, def)`, `PM.get(type, name)` (an unknown name
throws, listing the known ones), `PM.list(type)`. Every def may carry `params` (defaults, merged with what YAML
gives) and `doc` (one line, shown by `bin/film list`).

## 2. Contracts between the parts

### 2.1 A kind (body rig) draws a pose
```js
PM.define('kind', 'human', {
  params: {height: 1, build: 'average', age: 'adult', skin: '#f6c9a4', hair: {style: 'short', color: '#5a3a28'},
           top: {style: 'tshirt', color: 'blush'}, bottom: {style: 'trousers', color: '#465a92'}, shoes: '#2a2420',
           extras: []},
  stride: 9,                       // units per gait CYCLE (two steps): phase = distance / stride * 2π (see §2.7 notes)
  draw(pose, look, ctx) { return {box, svg, shadowPts}; },   // one byDepth part; limbs sorted inside
  anchors(pose, look) { return {hand_r:[x,y,z], hand_l, head, eye, chest, feet}; },
});
```
The **pose vocabulary** (the compiler sets these; a kind honours the ones it can and ignores the rest):

| key | meaning |
|---|---|
| `x, y, h` | position on the ground, heading (radians) |
| `phase, walk, run` | gait phase (from distance) and 0..1 blends |
| `sit, seatZ` | 0..1 blend to sitting, seat height |
| `reach, target` | right hand toward `[x,y,z]` |
| `hold, held` | right hand at the chest carrying `held` (a prop name or a draw function) |
| `give, giveTo` | arm out toward another actor's hand |
| `wave, point, pointAt` | left-arm wave; right-arm point at `[x,y,z]` |
| `talk` | 0..1: mouth moves, small hand gestures |
| `blink, breathe, moodW, mood` | set by `src/life/` (§6): eyes shut 0..1, chest -1..1, mood weights and the strongest mood |
| `squash` | > 0 crouch (hips drop), < 0 stretch: `jump anticipate:/squash:`, `sit dip:`, `keys` (§6) |
| `nod, lookAt` | head nod; head turns toward `[x,y,z]` (body keeps `h`) |
| `jump` | height off the ground |
| `t` | film time (for cyclic motion only) |

### 2.2 A prop draws itself from params and animated state
```js
PM.define('prop', 'mailbox', {
  params: {color: 'tomato'},
  state: {door: 0, flag: 1, letter: 1},          // keys actions can tween ('open mailbox' -> door 0..1)
  size: [14, 12, 41],                            // footprint + height, for placement and the cutaway
  build(p, st, ctx) { return {parts: [{id, box, svg}], shadowPts: [[...], ...]}; },  // in local coords at p.at, p.h
  anchors(p, st) { return {front: [...], letter: [...], door: [...]}; },             // in world coords
});
```
`ctx` gives the set's `base` (ground z), the palette, and the current `view` ({yaw, pitch}) for props that show or
hide faces. Interior walls are props with `cutaway: true`: the compiler hides a cutaway part when it stands between
the camera and the shot's subject.

### 2.3 A ground
`PM.define('ground', 'grass', {params, draw(set, st, ctx) -> svg})`: flat pieces (lawn, road, rug, paths) drawn
under everything.

### 2.4 An action turns blocking into poses and prop state
```js
PM.define('action', 'walk', {
  params: {speed: 12},
  // plan once (before playback): path, duration; may read anchors and other actors' planned positions
  plan(step, world) { return {dur, ...}; },
  // apply at local time u (seconds since the step started), writing into the actor's pose and/or prop state
  apply(plan, u, pose, world) { },
});
```
Actions run in time order per actor; a step starts `at:` a time, or `after:` another step (default: after the
actor's previous step). Poses persist between steps (a door left open stays open).

### 2.5 A camera preset computes keys from the world
```js
PM.define('camera', 'over_shoulder', {
  params: {who: null, at: null, side: 'right', e: 26},
  keys(cfg, world) { return [{t, yaw, pitch, c, e}, ...]; },   // or a function of t: at(t) -> {yaw, pitch, c, e}
});
```
`world` exposes each actor's position/heading over time, the anchors, and the set bounds, so a preset frames the
right thing at every moment. Raw `keys:` in YAML still work (camera.js).

### 2.6 The edit
`edit: auto` (cut on action beats; keep the camera on one side of the line of action (the 180-degree rule); at
least 30 degrees between consecutive angles; a shot at least ~1.5 s) or an explicit list `[[0, wide], [2.2,
follow], ...]`. Several edits may be named (`edits: {film: ..., cut: ...}`); `cam:NAME` is always available.

### 2.7 The two calls the film compiler makes (agreed 16 Nov 2026, binding on all lanes)

`bin/film` merges library YAML in Python first, so both calls normally get a FULL spec (no `from:` left); if a spec
still has `from:`, they resolve it from the `library` argument or `window.__LIBRARY`.

```js
PM.character(spec, library?) -> actor {
  name, kind /* def name */, look /* merged params */, stride, height,
  draw(pose, ctx) -> {box, svg, shadowPts},            // ctx = {base, view: {yaw, pitch}, t}
  anchors(pose)   -> {hand_r, hand_l, head, eye, chest, feet},   // world coords
}
PM.buildSet(spec, library?) -> set {
  base, bounds: [x0, y0, x1, y1], center: [x, y, z], size,
  drawGround(ctx) -> svg,
  props: [inst],                                         // the film may append its own before calling (spec.props)
  // helpers built on props (the compiler may use them or work per instance):
  draw(states, ctx) -> {ground, parts, shadows},         // states = {propId: state}
  anchors(states)   -> {'propId.anchor': [x, y, z]},
  cutaway(view, focus) -> Set of part ids to hide,
}
inst = { id, type, at, h, size, cutaway /* bool */, state /* copy of def.state */,
         build(state, ctx) -> {parts: [{id, box, svg}], shadowPts: [[...], ...]},
         anchors(state) -> {name: [x, y, z]} }           // world coords
```
`spec` for a set: a library name, or `{ground: NAME | {type, ...params}, bounds: [x0,y0,x1,y1], base: 3, props:
[{id, type, at: [x, y], h, ...params}]}`. Library files: `library/characters/NAME.yaml` = `{kind, ...params, doc}`;
`library/sets/NAME.yaml` = `{ground, bounds, base, props, doc}`.

### 2.7 notes (16 Nov 2026, recorded by the FILM lane from the CAST and SETS lanes)

CAST (`PM.character`, `src/kinds/_cast.js`):
- Gait: `phase = distance / actor.stride * 2π` (one cycle = two steps; §2.1's comment said "per step" and is corrected).
  Running uses a longer stride: integrate with `actor.strideOf(pose)`. `actor.speed` is the kind's natural walking speed.
- The ground under an actor is `ctx.base + pose.z`. `anchors(pose, ctx?)` reuses the last `ctx.base` given to `draw`
  unless ctx is passed (the compiler always passes it).
- `held` may be a draw function `(c, h) -> svg`, or a prop name drawn through `ctx.drawHeld(name, at, h)`; otherwise a
  small parcel. Held props are drawn at the film's scale.
- Extra anchors: `mouth`, `hip`, `top`, `foot_l`/`foot_r` (human, robot), `paw_*` (dog, cat); for animals `hand_r` is the
  mouth. Each kind lists the pose keys it honours in `def.poses`: dog and cat have no `point`; the bird has `fly`
  (with its height in `pose.z`).
- Moods: `happy | neutral | sad | surprised` (`pose.mood` or the look). `seed: N` gives a complete look.
- Humans sit only on a seat (`seatZ`); there is no floor sitting.

SETS (`PM.buildSet`, `src/sets/_build.js`; 42 props, 7 library sets):
- Ground-level parts (rug, road paint, pond, light pools) come back with `flat: true`: drawn with the ground, never
  depth-sorted, never in the way.
- `atop: 'counter'` stacks a prop on another prop's top (not `on:`, which YAML 1.1 reads as true). Switch states are
  called `power`, never `on`. `p.z` is the height a prop is placed at.
- Pavements are raised 1 unit: actors standing on one are lifted (`pose.z`) or they sink.
- Extras beyond §2.7: `state0()`, `render(states, ctx, extra)`, a `clip` outline for shadows; a cutaway wall (a part
  with a `normal`) shows as its low `cut` stub when hidden.
- Every prop's state keys and anchors are listed by `PM.catalog()` (`bin/film list`, docs/film-reference.md).

FILM (`src/stage.js`, `src/edit.js`, `bin/film`):
- A step's `at:` is its start time when it is a number; for `look`, `point` and `reach` a name or point is the place.
- `walk`, `sit`, `follow`, `enter`, `exit` route round every non-flat prop part below head height (awnings and roofs
  20+ units up do not block feet); a gap narrower than the walker still lets them reach a named spot in it.
- Facing, pointing at or talking to a prop aims at its middle (`W.focus`), never at its ground spot.
- A camera never draws a part whose middle is behind it (2.5 framings + 12 units in front of its subject), and presets
  with a subject swing to the nearest clear angle when a solid part would hide that subject.
- Entrances and exits from a side happen ON the board's edge (the edge point with the shortest clear walk); nothing is
  drawn on the paper beyond the board, and nobody fades unless the film asks (`fade:`).
- No blank paper (owner, 16 Nov 2026): the scene draws a sky, and the set's own ground plugin again over a wider area
  (pattern and all; a street paved all round with every `road` prop drawn on far past the set; a `floor` set on a
  lawn), clipped to outside the set and below a horizon 1.1 set-widths behind the set's middle, with a thin haze. Cameras with a subject keep their
  view centre over the board (`inward`). The automatic edit refuses a shot with blank paper, MEASURED on the rendered frame by `bin/film` (paper turned magenta and counted at the
  shot's start, middle and end; cameras that fail are excluded per shot and the cut is made again), and a shot whose
  subject's face is hidden behind another actor.
- Actors do not route round each other; `check` reports two actors in one spot.

## 3. The film YAML (what a person writes)

```yaml
title: Mira's letter
size: 16x9
duration: auto              # or seconds; auto = end of the last action + 1 s
set: garden                 # a library set, or {ground: grass, props: [...]}
props:                      # placed in addition to the set's own
  - {id: box, type: mailbox, at: [145, 40], h: 0}
cast:
  mira: {from: mira}                        # a library character
  rex:  {kind: dog, color: '#c98a4b'}        # or described here
action:
  - {who: mira, do: walk, to: box.front}
  - {who: mira, do: open, what: box.door}
  - {who: mira, do: take, what: box.letter}
  - {who: mira, do: wave, dur: 1.5}
  - {who: rex, do: follow, target: mira, at: 0}
cameras:
  wide: {preset: master}
  main: {preset: follow, who: mira}
  low:  {preset: low, who: mira}
  ots:  {preset: over_shoulder, who: mira, at: box}
edits:
  cut: auto
light: {az: 105, world: true}
```

## 3b. Camera composition (camera lane, 18 Nov 2026)

The author controls where the camera stands, how big the subject is and where it sits in the frame; the
automatic edit fills in the rest under the same rules. Every piece is its own file, so one more of each is one
more file. Films that do not use these keys cut and draw exactly as before (tests/reference_cams.json holds the
frames of the four bundled films at ff33ee8; `test_cams_old_films_unchanged_without_the_new_keys`).

| What | Where | YAML |
|---|---|---|
| Named shot sizes | `src/sizes/*.js` (`PM.define('size', name, {params: {e, k, frames}})`), helper `src/cameras/_sizes.js` (`PM.film.SIZES`, `PM.film.size`) | `size: MCU` on any one-actor preset (closeup, medium, eye_level, follow, low, reverse, wide, tracking; dolly_in: where it ends) |
| Screen composer | `src/cameras/_compose.js` (`PM.film.composeAt`, `placeOnScreen`) | `screen: [x, y]` (-1..1, thirds ±0.33), `lead: true`, `deadzone: 0.2`, `headroom: 0.08` on any camera |
| Conversation thirds | `src/edit.js` (option) | `edits: {cut: {auto: true, thirds: true}}`: the first of the pair (cast order) keeps the left third |
| Pins | `src/cameras/_pins.js` (`PM.film.pins`) | `pin: [[6.0, ots], {at: 14, preset: crane, who: rex}, {at: STEP_ID, size: CU, who: mira, dur: 2, blend: 1}]` |
| Cut on action | `src/edit.js` (option) | `cut_on_action: 0.3` |
| Camera effects | `src/camfx/*.js` (`PM.define('camfx', name, {params, value, prepare?, apply})`), glue `src/camfx/_camfx.js` | `shake: 1`, `impulse: [{on: rex.jump}]`, `roll: 8` on any camera |
| Blends | `src/cameras/_blend.js` (`PM.film.blendCamera`, `swingOf`, `applyBlends`) | `[t, cam, {blend: 1.2}]` in a hand edit; `blend:` on a pin |
| Rail camera | `src/cameras/rail.js` | `{preset: rail, path: [gate.front, bench, [140, 60]], look: mira, from: 3, to: 9}` |
| Director styles | `library/directors/*.yaml` (data), `src/cameras/_styles.js` | `edits: {cut: {auto: true, style: documentary}}` |

How a camera is made (`makeCamera` in `src/stage.js`): the preset's keys (a size replaces the framing of
`onActor` through `PM.film.sized`) → the inward slide over the board → the composer (`screen`, `lead`,
`deadzone`, `headroom`: the subject is the preset's own centre before the slide, the frame moves through the
camera's basis R and U so the subject's projection lands exactly on its place) → `include:` → the camera
effects in name order → memoised. A camera's `frames` is its size's band, which the edit's in-frame rule reads.

Contracts:
- A size is `{e, k, frames, order}`: half the framed box in actor heights, the height framed at the centre (0 feet,
  1 top of head), the band kept in frame, its place from widest to tightest. Names are case-blind (`MCU`, `mcu`).
- A camera effect is `apply(c, t, p, ctx) -> c` on `{yaw, pitch, c, e, roll?}`, a pure function of t (seeded
  hashes: `PM.film.noise(key, x)`), with an optional `prepare(p, W, ctx)` run once (resolve event names). The
  YAML key is its name; a number sets its `value` param; `list: true` takes a list.
- Roll is drawn, not projected: `#art` gets `rotate` round the frame centre and the scale `PM.film.rollScale`
  that covers the frame (measured: 0 px of page at 8 and -12 degrees). The edit's geometric rules judge the
  unrolled frame (docs/gaps.md C5g), so roll is for the author's cameras.
- A pin is never replaced, held, merged or re-filmed. Line sides are taken from the pins first; the shot before a
  pin is judged against it (no jump cut, and a blend into it under the turn rule); the pin's own faults are listed
  in the explanation's `faults` and printed by `check --explain-edit`; the measured pass skips it.
- A blend is a camera of its own, `blend_<row>_<from>_<to>`; the turn rule (`PM.film.SWING`, 60 degrees a
  second, the edit's ceiling) refuses a faster one with the length that would pass.
- The demo is `films/demo-cams.yaml`: a pinned over-the-shoulder on the left third inside a thirds cut; a hand edit with a rail move (shake 0.5), a 3.3 s blend into an MCU on the right third, and a low LS of
  Rex with an impulse on his jump and a 6 degree roll.

## 4. Tests and rendering rules

- Every plugin is loaded and exercised by tests (a sheet page that draws every prop, kind, action and preset): no
  page errors, deterministic pixels (same t twice gives the same frame), no NaN in any SVG path.
- The original hand-written pages (`scenes/sorter`, `scenes/miras-letter`) keep their reference hashes.
- At most 3 renders machine-wide (auto-video house rule). Develop with stills; full MP4s one at a time.

## 5. Locations and worlds (18 Nov 2026, the worlds lane)

A location in a few lines of YAML: "a kitchen at night in the rain" is

```yaml
set: {gen: kitchen, seed: 4, size: medium}          # a room built from library/recipes/kitchen.yaml
env: {time: night, weather: rain, season: autumn, wind: .3}
backdrop: skyline                                    # or auto: from the ground
cast:
  nana: {from: nana-rose, at: room.inside}
action:
  - {who: nana, do: walk, to: mark.C}                # the set's own named places
  - {who: nana, do: sit, on: mark.B}
```

Every piece is its own module, and one more of anything is one more file:

| What | Where | One more = |
|---|---|---|
| time / weather / season presets | `src/env/NAME.js`, `PM.define('env', NAME, {slot, sky, haze, sun, grade, lamps, ...hooks})`; engine `src/env/_env.js` | one file (or a film `plugins:` .js) |
| backdrops | `src/backdrops/NAME.js`, `PM.define('backdrop', NAME, {grounds, params, bands(p)})`; engine `_backdrop.js` | one file |
| marks | `marks:` in a set (every library set has some); `src/marks/marks.js` | a line in the set |
| placement in words | `place:` on a prop; solved by `src/layout/place.py` | (a key, not a plugin) |
| generators | `src/generators/NAME.py` (`NAME, DOC, PARAMS, CHOICES, generate(params, rng, recipe)`) + optional `library/recipes/NAME.yaml` | one file (+ recipe), or a film's `.py` plugin with `KIND = 'generator'` |
| dressing rules | `src/dress/NAME.py` (`NAME, DOC, apply(props, ctx)`) | one file, or a film's `.py` plugin with `KIND = 'dress'` |
| screenplays | `src/importers/fountain.py` (`bin/film from-script`) | another importer file |

The Python side lives in `src/layout/worlds.py` (schema, reference, expansion), so `bin/film` only calls into it.

### 5.1 The order a set is made in (Python, before the page)

`bin/film` (Film.expand): library `from:` merged → `gen:` runs its generator (seeded: `random.Random("NAME:SEED")`) →
the film's `props:` merged → every `place:` solved into `at`/`h` (src/layout/place.py; an optional recipe piece that does
not fit is left out) → `dress:` rules add their props where they fit → the plain set goes to the page. The validator and
the page never see a `gen`, `place` or `dress` key: they check plain coordinates, as if written by hand.
`bin/film expand FILM.yaml` prints that plain YAML (it checks the same) to freeze and edit.

Placement (`place: {against, near, face, middle, side, gap, in}`) asks the plugins themselves for each prop's size and
anchors (one page, cached), tries candidates best first, and keeps the first that is inside the room (or the set), clear
of every earlier prop by `gap`, out of the doorway, and leaves every prop reachable from the door for a person as wide as
the engine routes them (film.walkRadius, 6.5 units; walls hold them off too): a flood fill on a 2-unit grid, a prop
reachable by its front or any side. When nothing fits it says how many it tried and what each hit, on the prop's line.

### 5.2 The env at draw time (JS, a pure function of t)

`src/stage.js` has a few guarded hooks, each `if (W.env)` / `if (W.backdrop)` / `if (PM.Marks)`, so a film without the
keys draws byte-identical frames (tests/films/worlds-old-films.json: tea-time, park-day, street-corner, miras-letter
hashed from ff33ee8):
- buildWorld: `PM.Env.make(spec.env)` merges the presets (time, then season, then weather) and colours the set
  (`prepareSet`: leaves and grass that give no colour); after the props, `E.world(W)` turns lamps on (dusk, night) and
  finds rooms (indoors) and roofs (no rain under them). `PM.Backdrop.make(spec.backdrop, W)`.
- worldAround: the env's sky and haze replace the fixed ones; stars; the backdrop's bands drawn on the horizon.
- drawScene: wind shears trees and bushes about their trunk; the frame is composed by `E.compose`: the sky ungraded;
  the scene under an SVG colour matrix (`feColorMatrix`, a hue shift: blue outside at night; inside a room at night or dusk the
  `inside_dark` grade, with the warm lit grade through a mask that falls off round each lit lamp, and a key light on people (W26));
  three filter classes (in, out, body: snow's lighter tops never on a person's clothes); lamp pools and halos and
  window glass drawn ungraded right after their part (so a person in front still covers them); rain or snow behind and
  in front of the set; fog over all. The measured face check's solo render takes the same filter as the frame.
- compile: `light.az` from the env unless the film gives `light:`. Marks: `PM.Marks.rewrite` before planning,
  `PM.Marks.check` after (more actors on a mark at once than its capacity is a problem on the late one's line).

Every particle (rain, flake, leaf, puddle ring, star) is a seeded hash of its index and its fall number: the same t
draws the same frame. A backdrop's band is a share of the frame's height and a screen column an azimuth (0.9 rad across
the frame): far scenery keeps its size whatever the camera's distance and slides by the angle the camera turns. Under
the tests' sky probe the bands paint as sky (they are the far world above the horizon); `test_worlds_backdrop_fills...`
bounds them to 8-60% of what is above the horizon in a low shot.

### 5.3 What it cannot do yet

See docs/gaps.md rows W1-W8: interiors hide their own horizon at low angles (it shows from outside the room or from
high), snow's "tops" are the lit faces (a luminance curve, not the face's normal), the Fountain reader takes one scene
per film, the street generator puts shops on one side.

## 6. Life and looks (lane L, 18 Nov 2026)

Two more plugin types make a character feel alive and let a film choose how it is drawn, without touching the frozen
core or any kind, prop or action: one file each, found by folder like the rest (`bin/film` puts every folder of `src/`
on the page by itself, after the five above).

| Folder | Registers | One file = |
|---|---|---|
| `src/life/` | `PM.define('life', NAME, {params, scalar, auto?, prepare(cfg, A), apply(state, pose, t, F)})` | a small motion laid over the actions: `blink`, `breathe`, `mood` |
| `src/looks/` | `PM.define('look', NAME, {params: {twos, boil, fps, wobble, palette}, svg?, after?})` | a way of drawing the whole film: `storybook`, `crisp` |
| `src/ease.js` | `PM.easeOf(name | cfg)` = `PM.film.easeOf` | how a motion moves from start to end |

**Life** (`src/life/_life.js`). After the action is planned, `PM.compile` calls `PM.life.prepare(W, spec, prob)`: for
each actor it lays the cast member's `life:` over the film's `life:` and runs each life plugin's `prepare` once (blink
times hashed from actor and index; head turns found on the poses without life; a say's mood segments). It then installs
`W._life`, which `fold()` runs after every step at every t, per actor on the board. So a frame is still a pure function
of t, and an actor without life is never touched. New pose keys (§2.1): `blink` 0..1 (the face squashes the eye, then
draws a lid), `breathe` -1..1 times amount (the biped's torso lengthens a little), `moodW` {happy, neutral, sad,
surprised} (the face blends its per-mood numbers: eye size, brow height and tilt, mouth width, opening, smile) and
`mood` (the strongest), `squash` (> 0 crouch: hips drop, body leans in; < 0 stretch: the torso lengthens; set by
`jump anticipate:/squash:`, `sit dip:` and `keys`). A life plugin may switch itself on (`auto(A)`): `mood` does for anyone
given a `say ... mood_in:`.

**Eases** (`src/ease.js`). `linear`, `smooth` (core's own in-out, the default everywhere), `cubic`, `cubic-in`,
`cubic-out`, `back`, `back-in`, `back-in-out`, `spring` (a damped oscillator written here, its remainder at k = 1 taken
out smoothly so it ends on exactly 1), `cubic-bezier(a, b, c, d)`, `{spring: {bounces, damping}}`, `{back: s}`,
`{bezier: [...]}`. Every ease gives f(0) = 0 and f(1) = 1 exactly, so a motion still ends where it ended. `ease:` is
optional on `turn`, `look` (the gaze moves over `dur` instead of at once), `wave` (the arm comes up along it; spring
overshoots), `set`, `open`, `close`, each camera key (the move INTO that key) and `settle:` on `jump`/`sit`; without it
the code path is the old one. `jump anticipate: squash: settle:` adds a crouch before and a squash-and-settle after the
same arc; `sit dip:` sinks into the seat and settles. `keys` (src/actions/keys.js) keys a body's own amounts by hand
(`track: {nod: [[0, 0], [.3, 1, back], [.9, 0]]}`; nod, wave, talk, jump, squash, fade), each key moving along the ease
of the key it moves into, the last value holding after it: the escape hatch for a motion no action has. Where an actor
stands or faces is not keyable, so the staging and edit checks still see every move (a prop's state: `set`).

**Looks** (`src/looks/_look.js`). The film's `look:` (a name, or `{preset: NAME, ...changes}`) gives `PM.compile` an
object with three hooks, all in `cfg`: `state(st)` holds the world's t on `twos` drawings per second while the camera
(set by `__seek` before the scene is drawn) keeps moving every frame; `svg(svg)` repaints the drawn SVG (ink, shadow,
any `map:` colour, a `tint:` toward one colour), the same way `inkScale` post-processes stroke widths; `after(st)` sets
the hand filter's warp noise seed per block of `boil` frames (lines shimmer) and multiplies its bend by `wobble`. A new
look is usually just a file of settings.

**Unchanged unless asked.** With no `life:`, no `look:`, no `ease:` and none of the new step keys, the four example
films draw byte-identical frames (the SVG, the filter and the overlay) to ff33ee8: `test_old_films_draw_the_same_picture_without_life_or_look`
against `tests/films/life-unchanged.json` (mutations L0, life on by default, and L0b, a look on by default, are both caught). Demo: `films/demo-life.yaml`. Gaps and open questions: docs/gaps.md "Life and
looks" (L4: a `say mood:` never reached the face of a film without life; switching that on everywhere is the lead's call).

## 7. Making characters (18 Nov 2026, the characters lane)

A character is data merged in layers, and every part of a body that varies (a hairstyle, a hat, glasses, an umbrella,
a skin tone, a body style, an outfit, an animal) is ONE file. Nothing below needs a JS edit to add one more.

| To add | Write one file | Then use it as |
|---|---|---|
| a colour name, or a film theme | `library/palettes/NAME.yaml` (`colors: {name: '#rrggbb'}`, `theme: {blush: ...}`) | `skin: monk-05`, `theme: dusk` |
| a body style | `library/styles/NAME.yaml` (`proportions: {head, leg, torso, arm, width}`) | `style: chibi` |
| an outfit | `library/outfits/NAME.yaml` (any cast keys: `top`, `bottom`, `extras`, ...) | `wear: [winter-coat]` |
| a variant of a character | a `variants: {NAME: {...}}` map in `library/characters/X.yaml` | `from: mira/winter` |
| a hairstyle or accessory | `src/parts/<folder>/NAME.js`: `PM.define('part', NAME, {...})` | `hair: {style: afro}`, `extras: [umbrella]` |
| the choices a seed draws from | `library/pools/KIND.yaml` | `seed: 7`, `crowd:` |
| a four-legged animal | `library/species/NAME.yaml` | `kind: quad, species: fox` |

### 7.1 The merge (bin/film, `bin/film_chars.py`)

One cast entry, in this order: `from:` (a library character, resolved all the way; `name/variant` puts the variant
over it) -> `style:` (the style file's fields) -> `wear:` (each outfit in order; maps merge, LISTS CONCATENATE: an
item already worn is not added twice) -> the entry's own keys (they win; a list replaces). The result is a flat look
with no `from`, `style`, `wear` or `variants` left, so `PM.character` gets a full spec. A film using none of these
keys merges exactly as before. `crowd:` is expanded here too (5.5), and `theme:` flattened to one `{name: colour}` map.
Every wrong name is a `bin/film check` problem on its line, with the valid choices and a "did you mean".

### 7.2 Colours

`mat()` (`src/kinds/_cast.js`) and `pkMat()` (`src/props/_kit.js`) look a colour up as: the film's `theme:` remap
(`src/palette.js`, `PM.palette.resolve`), then core's PALS (frozen `core.js`, never edited), the named materials,
`library/palettes/*` names (`PM.palette.lookup`), then `#rrggbb`. A palette name may not shadow an engine colour
(bin/film refuses the library). The Monk Skin Tone Scale (`monk-01` .. `monk-10`, Dr. Ellis Monk, skintone.google,
CC BY 4.0) is `library/palettes/monk.yaml`, credit in the file.

### 7.3 Proportions

`proportions: {head, leg, torso, arm, width}` are multipliers on an adult of the kind (1 = as drawn). For a person
they replace the age's own (`AGES[age]` in human.js: a child's head is 1.42); for a four-legged body
(`CAST.quadProportions`, used by dog, cat and quad) head scales the head, leg the legs with the back's height and the
stride, torso the body's length, width the body, the legs' spread and the neck, and arm the neck's length (an animal
reaches with its mouth). `style: chibi | lanky | realistic` are files of proportions.

### 7.4 Parts: hairstyles and accessories as plugins

`src/parts/<folder>/NAME.js` (folders: `hair`, `head`, `face`, `body`, `back`, `hand`; bin/film loads them all,
sorted, after the other plugins):

```js
PM.define('part', 'beanie', {
  socket: 'crown',              // head, crown, face, nape, neck, back, hip, hand_r, hand_l, shoulder_r, shoulder_l
  layer: 'wear',                // where it is drawn on that body (a draw may return {layer: svg, ...})
  role: 'extra',                // or 'hair' (hair: {style: NAME})
  fits: ['human'], excludes: ['cap', 'hat'], order: 15, presses: true,   // presses: a bun is not drawn under it
  params: { color: 'cobalt', bobble: '#fbfaf3' },                         // extras: [{type: beanie, color: mint}]
  doc: 'a knitted beanie with a turned-up rim and a bobble',
  draw(F, look, ctx) { return svg; },   // or {at, svg}: its own depth-sorted piece
});
```

A socket frame `F` is `{o, B: {fw, sd, up}, s, at(a, b, c)}`: for head, crown and face `s` is the head's radius and
the axes turn with the head; for the body sockets `s` is the body's size unit. `ctx` has `params` (merged), `pose`,
`t`, `sockets` (every frame), `body` (the kind's measures: torso, torsoR, width, hipW, headR) and `pressed`.
The kind (human.js) computes its sockets from the skeleton each frame, asks `PM.parts.render` for every part it
wears plus its hairstyle, and places the layers: the head group is crown hair, skin, beard, face, hair, wear (from
behind, crown hair goes after hair); `neck` joins the neck; `back`, `hip`, `hand` and `hairback` are their own
depth-sorted pieces. A part with `grip: true` in `hand_l` makes the body carry that hand at the chest (pose
`carryL`). Validation reads the choices from `PM.list('part')` (`PM.parts.names(kind, role)`), so a new file is a
valid choice at once; `fits`, `excludes` and unknown params are errors naming the choices. The 8 extras and 6
hairstyles that were inline in human.js moved here with identical pixels (tests: `chars_parts_draw_the_old_pictures`).

### 7.5 Seeds and crowds

`seed: N` draws a complete look from `library/pools/<kind>.yaml` (`src/kinds/_pool.js`, `PM.seedLook`): slots in
order, each `pick` (a list), `weights`, a number range (`from`, `span`, `round`), a `chance`, or a set of parts each
by its own chance (`max`, and parts that exclude each other skip); `by: age` gives each value of an earlier slot its
own choices. The same seed gives the same look as the code it replaced. A film's `crowd: {count, seed, area, gap, do,
name, kind, from, with}` (or a list of them) becomes `count` cast entries `NAME1..` seeded `seed + i`, placed by a
seeded dart throw in `area` at least `gap` apart (and from the cast's own places), facing the area's middle, and
either standing (`idle`) or doing `wander`: walks between seeded spots with pauses until the film's own last step
ends. `wander` is `background: true`: the automatic edit never makes it a beat and it never makes the film longer. Nobody walks through anybody: each leg (and the pause after it) must stay clear of every actor planned so
far; a member with nowhere clear to go stands a moment, and if even standing is in someone's way it steps aside (a
short hop) before giving up (gaps H5).

### 7.6 Species as data

`kind: quad, species: fox` draws any four-legged animal from `library/species/fox.yaml`: `body` sizes, `tail`, `face`
(`snout: long | short`, `ears: pointy | floppy | small`, `earSize`, `earInner`, `whiskers`, `nose`, `eyes`), its
own colours (`look`, under anything the cast entry gives) and `speed`. `src/kinds/quad.js` is the only code.
Two species ship: `fox` and `rabbit` (`library/characters/rusty.yaml` is a fox; `library/pools/quad.yaml` seeds
them). The cat, dog and bird keep their own kinds (their pictures are in the reference); `quad` is for every new animal.

### 7.7 Seeing a character

`bin/film character NAME` (a library name, `name/variant`, or a YAML map such as
`'{from: ada, style: lanky, extras: [umbrella]}'`; or `--film F --who ID`) writes one still sheet: every mood at 8
headings, then sitting and walking (`out/characters/NAME.png`). Look at it at full size after making a part. A kind without moods (an animal)
draws one standing row instead of four.
