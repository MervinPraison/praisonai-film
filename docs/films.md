# Making a film from one YAML file

A film is one YAML file: a **set** (a place), a **cast** (who is in it), the **action** (what they do, in order),
**cameras** (optional) and **edits** (how it is cut). `bin/film` checks it, draws it from every camera, and renders it.
Every name you can use is in [film-reference.md](film-reference.md), generated from the code.

## Your first film in five minutes (tested as written, 16 Nov 2026)

**1. Make a starter film** from a ready-made set (`garden`, `park`, `street_corner`, `kitchen`, `living_room`, `office`,
`cafe`):

```
$ bin/film new my-first --set park
wrote films/my-first.yaml: edit the names and lines, then bin/film check films/my-first.yaml
```

Its first line names the schema, so VS Code (or any editor with the YAML language server) suggests every key, action,
character and place as you type. The starter already works: two people walk in, say hello and wave.

**2. Change three lines**: the title, where Ada goes, and what she says:

```diff
-title: My first
+title: Ducks at noon
-  - {who: ada, do: enter, from: left, to: bench.front}
+  - {who: ada, do: enter, from: left, to: pond.front}
-  - {who: ada, do: say, text: "Hello! Lovely day.", to: leo, after: prev}
+  - {who: ada, do: say, text: "Look, Leo! Ducks!", to: leo, after: prev}
```

**3. Check it, then look at it:**

```
$ bin/film check films/my-first.yaml
films/my-first.yaml: ok (17.6 s, 5 steps; cameras wide, ada_close, talk (+56 made for the automatic edit); edits cut)
$ bin/film stills films/my-first.yaml --times 5,9,13
still out/films/my-first/stills/cut_t05.00.png
still out/films/my-first/stills/cut_t09.00.png
still out/films/my-first/stills/cut_t13.00.png
```

`bin/film sheet films/my-first.yaml` shows every camera at six moments in one picture, and
`bin/film render films/my-first.yaml --edit cut --out out/films/my-first.mp4` makes the video.

**The three most common mistakes, and exactly what `check` says** (each names the line, and what you probably meant):

A place the set does not have (`pond.frnt`):
```
films/my-first.yaml:13: action[0]: action[0] (ada enter): no place 'pond.frnt' (did you mean 'pond.front'?): pond (pond) has pond.front, pond.centre, pond.edge_l, pond.edge_r
films/my-first.yaml:13: action[0]: action[0] (ada enter): until that is fixed, 4 steps after it cannot run either (action[1], action[2], action[3], action[4])
2 problems
```

Someone who is not in the cast (`who: ad`):
```
films/my-first.yaml:17: action[4].who: action[4] (ad wave): 'ad' is not in the cast (did you mean 'ada'?) (cast: ada, leo; add them under cast: to use them)
1 problem
```

A misspelt key (`txt:` for `text:`):
```
films/my-first.yaml:15: action[2]: needs text: (say needs it)
films/my-first.yaml:15: action[2].txt: unknown key 'txt' (did you mean 'text'?) (valid here: do, who, id, at, after, with, delay, dur, note, text, to, mood)
films/my-first.yaml:15: action[2]: action[2] (ada say): until that is fixed, 2 steps after it cannot run either (action[3], action[4])
3 problems
```

A whole film, written by hand, looks like this (`films/tea-time.yaml` is this one with six named cameras):

```yaml
# yaml-language-server: $schema=../schema/film.schema.json
title: Tea time
set: kitchen                       # a ready-made set: library/sets/kitchen.yaml
cast:
  nana: {from: nana-rose, at: room.inside, facing: table}     # a ready-made character, where she starts
  cat:  {from: marmalade, at: bin.front}
action:                            # in order; each step starts when that actor's step before it ends
  - {who: nana, do: take, what: mug1}
  - {who: nana, do: walk, to: counter.front}
  - {who: cat,  do: follow, target: nana, at: 1}              # at: 1 = starts at 1 second
  - {who: nana, do: put, to: counter.top}
  - {who: nana, do: set, what: kettle.power, to: 1}
  - {do: set, what: kettle.steam, to: 1, dur: 2.5}            # no who: the kettle does it by itself
  - {who: nana, do: say, text: "Nearly ready.", to: cat, mood: happy}
  - {who: nana, do: take, what: mug1}
  - {who: nana, do: sit, on: chair1.seat}                     # walks round to the chair by herself
edits:
  cut: auto                        # cut by scene type (below)
```

