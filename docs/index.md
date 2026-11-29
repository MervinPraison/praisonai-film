---
title: PraisonAI Film
description: Turn a short plain-English YAML script into an animated MP4 locally — switch styles in one line and revise in seconds.
---

# PraisonAI Film

**PraisonAI Film** (`aifilm`) turns a short, human-readable `film.yaml` file into an animated **MP4 video** right on your own computer.

No timeline software. No cloud account. No waiting on external servers. Edit one line — a title, a spoken line, weather, a camera angle, or the visual style — and render a fresh cut in seconds.

![Animated preview of the starter film rendered by PraisonAI Film](images/demo-starter.gif)

```mermaid
flowchart LR
  A["1. Create Project<br/>aifilm new hello"] --> B["2. Edit film.yaml<br/>Title · Cast · Style"]
  B --> C["3. Render MP4<br/>aifilm render"]
  C --> D["4. Revise Fast<br/>Change 1 line & re-render"]
```

## Live Animated Demos

| Style Switching & 60-Second Client Revisions | Twilight Rain & Streetlamps |
| :---: | :---: |
| ![Style Switching and Client Revisions](images/demo-revision-compare.gif) | ![Twilight Rain and Streetlamps](images/demo-rain-dusk.gif) |
| **Winter Snow & Sculpted Cast** | **Night Lighting, Speech Bubbles & Moods** |
| ![Winter Snow and Sculpted Cast](images/demo-snow-robot.gif) | ![Night Lighting and Facial Moods](images/demo-movie-night.gif) |

## Make Your First Film in 4 Simple Steps

1. **Install `aifilm`** and its one-time local video tools (`ffmpeg` + Chromium). See [Step-by-Step Setup](getting-started/install.md).
2. **Create a starter folder:**
   ```bash
   aifilm new hello
   ```
3. **Render your first MP4 preview:**
   ```bash
   aifilm render hello/film.yaml --out hello.mp4
   ```
4. **Edit one line** in `hello/film.yaml` (change `title:` or `style:`) and render a revised cut:
   ```bash
   aifilm render hello/film.yaml --out revision.mp4
   ```

## Every Single Feature on Its Own Dedicated Page

| Category | Feature | Dedicated Guide |
|---|---|---|
| **Script** | Plain YAML structure & VS Code autocomplete | [How film.yaml Works](features/film-yaml.md) |
| **World** | 7 ready-made sets & automatic cutaway walls | [Built-in Sets](features/sets.md) |
| **World** | 39 modular props, `atop:`, and named anchors | [Modular Props](features/props.md) |
| **World** | Procedural generators, auto-dressing & capacity-checked stage marks | [Generators & Stage Marks](features/generators-and-marks.md) |
| **Atmosphere** | Rain, snow, fog, wind, dawn/golden/dusk/night & 4 seasons | [Weather, Time & Seasons](features/weather-and-seasons.md) |
| **Atmosphere** | World-anchored hills, skyline, treeline & sea horizons | [Horizon Backdrops](features/backdrops.md) |
| **Characters** | 11 library characters, 6 body kinds, outfits & palettes | [Cast & Characters](features/cast.md) |
| **Characters** | Automatic blinking, breathing & dialogue moods | [Life & Moods](features/life-and-moods.md) |
| **Motion** | 26 actions, simple `at`/`after`/`with` timing & smart routing | [Actions & Timing](features/actions.md) |
| **Dialogue** | Face-safe speech bubbles, bottom captions & title cards | [Dialogue & Cards](features/dialogue.md) |
| **Audio** | Dedicated guides for every voice provider (**ElevenLabs**, **OpenAI**, **Ollama**, **LM Studio**, **Kokoro**, **Edge**, **Piper**, **System**, **Files**) & ducked `music:` | [Audio & Voices Hub](audio-guide/index.md) |
| **Camera** | 16 camera presets, obstruction avoidance & smooth blends | [Camera Presets](features/cameras.md) |
| **Camera** | Automatic director editing (`classic`, `cinematic`, `documentary`) | [Automatic Director Editing](features/auto-editing.md) |
| **Camera** | Dutch roll, handheld shake, impulse & film shot sizes (`ELS`–`ECU`) | [Camera Effects & Shot Sizes](features/camera-effects.md) |
| **Craft** | Animate on twos, hand-drawn ink boil, wobble & custom palettes | [Looks & Line Boil](features/looks-and-texture.md) |
| **Output** | Landscape `16x9`, vertical Shorts `9x16` & world-locked lighting | [Formats & Lighting](features/formats-and-lighting.md) |
| **Output** | Default transparent **`PraisonAI Film`** corner watermark (`watermark: false`) | [Transparent Watermark](features/watermark.md) |
| **Styles** | All 6 built-in styles (`studio_ink`, `realistic`, `clean_vector`, `storybook_watercolor`, `riso_print`, `blueprint_ink`) | [Visual Style Gallery](styles-guide/index.md) |
| **Styles** | Live interactive style switcher & custom Python style plugins | [Live Switcher](styles-guide/live-switcher.md) · [Custom Style Packs](styles-guide/custom-styles.md) |
| **Workflow** | CLI commands, Python SDK, G0–G3 quality gates, Fountain import & offline portability | [CLI](guides/cli-reference.md) · [SDK](guides/python-sdk.md) · [Quality Gates](guides/quality-gates.md) · [Fountain Import](guides/screenplay-import.md) · [Offline & Portability](guides/offline-and-portability.md) |

## Licensing at a Glance

- **Personal, non-commercial use:** **Free**, including full-HD 1920×1080 local export with the default transparent **`PraisonAI Film`** corner watermark.
- **Commercial use:** Requires a separate paid commercial licence from [PraisonAI](https://praison.ai/) (licensed projects can disable the watermark with `watermark: false`). See [Licensing & Commercial Use](reference/licensing.md).
