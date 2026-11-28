# PraisonAI Film (`praisonai-film`)

**Start with the [creator quickstart](packages/pypi/aifilm/README.md)** to install `aifilm 0.1.0`, make an editable project and render its first MP4. Free for personal non-commercial use. Commercial engine use requires a separate paid licence ([PraisonAI](https://praison.ai/)).

![A frame from the two-second starter film](docs/first-film.jpg)

Contributors can find build commands, module boundaries and release checks in the [package guide](docs/packaging.md).

## Engine and studio integration


> **See every option first: the [Motion Gallery](https://claude.ai/artifact/EKVWLDAwKyNFjceH2FP9en)** — one silent sample of every effect, beat, scene, device, drawn style and film. Find one from the command line: `auto-video motion catalog search "what the viewer must see"` (ranked, with each sample's path), `motion catalog show NAME` (YAML + sample), `motion catalog gallery [--missing]` (coverage and gaps). Data: `assets/motion/gallery.yaml`; which tool is which: [docs/visuals.md](https://github.com/MervinPraison/auto-video/blob/main/docs/visuals.md).

Private. Isometric worlds, characters, modular visual styles, and short films built on the `praisonai-motion`
isometric SVG engine (`src/engine.js`) and recorded frame by frame for auto-video.

- **The core engine** (`src/engine.js`) is our clean-room orthographic 3D-to-2D SVG rendering engine.
- **Modular visual styles** (`styles/`, `src/draw.js`, `src/style.js`, `src/canvas.js`) let any film render in `studio_ink` (default), `clean_vector`, `storybook_watercolor`, `riso_print`, `blueprint_ink`, `realistic`, or external third-party Style Packs (see [docs/styles.md](docs/styles.md)). Generated films include a subtle transparent `PraisonAI Film` corner watermark by default (`watermark: false` disables it).
- **Our film layer** (`src/`) loads on top of it:

| File | What it adds |
|---|---|
| `src/util.js` | vector helpers, `ball`, `slab`, `polyF`, `makePath` (a walking path: length, point, heading) |
| `src/rig.js` | `person(p, look, held)`: a jointed character (hips, knees, ankles, shoulders, elbows, head) with a walk cycle driven by distance walked, plus reach, hold and wave |
| `src/world.js` | a garden kit: `house` (walls, door that opens, roof, chimney), `tree`, `bush`, `mailbox`, `stones`, `letterSvg`, and each one's shadow points |
| `src/camera.js` | keyframed cameras (`t, yaw, pitch, c or 'follow', e, lift`), framing, `setView` (eye level to straight down, past core's 6-78 deg clamp), `worldLight` (the sun stays put when the camera turns) |
| `src/film.js` | `mountFilm({...})`: several cameras, edits that cut between them, a title card, and the seek contract |
| `src/stage.js` | the film compiler: a film spec (from YAML) -> `mountFilm` config: the set and cast, the action planned into poses and prop states (`at` / `after` / `with`), walking round props, the scene with a near plane and cutaway walls, speech bubbles and captions, meaning checks |
| `src/edit.js` | the automatic edit: cuts by scene type (establish, conversation, moving, arriving, using, gesture), the 180-degree line, 30 degrees between shots, shots of at least 1.6 s, `seed:` |
| `src/actions/*.js` | 26 actions, one file each: walk, run, turn, face, wait, sit, stand, wave, point, say, nod, look, reach, take, put, give, open, close, set, follow, jump, fly, drive, enter, exit, keys |
| `src/cameras/*.js` | 16 camera presets, one file each: master, wide, follow, closeup, medium, two_shot, over_shoulder, low, eye_level, top, reverse, orbit, dolly_in, crane, tracking, keys |

- **Scenes** (`scenes/<name>/`: `scene.yaml` + page). auto-video's `motion scene` finds them here (it also searches
  its own `assets/motion/scenes/`):

| Scene | What it is |
|---|---|
| `sorter` | the hand-inked sorting machine from Gemini Decision 1 (built-in clips hook3, sort, unsure, five, ...; or a spec) |
| `miras-letter` | a garden, Mira, seven cameras; edits `film` (one moving camera) and `cut` (several angles cut together); `cam:<name>` = one camera's coverage |

## The seek contract

A page defines `window.__seek(name, t)`: it draws time `t` of clip `name` and returns the clip's duration. Each frame
is a pure function of time, so a render is exact and repeatable, and any camera can re-shoot the same action.

## Render

```bash
bin/render scenes/miras-letter/miras-letter.html --clip cut --out out/cut.mp4          # every frame -> MP4
bin/render scenes/miras-letter/miras-letter.html --clip cam:low --stills 6,11 --dir out # stills
bin/render scenes/sorter/sorter.html --clip hook3 --query fmt=16 --out out/hook3.mp4
```

From auto-video: list `template: miras-letter, clip: cut` in a project's `motion/scenes.yaml`, then
`auto-video motion scene render -p <id>`. auto-video looks for this package at `$PRAISONAI_MOTION_HOME`, else
`~/praisonai-motion`.

Measured on the owner's Mac (16 Nov 2026): 0.60 s a frame at 1920x1080 (18 s at 24 fps = 432 frames in 261 s).

## Start a new film: one YAML file

```bash
bin/film new picnic --set park        # films/picnic.yaml: a set, a cast, the action, cameras, an automatic cut
bin/film check films/picnic.yaml      # every problem, with its line ("did you mean ...?"); --explain-edit
bin/film sheet films/picnic.yaml      # one PNG: every camera at six moments
bin/film gate films/picnic.yaml       # G0 lint, G1 simulation, G2 shots, G3 keyframe stills: stops at the first failure; render needs its pass
bin/film render films/picnic.yaml --edit cut --out out/films/picnic.mp4
bin/film build films/picnic.yaml      # scenes/picnic/ for auto-video's `motion scene`
```

How to write one, and how to add your own prop, character, action or camera in one file: [docs/films.md](docs/films.md);
every name you can use: [docs/film-reference.md](docs/film-reference.md) (generated); editors autocomplete from
`schema/film.schema.json`.

| Film | What it is |
|---|---|
| `films/miras-letter.yaml` | Mira's letter rebuilt from YAML: the same story, seven cameras, the hand-written cut and an automatic one |
| `films/street-corner.yaml` | two friends (one with a dog) meet outside the bakery and sit on the bench |
| `films/tea-time.yaml` | Nana makes tea and sits down; the cat follows |
| `films/park-day.yaml` | a boy and his grandmother at the pond; a bird flies down and away |

The hand-written way still works: copy `scenes/miras-letter/` and change `story(t)`, `scene(st)`, `CAMERAS`, `EDITS`.

## Tests

```bash
python3 -m pytest tests -q
```

Every scene loads and seeks with no page errors; the same time renders the same pixels twice; the `film` edit's frames
match the stored reference hashes.

## Licence

PraisonAI Film (`praisonai-motion`) is free for personal, non-commercial use. Commercial use requires a separate paid licence from PraisonAI. [Engine licence](LICENSE) · [Bundled font licences](fonts/README.md)

## Package manifests

The [Python creator distribution](packages/pypi/aifilm/pyproject.toml) builds `aifilm 0.1.0`. The npm name is reserved for future use.