The schema line is relative inside this repository (`../schema/film.schema.json` from `films/`, deeper folders get
more `../`) and an absolute `file://` URL for a film kept anywhere else, so the editor finds it either way.

## No blank paper: every set stands in a world

The set's own ground carries on past its edges, pattern and all: paving keeps its grid, a lawn its tufts, and a
street's roads run on to the edge of the frame with their kerbs and lines; a room stands on a lawn. The ground ends
at a horizon a little behind the set, with a thin haze, and above it is a clear sky; a camera looking down sees ground
to every edge. Where the set meets the carried-on ground there is no seam.
Measured by the tests on every edit and named camera of every example and starter film: at most 2% blank paper;
above the horizon, past the set, only sky; below it, no sky; and at most 15% of the ground outside the set may be
a featureless void (little detail and nearly colourless, judged in cells about 30 units across on the ground).

## Places, never coordinates

Actions name places: `box.front` (a prop's named spot), `box` (the prop itself: you face its middle, you walk to its
front), `ana` (an actor), `ana.head`. `bin/film list` and [film-reference.md](film-reference.md) list every set's props;
`bin/film check` lists the places a prop has when you name one it does not have:

```
films/x.yaml:15: action[0]: action[0] (mira walk): no place 'box.frnt': box (mailbox) has box.front, box.door, box.letter, box.top, box.handle
```

A point `[x, y]` still works, but no example needs one.

## When steps happen

| you write | it starts |
|---|---|
| nothing | when the same actor's step before it ends (a line of dialogue also waits for the line before it) |
| `at: 3` | at 3 seconds |
| `after: prev` / `after: STEP_ID` | when that step ends (give a step `id: name` to point at it) |
| `with: prev` | at the same time as that step |
| `delay: 0.5` | half a second later than it would have |

`look`, `point` and `reach` take `at:` as a place (`do: look, at: sam`); a number there is still a time.
`duration: auto` (the default) ends the film one second after the last step (`tail:` changes the second).

Poses and props stay as they are left: a door opened stays open, a letter taken stays in the hand until it is put or
given. The film is not simulated: the world at any moment is worked out from the steps, so every frame repeats exactly
and any camera can re-shoot the same moment.

## Actions

