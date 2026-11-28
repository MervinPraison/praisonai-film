---
title: PraisonAI Film
description: Turn a short plain-English YAML script into an animated MP4 locally — switch styles in one line and revise in seconds.
---

# PraisonAI Film

**PraisonAI Film** (`aifilm`) turns a short, human-readable `film.yaml` file into an animated **MP4 video** right on your own computer.

No timeline software. No cloud account. No waiting on external servers. Edit one line — a title, a spoken line, a camera angle, or the visual style — and render a fresh cut in seconds.

![First animated film rendered by PraisonAI Film](images/hero-first-film.jpg)

```mermaid
flowchart LR
  A["1. Create Project<br/>aifilm new hello"] --> B["2. Edit film.yaml<br/>Title · Cast · Style"]
  B --> C["3. Render MP4<br/>aifilm render"]
  C --> D["4. Revise Fast<br/>Change 1 line & re-render"]
```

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

## Every Feature on Its Own Dedicated Page

| Feature | What It Does for You | Dedicated Guide |
|---|---|---|
| **Plain YAML Scripts** | Describe scenes like a checklist with live VS Code autocomplete. | [How film.yaml Works](features/film-yaml.md) |
| **7 Built-in Sets** | Garden, park, street corner, cafe, kitchen, living room, and office with automatic cutaway walls. | [Built-in Sets](features/sets.md) |
| **39 Modular Props** | Place furniture, tech gear, and outdoor props with named anchor spots (`atop:`, `bench.front`). | [Modular Props](features/props.md) |
| **11 Characters & 6 Kinds** | People, pets, and robots with outfits, palettes, proportions, blinking, breathing, and moods. | [Cast & Characters](features/cast.md) |
| **26 Actions & Routing** | Walk, run, sit, wave, open, give, and more — with automatic obstacle and zebra-crossing routing. | [Actions & Timing](features/actions.md) |
| **Dialogue & Title Cards** | Face-safe comic speech bubbles, bottom captions, and styled opening title cards. | [Dialogue & Cards](features/dialogue.md) |
| **16 Camera Presets** | Wide, medium, close-up, two-shot, over-shoulder, orbit, dolly, follow, and smooth blends. | [Camera Presets](features/cameras.md) |
| **Automatic Director** | Let `edits: {cut: auto}` cut your scene in `classic`, `cinematic`, or `documentary` style. | [Auto-Editing](features/auto-editing.md) |
| **16:9, 9:16 & Lighting** | Landscape HD (`1920×1080`), vertical Shorts (`1080×1920`), and world-locked directional sunlight. | [Formats & Lighting](features/formats-and-lighting.md) |
| **6 Built-in Visual Styles** | Switch between `studio_ink`, `realistic`, `clean_vector`, `storybook_watercolor`, `riso_print`, and `blueprint_ink`. | [Visual Style Gallery](styles-guide/index.md) |
| **Custom Style Packs** | Scaffold, extend, validate, and install reusable Python style plugins. | [Custom Style Packs](styles-guide/custom-styles.md) |
| **Transparent Watermark** | Subtle transparent **`PraisonAI Film`** corner marker enabled by default (`watermark: false` for commercial licences). | [Watermark](features/watermark.md) |
| **Quality Gates (`--final`)** | Automatic G0–G3 checks verify syntax, routing, framing, and faces before full-HD export. | [Quality Gates](guides/quality-gates.md) |
| **Offline & Portable** | Zero cloud uploads, portable project folders, safe output protection, and external caching. | [Offline & Portability](guides/offline-and-portability.md) |
| **CLI & Python SDK** | One simple `aifilm` CLI plus a 4-line Python API for batch rendering and automation. | [CLI](guides/cli-reference.md) · [SDK](guides/python-sdk.md) |

## Licensing at a Glance

- **Personal, non-commercial use:** **Free**, including full-HD 1920×1080 local export with the default transparent **`PraisonAI Film`** corner watermark.
- **Commercial use:** Requires a separate paid commercial licence from [PraisonAI](https://praison.ai/) (licensed projects can disable the watermark with `watermark: false`). See [Licensing & Commercial Use](reference/licensing.md).
