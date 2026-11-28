# Modular Visual Style Plugins (`praisonai-motion`)

`praisonai-motion` separates **story, staging, animation, and camera logic** from **visual rendering style**. Any film YAML can be rendered in any built-in, local, user-installed, or third-party pip-installable Visual Style Pack without modifying the story or the core `src/engine.js` renderer.

---

## 1. Quick Start

### Use a style in a film YAML
```yaml
title: Tea time
style: blueprint_ink
# Or with parameter overrides:
# style: {preset: clean_vector, line_weight: 0, saturation: 1.2}
# Or a local Style Pack directory path:
# style: ./my-studio-style
```

### Override style from the CLI (`--style`) & Live Interactive Switcher
```bash
bin/film style list
bin/film check films/tea-time.yaml --style riso_print
bin/film gate films/tea-time.yaml --style riso_print
bin/film stills films/tea-time.yaml --style blueprint_ink --edit cut --times 4.0,13.5,16.0
bin/film render films/tea-time.yaml --style clean_vector --edit cut --out out/tea-clean.mp4
bin/film character ada --style storybook_watercolor
bin/film style switcher films/tea-time.yaml --out out/live-switcher.html
```

Omitting `style:` (or setting `style: studio_ink`) runs the zero-overhead, byte-identical `studio_ink` fast path.
Automatic camera edits (`autoedit`) are cached independently of visual style, so switching `--style` on any film replays the edit instantaneously. In any multi-style page (`bin/film style switcher`), `window.__setStyle(name)` swaps all 7 slots, pack CSS, and canvas overlays live in milliseconds.

---

## 2. Built-in Showcase Style Packs (`styles/`)

| Name | Visual Look | Highlights |
|---|---|---|
| `studio_ink` | Default hand-inked isometric studio style + warm paper grain | Byte-identical fast path (`PM.draw._active === null`) |
| `clean_vector` | Crisp modern editorial vector | Clean cel-shading, configurable `line_weight` (or `0` lineless), flat pill bubbles |
| `storybook_watercolor` | Warm picture-book watercolor & sepia pencil | Gouache warmth wash, organic displacement filter, deterministic cold-press paper canvas |
| `riso_print` | 3-ink Risograph screen-print | Coral / teal / mustard / navy palette on warm newsprint + deterministic halftone screen |
| `blueprint_ink` | Architectural cyanotype blueprint | Prussian-blue tonal ramp, crisp chalk-white technical lines, drafting grid canvas |
| `realistic` | Physically shaded 3D studio miniature | Continuous linear-RGB Blinn-Phong + SSS wrap warmth + Fresnel rim shading, sculpted realistic 3D humans & dogs/quadrupeds (`kinds/`), soft feathered shadows, optical finish, frosted bubbles |

---

## 3. Style Pack Anatomy & 4-Tier Discovery

A Style Pack is a self-contained folder with a `style.yaml` manifest:

```text
my-style/
├── style.yaml          # required: name, api_version: 1, doc, extends, entry, css, fonts
├── style.js            # registers PM.define('style', '<name>', { ... })
├── style.css           # optional CSS for page background, speech bubbles, captions, card
├── kinds/              # optional *.js style-scoped character/kind renderers via PM.styleKind()
├── fonts/              # optional *.woff2 / *.ttf / *.otf (auto base64-inlined as @font-face)
├── palettes/           # optional *.yaml colour palettes merged into library.palettes
└── parts/              # optional *.js custom character parts
```

### Discovery Precedence (highest wins on name collision)
1. **Explicit local path**: `./my-style`, `../brand-pack`, `/abs/path/to/pack`
2. **User style directories**: colon-separated `$PRAISONAI_MOTION_STYLES` and `~/.praisonai-motion/styles/`
3. **Installed Python packages**: `importlib.metadata.entry_points(group="praisonai_motion.styles")`
4. **Built-in repo styles**: `styles/<name>/style.yaml`

All pack JS, CSS, palettes, and base64-encoded fonts are **inlined into the generated HTML** (`page_html`), so `bin/filmcache.py` and remote render hosts (`dgxspark`, `massedcomputemain`) work automatically with zero remote installation.

---

## 4. The 6-Slot Style API (`api_version: 1`)

