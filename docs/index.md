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

## Everything You Get Out of the Box

| Feature | What It Does for You | Learn More |
|---|---|---|
| **Plain YAML Scripts** | Describe sets, characters, actions, dialogue, and cameras like a simple checklist — with built-in editor autocomplete. | [How film.yaml Works](features/film-yaml.md) |
| **6 Built-in Visual Styles** | Switch between `studio_ink`, `realistic`, `clean_vector`, `storybook_watercolor`, `riso_print`, and `blueprint_ink` without changing your story. | [Visual Style Gallery](styles-guide/index.md) |
| **7 Ready-Made Sets & 39 Props** | Pick a garden, park, street corner, cafe, kitchen, living room, or office — or customize props in one line. | [Sets & Props](features/sets-and-props.md) |
| **11 Characters & 26 Actions** | Ready-to-use people, pets, and robots that walk around props, talk with speech bubbles, wave, sit, open doors, and blink naturally. | [Cast & Actions](features/cast-and-actions.md) |
| **16 Cameras & Auto-Editing** | Let the automatic director cut between shots (`classic`, `cinematic`, `documentary`) or pin your own camera angles. | [Cameras & Editing](features/cameras-and-editing.md) |
| **Quality Checks (`--final`)** | Full-HD 1920×1080 (or 1080×1920 portrait) export runs 4 automatic quality checks and protects existing files if anything fails. | [Quality Gates](guides/quality-gates.md) |
| **Modular Custom Styles** | Scaffold, validate, and install your own reusable style packs as Python plugins without affecting existing styles. | [Custom Style Packs](styles-guide/custom-styles.md) |
| **100% Offline & Portable** | Runs locally with zero telemetry. Zip or move a project folder anywhere and it renders identically. | [Studio Revisions](guides/studio-revisions.md) |

## Licensing at a Glance

- **Personal, non-commercial use:** **Free**, including full-HD 1920×1080 local export. Generated films carry a subtle transparent **`PraisonAI Film`** corner watermark by default.
- **Commercial use:** Requires a separate paid commercial licence from [PraisonAI](https://praison.ai/) (licensed projects can disable the watermark with `watermark: false`). See [Licensing & Commercial Use](reference/licensing.md).

## Where to Go Next

- **[Step-by-Step Setup](getting-started/install.md)** — Install `aifilm`, FFmpeg, and Chromium on macOS or Ubuntu/Linux.
- **[Make & Revise Your First Film](getting-started/first-film.md)** — Complete 5-minute guided walkthrough.
- **[Visual Style Gallery](styles-guide/index.md)** — Compare all 6 built-in styles side by side.
- **[CLI Command Reference](guides/cli-reference.md)** — Every `aifilm` command and flag in one table.
