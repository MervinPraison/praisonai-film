# PraisonAI Film (`aifilm`)

**Turn a short plain-English YAML script into an animated MP4 video on your own computer — switch visual styles in one line and revise in seconds.**

[![Website](https://img.shields.io/badge/Docs-film.praison.ai-blue)](https://film.praison.ai)
[![PyPI](https://img.shields.io/pypi/v/aifilm?label=PyPI%20aifilm)](https://pypi.org/project/aifilm/)
[![License](https://img.shields.io/badge/License-Personal%20Free%20%7C%20Commercial-green)](./LICENSE)

<img alt="Animated starter film rendered locally by PraisonAI Film" src="./docs/images/demo-starter.gif" width="640" />

No timeline editor. No cloud uploads. Edit one line — a title, dialogue, weather, camera angle, or visual style — and render a fresh MP4 offline.

**Full Interactive Documentation:** **[https://film.praison.ai](https://film.praison.ai)**

---

## Live Animated Demos

| Style Switching & 60-Second Client Revisions | Twilight Rain & Streetlamps (`env: {time: dusk, weather: rain}`) |
| :---: | :---: |
| <img alt="Animated transition across Studio Ink, Realistic 3D, and Client Revision V2" src="./docs/images/demo-revision-compare.gif" width="420" /> | <img alt="Rainy dusk street corner animation" src="./docs/images/demo-rain-dusk.gif" width="420" /> |
| **Winter Snow & Sculpted Cast (`env: {weather: snow}`)** | **Night Lighting, Speech Bubbles & Moods (`env: {time: night}`)** |
| <img alt="Snowy garden with robot, human, and fox animation" src="./docs/images/demo-snow-robot.gif" width="420" /> | <img alt="Indoor night lighting, speech bubbles, and facial moods animation" src="./docs/images/demo-movie-night.gif" width="420" /> |

---

## Step-by-Step Guide (5 Minutes)

> Verified on **macOS** and **Ubuntu / Debian Linux** with Python 3.10+ *(Windows is currently unverified)*.

### Step 1 — Install `aifilm`

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install aifilm
```

### Step 2 — Install FFmpeg & Headless Chromium (One-Time)

- **macOS:**
  ```bash
  brew install ffmpeg
  python -m playwright install --only-shell chromium
  ```
- **Ubuntu / Debian Linux:**
  ```bash
  sudo apt update && sudo apt install -y ffmpeg libatomic1
  python -m playwright install --with-deps --only-shell chromium
  ```

Verify everything is ready:

```bash
aifilm doctor
```

### Step 3 — Create & Render Your First Film

```bash
aifilm new hello
aifilm render hello/film.yaml --out hello.mp4
```

Open **`hello.mp4`** — your first animated video is ready!

### Step 4 — Change One Line & Render a Revision

Open **`hello/film.yaml`** in any text editor, change `title: Hello from Film` to `title: Second take`, save, and run:

```bash
aifilm render hello/film.yaml --out revision.mp4
```

Switch styles or export **Full-HD (1920×1080)** in one command:

```bash
# Switch to Realistic 3D style in one command
aifilm render hello/film.yaml --style realistic --out realistic.mp4

# Export Full-HD 1920x1080 @ 24 fps with automatic quality checks
aifilm render hello/film.yaml --final --out hello-hd.mp4
```

---

## Every Single Feature Explained (Dedicated Pages)

| Feature | What You Can Do | Dedicated Page |
|---|---|---|
| **Plain YAML Scripts** | Write scenes like a checklist (`set`, `cast`, `action`, `cameras`, `edits`) with VS Code autocomplete. | [How film.yaml Works](docs/features/film-yaml.md) |
| **7 Built-in Sets** | Pick `garden`, `park`, `street_corner`, `cafe`, `kitchen`, `living_room`, or `office` with automatic cutaway walls. | [Built-in Sets](docs/features/sets.md) |
| **39 Modular Props** | Place furniture, tech gear, and outdoor props (`atop:`, named anchors, override set props by ID). | [Modular Props](docs/features/props.md) |
| **Generators & Stage Marks** | Procedural `kitchen`/`park`/`street` generators, auto-dressing, and capacity-checked `mark.A` spots. | [Generators & Marks](docs/features/generators-and-marks.md) |
| **Weather, Time & Seasons** | Add `rain`, `snow`, `fog`, `wind`, `dawn`/`golden`/`dusk`/`night` lighting, and all 4 seasons. | [Weather & Seasons](docs/features/weather-and-seasons.md) |
| **Horizon Backdrops** | World-anchored `hills`, `skyline` (with lit night windows), `treeline`, and `sea` parallax horizons. | [Horizon Backdrops](docs/features/backdrops.md) |
| **11 Characters & 6 Kinds** | People, pets, and robots (`human`, `dog`, `quad`, `cat`, `bird`, `robot`) with outfits, palettes, and proportions. | [Cast & Characters](docs/features/cast.md) |
| **Natural Life & Moods** | Automatic blinking, head-turn blinks, breathing, and expressive dialogue moods (`happy`, `sad`, `surprised`). | [Life & Moods](docs/features/life-and-moods.md) |
| **26 Actions & Routing** | `walk`, `run`, `sit`, `wave`, `say`, `open`, `give`, `point`, and more — with automatic obstacle & crossing routing. | [Actions & Timing](docs/features/actions.md) |
| **Dialogue & Title Cards** | Face-safe comic speech bubbles, optional bottom captions (`captions: true`), and styled opening title cards. | [Dialogue & Cards](docs/features/dialogue.md) |
| **Audio, Voices & Music** | Automatic lip-synced spoken dialogue across 10 providers (**[ElevenLabs](docs/audio-guide/elevenlabs.md)**, **[OpenAI](docs/audio-guide/openai.md)**, **[Ollama](docs/audio-guide/ollama.md)**, **[Kokoro](docs/audio-guide/kokoro.md)**, **[LM Studio](docs/audio-guide/lmstudio.md)**, **[Edge](docs/audio-guide/edge.md)**, **[Piper](docs/audio-guide/piper.md)**, **[System](docs/audio-guide/system.md)**, **[Files](docs/audio-guide/prerecorded-files.md)**) + **[Music & Ducking](docs/audio-guide/music-and-ducking.md)**. | [Audio & Voices Hub](docs/audio-guide/index.md) |
| **16 Camera Presets** | `wide`, `medium`, `closeup`, `two_shot`, `over_shoulder`, `follow`, `orbit`, `dolly_in`, `crane`, and smooth blends. | [Camera Presets](docs/features/cameras.md) |
| **Automatic Director** | Set `edits: {cut: auto}` to cut scenes automatically in `classic`, `cinematic`, or `documentary` style. | [Auto-Editing](docs/features/auto-editing.md) |
| **Camera Effects & Shot Sizes** | Dutch `roll`, handheld `shake`, impact `impulse`, and classic film shot sizes (`ELS` through `ECU`). | [Camera Effects](docs/features/camera-effects.md) |
| **Hand-Drawn Looks & Boil** | Animate on twos (`12`), organic ink boil, line wobble, and custom ink/shadow palettes (`look: storybook`). | [Looks & Line Boil](docs/features/looks-and-texture.md) |
| **16:9, 9:16 & Lighting** | Landscape HD (`1920×1080`), vertical Shorts (`1080×1920`), and world-locked directional sun lighting. | [Formats & Lighting](docs/features/formats-and-lighting.md) |
| **6 Built-in Visual Styles** | Switch between `studio_ink`, `realistic`, `clean_vector`, `storybook_watercolor`, `riso_print`, and `blueprint_ink`. | [Visual Style Gallery](docs/styles-guide/index.md) |
| **Live Style Switcher** | Switch styles instantaneously in the browser or CLI with frame-locked edits. | [Live Switcher](docs/styles-guide/live-switcher.md) |
| **Custom Style Plugins** | Scaffold, inherit (`extends:`), validate, and install your own style packs without affecting older styles. | [Custom Style Packs](docs/styles-guide/custom-styles.md) |
| **Transparent Watermark** | Generated films include a subtle transparent **`PraisonAI Film`** corner marker by default (`watermark: false` for commercial licences). | [Watermark](docs/features/watermark.md) |
| **Quality Gates (`--final`)** | Automatic G0–G3 checks verify syntax, collisions, framing, and faces before full-HD export. | [Quality Gates](docs/guides/quality-gates.md) |
| **Screenplay Import** | Convert standard Fountain (`.fountain`) screenplays straight into valid `film.yaml`. | [Fountain Import](docs/guides/screenplay-import.md) |
| **Offline & Portable** | 100% offline rendering, zero telemetry, movable project folders, and protected `.mp4` outputs. | [Offline & Portability](docs/guides/offline-and-portability.md) |
| **CLI & Python SDK** | One simple `aifilm` CLI plus a 4-line Python API (`new_project`, `render`) for batch automation. | [CLI](docs/guides/cli-reference.md) · [Python SDK](docs/guides/python-sdk.md) |

---

## All 6 Built-In Visual Styles

Switch styles with `--style <name>` or `style: <name>` in `film.yaml`:

| [`studio_ink`](docs/styles-guide/studio-ink.md) *(Default)* | [`realistic`](docs/styles-guide/realistic.md) *(Sculpted 3D)* |
| :---: | :---: |
| <img alt="studio_ink style" src="./docs/images/style-studio-ink.jpg" width="420" /> | <img alt="realistic style" src="./docs/images/style-realistic.jpg" width="420" /> |
| **[`clean_vector`](docs/styles-guide/clean-vector.md)** | **[`storybook_watercolor`](docs/styles-guide/storybook-watercolor.md)** |
| <img alt="clean_vector style" src="./docs/images/style-clean-vector.jpg" width="420" /> | <img alt="storybook_watercolor style" src="./docs/images/style-storybook-watercolor.jpg" width="420" /> |
| **[`riso_print`](docs/styles-guide/riso-print.md)** | **[`blueprint_ink`](docs/styles-guide/blueprint-ink.md)** |
| <img alt="riso_print style" src="./docs/images/style-riso-print.jpg" width="420" /> | <img alt="blueprint_ink style" src="./docs/images/style-blueprint-ink.jpg" width="420" /> |

---

## Python Example

```python
from aifilm import new_project, render

film = new_project("greeting")
render(film, "greeting.mp4", style="realistic")
```

---

## Documentation Website (`PraisonAIUI`)

Visit **[https://film.praison.ai](https://film.praison.ai)** for searchable, step-by-step documentation across four menus (**Get Started**, **Visual Styles**, **Audio & Voices**, and **Guides & Reference**), or browse [`docs/`](./docs/) directly.

---

## Licensing

- **Personal, non-commercial use:** **Free**, including full-HD 1920×1080 local export with the default transparent **`PraisonAI Film`** corner watermark. See [LICENSE](./LICENSE).
- **Commercial use:** Requires a separate paid commercial licence from **[PraisonAI](https://praison.ai/)** (licensed commercial projects may disable the watermark with `watermark: false`).
- **Bundled fonts:** Nunito Sans, JetBrains Mono, and Inter are licensed under the SIL Open Font License 1.1 ([fonts/README.md](./fonts/README.md)).