```js
PM.define('style', 'my_style', {
  doc: 'One-line description',
  api_version: 1,
  extends: 'clean_vector',            // optional parent style (cycles detected at lint time)
  params: { line_weight: 0.7 },       // author-overridable settings
  types: { line_weight: 'number' },

  // 1. Material & shading
  material: {
    matOf(hex, sctx) { return matOf(hex); },
    shade(n, m, inner, sctx) { return inner ? toneI(n, m) : tone(n, m); },
  },

  // 2. Drawing primitives (PM.draw routes all props, kinds, parts, sets, and shadows here)
  draw: {
    fill(d, c, extra, sctx) { ... },
    face(d, c, meta, sctx) { ... },
    ink(d, w, col, meta, sctx) { ... },     // Note: preserve explicit `col` accents (stove glow, steam)
    hullInk(h, effW, w, meta, sctx) { ... },
    shadow(pts, z, clip, sctx) { ... },
  },

  // 3. Surface, filter, ink/shadow colors, and background
  surface: {
    filterId: null,                         // null = crisp vector; 'hand' = default wobble; or custom id
    defs(inkK, params, ctx) { ... },        // returns SVG <filter> / <defs> markup
    ink: '#1e2430',
    shadow: '#2b3856',
    css: 'html, body { background: #f5f3ee; }', // NEVER use !important on html/body background
    background: '',                         // SVG backdrop; auto-skipped during __PAPER_PROBE / __IDBUF
  },

  // 4. Per-frame hooks & optional deterministic 2D canvas post-stage
  frame: {
    state(st, params) { return st; },
    svg(svg, st, params, info) { return svg; }, // info = { paperProbe, solo }
    after(st, params) {},
    canvasMode: 'overlay',                  // 'overlay' (over #fig) or 'replace'
    canvas(ctx2d, canvas, st, params, h) {  // sync or async; h = { svg, VW, VH, rng(salt), rasterizeSvg() }
      // Use h.rng(salt) or PM.canvas.mulberry32(seed) — NEVER Math.random()!
    },
  },

  // 5. Speech bubbles, captions, and title card
  chrome: {
    css: '...',
    bubble(line, geom, params) { ... },     // keep .pm-b[data-who] and .pm-tail[data-who] if using tails
    caption(lines, geom, params) { ... },
  },

  // 6. G3 quality gate declarations (G0-G2 & brow_mood always enforced; face_contrast_min clamped >= 1.08)
  gate: {
    skin_warmth: 'default',                 // 'default' | 'warn' | 'skip'
    face_contrast_min: 1.1,                 // hard floor 1.08
    bubble_tail: 'default',                 // 'default' | 'none'
    night_room_light: 'default',            // 'default' | 'warn' | 'skip'
  },

  // 7. Style-scoped character/kind renderers (optional; inherited via `extends:`, never affects other styles)
  //    Can also be placed in separate files under `kinds/*.js` using `PM.styleKind('my_style', 'human', drawFn)`.
  kinds: {
    // human(pose, look, ctx, baseDraw) { ... },
    // dog(pose, look, ctx, baseDraw) { ... },
  },
});
```

---

## 5. Creating & Publishing External Style Plugins

### Scaffold a local Style Pack
```bash
bin/film style new my_studio --extends clean_vector
bin/film style validate styles/my_studio
bin/film style preview styles/my_studio
```

### Scaffold a pip-installable third-party Python package
```bash
bin/film style new studio_comic --package --out ~/my-plugins
cd ~/my-plugins/praisonai-motion-style-studio-comic
pip install -e .
bin/film style list              # now shows `studio_comic (entry_point)`
bin/film render my-story.yaml --style studio_comic --out out/comic.mp4
```

Its `pyproject.toml` registers the standard Python entry point:
```toml
[project.entry-points."praisonai_motion.styles"]
studio_comic = "pm_style_studio_comic:style_path"
```

---

## 6. Quality Gate & Determinism Contract

Every styled film is still guarded by the full G0–G3 gate (`bin/film gate FILM --style NAME`):
- **G0–G2 (never weakened)**: lint, simulation, collisions, marks, shot geometry, and blank-paper edge checks (`window.__PAPER_PROBE` automatically suspends custom backgrounds & canvas layers).
- **ID buffer (`window.__IDBUF`)**: automatically bypasses `PM.draw._active`, SVG filters, and `#pm-canvas` so `bin/film judge` stays 100% accurate.
- **G3 `style_contract`**: verifies zero JS page errors, zero `NaN`/`Infinity`/`undefined` SVG attributes, non-blank output, and byte-identical determinism across repeated seeks.
- **Gate stamp hashing**: `bin/film_gate.py` hashes `--style` and every file inside the resolved Style Pack chain, so editing a pack or switching styles automatically requires a fresh gate pass.