walk, run (to a place, `along:` a path prop, round every prop on the way, feet locked to the stride), turn / face
(an actor, a place, a camera `cam:main`, or degrees), wait, sit / stand (on a seat; walks there and turns round),
wave, point, say (a speech bubble, 40 px text at 1080p from any distance, placed clear of every face; `mood:`;
captions with `captions: true`), nod, look, reach, take (a thing a prop
holds, `box.letter`, or a small prop, `mug1`; out of arm's reach, the actor walks up to it first), put (back into a prop, or down on a place), give (to another actor),
open / close / set (any state of a prop: a door, a kettle's power, a flag), follow (keeps its distance, steps out of
the way), jump, fly (birds: to `tree1.top`), drive (a car prop along places), enter / exit (at the board's edge on a side `left | right |
front | back`, at the edge point with the shortest clear walk, so nobody walks the long way round a fence or on the paper
beyond the board; out of a place such as `house.door` or a gate; indoors through the room's door; `fade:` seconds if you
want a fade, none by default). Every parameter:
[film-reference.md](film-reference.md#actions-do).

## Cameras

Name the shots you want; each preset is computed from the world, so it frames its subject as they move:

```yaml
cameras:
  wide:  {preset: master}                          # the whole set
  walk:  {preset: follow, who: priya}
  talk:  {preset: two_shot, who: [priya, sam]}
  ots:   {preset: over_shoulder, who: sam, at: priya}
  hands: {preset: closeup, who: nana, on: kettle}  # the hands and the thing they use
  main:  {keys: [{t: 0, yaw: 28, pitch: 30, c: [100, 110, 30], e: 118}, {t: 5, yaw: 52, pitch: 28, c: follow, e: 62}], who: mira}
```

Presets: master, wide, follow, closeup, medium, two_shot, over_shoulder, low, eye_level, top, reverse, orbit,
dolly_in, crane, tracking, and `keys:` by hand. Each takes `yaw`, `turn`, `pitch` (or `height`), `distance`.
A camera that frames an actor swings smoothly to the nearest clear angle when a solid prop would hide them
(`avoid: false` turns that off) and keeps the centre of its view over the board, sliding inward at the edges
(`inward: false` turns that off); a camera never draws what is behind it, and room walls facing it are cut away.
`cam:NAME` renders one camera over the whole film.

## The automatic edit

`edits: {cut: auto}` cuts the film by scene type (the idioms of the Virtual Cinematographer, He, Cohen and Salesin 1996):

| scene | shots |
|---|---|
| the opening | the whole set (master) |
| two actors talking | a two-shot, then over the listener's shoulder on whoever speaks |
| one actor walking, running, entering, leaving | follow or tracking (long walks get both) |
| arriving somewhere | wide on the arrival, then medium |
| using something (open, take, put, give, set) | close on the hands and the thing |
| a gesture (wave, nod, point, sit, jump) | medium, low or eye level |

Rules, each checked at the shot's start, middle and end:

- never a small picture in an empty frame (the opening shows the set across 40% of the width or more; any other shot
  shows its subject at least 25% of the frame tall, or is all set); no blank paper (see above);
- **nobody cut by the frame edge**, animals included (the subject of a close or medium shot may run off the bottom; the
  shoulder of an over-the-shoulder shot is meant to be cut). When someone beside the subject is cut (a dog at the
  heels), the edit tries the same angle opened up to take them in whole, then wider and tighter;
- **no face hidden behind another actor** (the subject and the speaker: face and waist), nobody's head cut off by the
  top of the frame, **no prop across a main actor's face** (a pole, a roof), no near prop covering more than a quarter
  of the frame;
- **the speaker's face toward us**: within 65 degrees of the camera (a two-shot too: a profile is not a face), read from where the head points
  (the head turns up to 72 degrees toward whoever is spoken to; the body heading alone passed a shot of a back);
- **cut to the speaker**: a line takes the shot over at its start, and nothing else cuts away in the middle of a line
  (an action starting during a line waits for the line to end);
- **no shot of the back of a person's head**, in any kind of shot: the subject and the speaker, when they are people,
  show their face by the middle of the shot (a turn included); an over-the-shoulder shot shows the other face instead
  (over her shoulder onto a kettle has no other face, so it counts as the back of her head);
  An action that walks there first (sit walks round to the chair) is cut into a walking shot and an arrived shot;
- **the speaker is big enough to read**: brow to chin at least 5% of the frame height (`face_min:` changes it);
- **speech bubbles are solid and wholly on screen** from the first frame of the line to the last;
- **an action is in shot**: while someone points, waves, nods, jumps (each while its pose plays) or flies, the shot holds
  them and whoever it is aimed at wholly in the frame (the search round the subject takes them in);
- **an action is judged at its peak**: every picture rule that reads the screen looks at each action in the shot at its
  start, its peak (a jump at its top, a wave at full stretch) and its end, not only at the shot's own start, middle and end;
- **nothing small or flying drawn on what it does not rest on**: a bird or a pet never has its feet inside the drawn top
  of a prop it is not sitting on (only the one it lands on or takes off from is excused), nor covers the middle of a
  person's body; a flight is judged every 0.3 s;
- **a waving hand is never drawn on the head**: at least 1.5 head radii from the head's middle on screen;
- **two bodies are never drawn over each other** (more than a quarter of the smaller), unless they talk, sit together,
  hand something over, or one walks up to the other;
- **a flight has somewhere to go**: while someone flies, the frame holds the destination or a landmark prop;
- **nothing perched on a head**: a small one (a bird, a cat: under 0.6 of the person's height) is never drawn over a
  person's head or shoulders;
- **no prop splits two people**: nothing nearer the camera than the farther of two subjects stands between them across
  most of their height (a tree trunk down the middle of a two-shot);
- **no back fills the frame**: anyone with their back to us takes up at most a tenth of the frame (two of a shot's three
  moments), not only the subject and the speaker;
- **nobody reads as standing in a pond**: a standing person's feet are never inside a pond's outline on screen, nor
  within a fifth of their height of it while beyond it, or in front of it with their shins behind a prop (it is drawn
  with the ground, so nothing else shows where they stand);
- **feet never touch an outline**: a standing actor's feet are never within a tenth of their height of a pond's outline
  on screen, nor at the top edge of a solid prop nearer the camera (they would read as standing on it);
- **nothing small drawn at a head**: a thing small enough to hold (under 12 every way: a kettle, a mug) is never drawn
  inside the top 30% of a person's body on screen (it reads as a backpack or a camera), unless it is in their hand;
- **nothing small stands on a nearer edge**: such a thing never has its foot on screen at the top edge of a nearer,
  larger prop (the kettle behind the fridge read as standing on it), from 0.3 of its height above the edge to 0.6 below;
- the edit judges every prop where the frame draws it: not while it is in a hand, at its new place once put down;
- **the film ends on a person**: the last shot holds whoever has the final line or action, never a pet;
- a person's legs may run off the bottom of a close shot; **an animal is never cut by any edge**;
- a shot is held through the next action only if it passes all of these again; no shot under `min_shot` (1.6 s); no
  jump cuts: each cut changes the angle by at least `angle` (30) degrees or the shot size by 1.8 times; the camera
  stays on one side of the line between the two actors of a scene, or of the way someone walks (a walk's line ends
  with the walk), unless `cross_line: true`; when no new angle passes every rule it does not cut.

**Automatic coverage**: when no camera you wrote and none the idioms make passes, the edit searches round the subject
itself (every 15 degrees, three distances, two heights), checks each on the geometry first and keeps the best that
passes; the measured render then judges it. A bundled film's cut never settles for a "least bad" shot (a test checks).

The edit judges these on the geometry; then `check` and `build` **measure the rendered frame** of every shot at its
start, middle and end: blank paper; each actor drawn alone, to see whether its drawing touches a frame edge; and each
face compared with the full frame, to see whether more than 30% of it is something else (a bus-shelter roof is one
box round the whole shelter, so a face inside it escaped the geometry). A camera that fails is turned down for that
shot and the film is cut again; `--explain-edit` says why (`measured: ...`). When the shot's camera was already a least-bad pick, its
next best are measured in the same round (`measured ... ahead`), so the cut never settles for one that hides the face the
same way.

Staging (before any camera): someone sitting waves and talks with the head turned, the body square to the seat; a walk
to someone sitting ends in front of them, where they can see you; walks go round every prop's footprint, a pond's water included; a walk to a place
inside a prop stops at its edge, with the whole body clear; someone already moving across a walk's path makes the
walker wait (up to 8 s) instead of passing through them; nobody stands in, or jumps through, a prop (`check` names
who, where and when; sitting on a seat, flying over and standing in the doorway you came out of are fine); a standing
actor's feet stay off every prop, and well clear of a pond (`pond.front`, `edge_l`, `edge_r` are on the grass).

**Watch for this in your YAML** (each was a real failure in an example film):
- a named place can lie inside another prop (the kitchen's `bin.front` is inside the front wall in that corner). The
  engine moves a cast member's named starting place clear of props; if you write a point (`at: [88, 90]`) it is kept
  exactly as written, so pick one on the open floor;
- two people sent to the same seat or spot at the same time pass through each other: send one `after: prev`;
- a line spoken while the listener is still far away cannot be filmed as a conversation: start the line `after:` the
  walk that brings them together.

Staging checks (before any camera): **two actors never pass through each other**: their footprints (from each
character's own anchors: a dog is long, not wide) are compared every 0.1 s, and an overlap is a problem with its time;
`follow` keeps the follower at least corner to corner from its target, and a follower whose first step is `follow`
behind someone who enters comes in on that person's track.

`seed:` shuffles equally good choices: another seed, another cut; the
same seed, the same cut. It uses your cameras when one fits and makes its own otherwise.
`bin/film check FILM --explain-edit` prints every shot, why it was chosen and what was turned down:

```
   8.91-11.51  conversation auto_two_shot_sam_priya_1_0        sam + priya  [action[1] (priya say)]
  11.51-14.51  speaker      auto_over_shoulder_priya_sam__1_0  sam  [action[2] (sam say)]
               passes every rule; line pair:sam|priya
```

A list cuts where you say: `cut: [[0, wide], [2.4, walk], [6, talk]]`. A film may have several edits.

## What `check` catches

Before anything is drawn: unknown keys and names (with "did you mean ...?"), a key written twice, a character or set
the library does not have, an action the actor cannot do (give with empty hands, stand when not sitting), a place a
prop does not have, a camera with no subject, an edit naming a missing camera, a step that waits for a step that does
not exist, someone acting before they enter or after they leave, talking to someone not there yet, two actors in the
same spot or passing through each other, a walk with no way round the props. A step that cannot run says which step it was waiting for.
The YAML is read strictly: `no`, `yes`, `on`, `off`, `Null` and `9.30` stay as written wherever a word is expected.

## Gate: fail fast before a render

`bin/film gate FILM` runs four tiers in order and stops at the first one with a problem, so a mistake that a lint can
see never waits for a still, and a still never waits for a render:

| tier | what | how |
|---|---|---|
| G0 lint | the schema, ids and references | `check`'s problems about the file as written (unknown keys, names, places, step ids, cameras) |
| G1 simulation | the planned action over time | actors overlapping, someone in or through a prop, routes, marks and step order; walkers off the zebra or on red (`ROAD_JS`) |
| G2 per-shot geometry | what `check` measures, on every shot of every edit | the automatic cut as it is measured (paper, frame edges, hidden faces) plus pinned shots' faults; a hand-written edit (`[[seconds, camera], ...]`) measured shot by shot at its start, middle and end; no band of page paper along a frame edge |
| G3 keyframe stills | 2-3 stills per shot, every edit | no frowning brow or mouth on a happy or neutral face (F1's measure, on each face as it is drawn); every bubble's tail a wedge to the speaker (C10); skin as warm as its colour in daylight (H13); a room at night or dusk dark away from its lamps (W26); faces with contrast 3:1 or more |

G2 and G3 run on every edit of the film (the automatic cut and every hand-written one); `--edit NAME` gates one.
Each problem names its edit, shot and time. A pass writes a stamp keyed by the film file, its plugins and the engine
(`src/`, `vendor/`, `library/`, `bin/`): `out/films/.gate/<key>.json`. `bin/film render` refuses a film whose stamp
is missing or stale, or that edit was not gated; `--skip-gate "REASON"` renders anyway and appends the reason to
`out/films/gate-overrides.log`.

**Every check is a plugin.** `src/checks/NAME.py` holds `NAME`, `KIND = "check"`, `TIER`, `DOC` and `run(ctx)`
returning a list of problems; `src/checks/_tiers.yaml` is the order (a tier, then its check names). A new file joins
its `TIER` with no other edit (a tier the list does not have is made at the end); a film's own `.py` plugin with
`KIND = "check"` joins the same way. The `frame` tier is what the automatic edit judges on one measured frame
(`cut_by_frame_edge`, `face_hidden`, `steam_over_actor`: `bin/film check` turns a camera down on these).
What a check gets (`ctx`): `problems(kind)`, `plan_page()`, `shots()`, `keyframes()`, `still(t)`, `faces(t)`,
`taps(t)` (every face as drawn, measured), `front(t)`, `face_crops(t)`, `solo(t, id)`, and `ctx.measure`
(`bin/film_measure.py`: the measures the tests assert with, one copy).

```python
# src/checks/no_long_lines.py
NAME, KIND, TIER, DOC = "no_long_lines", "check", "G1", "a spoken line of more than 12 words"

def run(ctx):
    lines = ctx.plan_page().evaluate("() => window.__COMPILED.world.lines.map(l => l.text)")
    return [f"'{t}' is {len(t.split())} words" for t in lines if len(t.split()) > 12]
```

Measured on the owner's Mac (21 Nov 2026, load average 10-16), every bundled film, every edit, one film at a time:

| film | G0 | G1 | G2 (edits) | G3 | total | result |
|---|---|---|---|---|---|---|
| demo-cams | 8.4 s | 7.7 s | 121.4 s (cut, hand) | not run | 138 s | stops at G2: 6 problems (5 in the hand-written `hand` edit, 1 pinned shot in `cut`) |
| demo-chars | 7.0 s | 5.5 s | 103.5 s | 18.2 s | 134 s | passes |
| demo-life | 6.5 s | 5.7 s | 261.0 s | 13.8 s | 287 s | passes |
| demo-street | 4.6 s | 3.6 s | 85.3 s | 13.5 s | 108 s | passes |
| demo-worlds | 3.0 s | 1.5 s | 58.5 s | 11.7 s | 75 s | stopped at G3 on face_contrast (a pale face at 1.2: the false alarm in gaps G6); with the check narrowed, passes in 71 s |
| miras-letter | 2.4 s | 1.6 s | 65.3 s (film, cut, auto) | not run | 69 s | stops at G2: Mira cut by the bottom edge in `cut` 4.6-7.0 s |
| park-day | 50.6 s | 51.9 s | 482.8 s | 76.3 s | 662 s | passes |
| street-corner | 9.2 s | 8.3 s | not run | not run | 18 s | stops at G1: Sam on the road 24 units off the zebra, 18.1-23.5 s |
| tea-time | 4.9 s | 4.2 s | 83.0 s | 15.0 s | 107 s | stopped at G3 as demo-worlds (1.3); with the check narrowed, passes in 102 s |

G2 is `check`'s own measured edit and is most of the time; a film that fails G0 or G1 is told in 5-100 s instead of
after minutes of measuring or a render. The three-minute target holds for 7 of 9 films; demo-life (287 s) and
park-day (662 s) miss it in G2 (docs/gaps.md G7). On the DGX Spark, five films at a time: 160-1100 s each.

## Using a film in auto-video

`bin/film build films/x.yaml` writes `scenes/<name>/` (the page and a `scene.yaml` listing the clips: every edit and
`cam:NAME`), so auto-video's `motion scene` uses it as a template:

```yaml
scenes:
  corner-cut: {template: street-corner, clip: cut, sizes: [16x9], fps: 24}
```

It never overwrites a hand-made scene folder.

## Add your own (one file each)

Drop a file in the folder; `bin/film`, the schema, `check`, `list` and the reference pick it up. A film can also
load its own: `plugins: [my_plugins/lantern.js]`.

```js
// src/props/lantern.js — a thing in the world (docs/architecture.md §2.2)
PM.define('prop', 'lantern', {
  doc: 'a paper lantern on a pole', params: {at: [0, 0], h: 0, color: 'mustard'}, state: {power: 0}, size: [8, 8, 40],
  build(p, st, ctx){ /* return {parts: [{id, box, svg}], shadowPts: [[x, y, z], ...]} */ },
  anchors(p, st){ return {front: [p.at[0] + 8, p.at[1], 3], top: [p.at[0], p.at[1], 43]}; },
});

// src/actions/dance.js — something an actor does (§2.4)
PM.define('action', 'dance', {
  doc: 'dance on the spot', params: {dur: 2}, types: {dur: 'number'},
  plan(step, W){ return {dur: step.dur}; },                        // once, before playback: W.pose, W.point(place), W.actor
  apply(plan, u, pose, F){ pose.wave = PM.film.env(u, plan.dur); pose.jump = 2 * Math.abs(Math.sin(u * 6)); },
});

// src/cameras/dutch.js — a camera preset (§2.5)
PM.define('camera', 'dutch', {
  doc: 'a medium shot from low and to the side', params: {who: null, turn: 70}, needs: ['who'],
  keys: (cfg, W) => PM.film.onActor(cfg, W, {k: .6, e: 1, turn: 70, pitch: 6}),
});
```

A character (a body) is `src/kinds/NAME.js` (§2.1) and a floor `src/sets/NAME.js` (§2.3); a ready-made character or
set is just YAML in `library/characters/` or `library/sets/`. After adding a plugin, `bin/film schema` and
`bin/film reference` refresh the editor schema and the reference.

## Commands

| command | does |
|---|---|
| `bin/film new NAME [--set S]` | a commented starter film |
| `bin/film check FILM [--explain-edit]` | every problem with its line (exit 1 on any); the automatic edit's reasons |
| `bin/film sheet FILM` | one PNG: every camera and edit at six times |
| `bin/film stills FILM --edit cut --times 1,4,8` | PNG stills |
| `bin/film render FILM --edit cut --out x.mp4` | the MP4 (through `bin/render`); `--out DIR/` writes `DIR/<film>-<edit>.mp4` |
| `bin/film shots FILM --edit cut [--json]` | the edit's shots: number, camera, start, end, frames, fingerprint, cached or not |
| `bin/film render FILM --shot N` | one shot's clip (number, id `03-top`, or a camera with one shot); from the cache when unchanged |
| `bin/film render FILM --cached DIR --out x.mp4` | only the shots with no clip in DIR, then joined (`--hosts`, `--encoder`, `--joiner`, `--preview`) |
| `bin/film loop FILM --shot N` (`--from S --to E`) | check, render that shot, 3 full-size stills + an 8-frame sheet, its measured faults |

| `bin/film gate FILM [--edit NAME]` | G0-G3, stopping at the first tier with a problem; a pass stamps the film for `render` |
| `bin/film render FILM --edit cut --out x.mp4` | the MP4 (through `bin/render`); `--out DIR/` writes `DIR/<film>-<edit>.mp4`; refused until the gate passed (`--skip-gate REASON`, logged) |
| `bin/film compare FILM --page OTHER.html` | this film above another page at the same times |
| `bin/film build FILM [--out DIR]` | the self-contained page + `scene.yaml` |
| `bin/film list` / `schema` / `reference` | the plugins; `schema/film.schema.json`; `docs/film-reference.md` |

## Modular render

A film renders shot by shot, so fixing a 5 s problem re-renders only that shot. Frame `i` is always drawn at
`t = i / fps` (each frame is a pure function of time, `window.__seek`), so a range, a shot and a whole render draw the
same pixels, and clips join exactly (tests/test_render_shots.py compares pixel hashes; at `--crf 0` the joined MP4
decodes to the whole render's frames).

```bash
bin/render PAGE --clip cut --from 4 --to 9.5 --out part.mp4      # frames round(4*fps) .. round(9.5*fps)-1
bin/render PAGE --clip cut --frames 96:228 --png-dir f/           # frame indices, end exclusive; PNGs, no ffmpeg
bin/film shots films/demo-cams.yaml --edit hand                   # the shot plan and each shot's fingerprint
bin/film render films/demo-cams.yaml --edit hand --shot 3         # one shot (cached when nothing it depends on changed)
bin/film render films/park-day.yaml --cached out/shots --out park.mp4                     # only changed shots, then joined
bin/film render films/park-day.yaml --hosts mac,dgxspark:3,massedcomputemain:3 --out park.mp4   # spread over machines
bin/film loop films/demo-cams.yaml --edit hand --shot 4           # the fast fix loop on one shot
```

**Shots** come from the compiled edit (the same rows `check --explain-edit` prints, blends included): shot `k` holds
the frames from its cut to the next cut. **The fingerprint** (render/shots.py) hashes: the engine (every page source
file, `bin/render`, the library, the browser build); the world (the spec without `edits` and `cameras`); the shot's
camera (its name, settings, and the camera sampled at every frame of the shot: position, aim, zoom, roll, what it
hides); the frame range, fps, size and encoder settings. So a camera change re-renders only the shots whose frames it
changes. Not finer: any change to the world (one step, one prop) re-renders every shot, because a frame's picture
depends on the whole world at that time. The edit's name is not in it: two edits that share a shot share its clip.

**The cache** is a folder of `<fingerprint>.<platform>.mp4` + `.json` (host, seconds, text, film, edit) clips,
default `out/films/<film>/shots/`. `--cached DIR` renders the shots missing from DIR, then the joiner joins them
(concat: stream copy when every clip has the same codec settings, otherwise one re-encode), and the result is
checked to hold the film's frame count.

**Plugins, one file each** (render/plugins.py finds them by folder; `FILM_RENDER_PLUGINS=dir1:dir2` adds folders with
`hosts/` and `encoders/`; defaults in `render/render.yaml`): `render/hosts/mac.py`, `dgxspark.py`,
`massedcomputemain.py` (a new machine is one file: `SshHost("name")`), `render/encoders/x264.py` (the frame encoder
`bin/render` uses too) and `concat.py` (the joiner). A file defines `plugin(opts)`; files starting with `_` are helpers.
bin/render's Playwright PNG path stays the one frame source; every host runs it.

**Hosts.** `--hosts mac,dgxspark:3` (`:N` parallel workers on that host). A remote host gets the repo by rsync (no
.git, no out/) in `~/film-check/render-host-<checkout folder name>/` (one per worktree, so lanes never overwrite each other's code), the built page, and runs `bin/render --png-dir`; the PNGs come back
and are encoded on the Mac (massedcomputemain has no ffmpeg). A host that fails a shot drops out and its shot goes to
another. **Text on Linux is final** (textlx, 22 Nov 2026; docs/gaps.md X2): every page draws text with the bundled
fonts (src/fonts.js), Linux Chromium runs with `--font-render-hinting=none`, and bin/render refuses a page whose bundled
faces did not load, so a shot with speech bubbles drawn on dgxspark or massedcomputemain is within 11/255 of the Mac in
every 4x4 block that holds text (the pixel tolerance is 32; `test_text_frames_match_the_mac_reference`). A render needs
no Mac: `--hosts dgxspark:3,massedcomputemain` (the Mac only encodes and joins). The old rule (text final only on the
Mac: the plan probes every shot for text every 6 frames, Linux gets only shots with none, the Mac is added) is kept
behind `--text-on-mac`, `FILM_TEXT_ON_MAC=1` or `text_on_mac: true` in render/render.yaml; with it, `--preview` lets
Linux draw everything and the output says `PREVIEW: N shot(s) with text drawn on Linux`, and a Linux clip with text is
never taken from the cache for a final render. Measured (demo-street, every shot with text, cold cache): no Mac
278 s, the old rule 501 s with every shot on the Mac (docs/gaps.md X2).

**Measured** (21 Nov 2026; the Mac under other renders, load ~30):

Wall-clock seconds on the owner's Mac under other renders (load 10-46), edit `cut`, 24 fps, 1920x1080. "plan" is
inside each figure and is mostly the film check that `build` runs (demo-cams ~60-85 s, park-day ~460 s).

| film | whole (`render --out`) | one shot, cold | 3 hosts, final | 3 hosts, `--preview` | all cached |
|---|---|---|---|---|---|
| demo-cams (16.4 s, 393 frames, 5 shots) | 568 | 153 (69 frames: plan 78 + render 75) | 643 (every shot has a bubble: all 5 on the Mac) | 292 (3 shots on Linux) | 88 (check + join) |
| park-day (36 s, 858 frames, 14 shots) | 1952 | 562 (41 frames: plan 462 + render 99) | 1063 (plan 469; 10 text-free shots on Linux, 4 on the Mac) | 991 (11 on Linux) | not measured (88 s on demo-cams was mostly its check; see the reuse figure below) |

`bin/film loop films/demo-cams.yaml --shot 4` with the clip cached: 120 s (check 67 s, 3 stills, the sheet, faults).
Every joined film had the whole render's frame count (393, 858).
With the built page reused (film and engine unchanged): demo-cams re-rendered from the cache in **11 s** (plan 9.3 s,
join 1.4 s) against 88 s before the reuse. Its cold shot-by-shot render on the Mac alone took 503 s (whole: 568 s).

What the numbers said (21 Nov, before X2 lifted the text rule): on a film with dialogue in every shot, the final render
stayed on the Mac, so it was no faster than a whole render; a re-render of one shot is the win (one shot's frames, not the film's). Spread over
hosts, park-day took 54% of the whole render's time. The longest shot bounds it, and massedcomputemain was slow
(400-530 s for a ~60-frame shot with 3 workers there, against ~100-200 s on the Spark), so give it 1-2 workers or
use it for previews. The check is now the largest fixed cost of a pass: the built page is reused while the film and
the engine files are unchanged (render/shots.py `built_page`), so a re-render with nothing changed skips it.
**Limits:** Linux frames are not bit-identical even without text (edge anti-aliasing: on park-day frame 460, 3% of
pixels differ, 0.03% by more than 16 levels, invisible at full size), and the output says so whenever a Linux clip is
in it. The fingerprint is conservative: any byte change to an engine file or `bin/render` re-renders every shot.

## Later (not built)

A screenplay mode (a small Fountain subset: `INT. KITCHEN`, `NANA walks to the kettle.`, `NANA: Nearly ready.`) could
compile into this YAML and show the YAML it made. It would be a front end only, never a second source of truth; an
agent writing a film should write the YAML against the schema.
