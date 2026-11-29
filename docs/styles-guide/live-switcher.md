---
title: Live Style Switcher & Multi-Style Revisions
description: Preview all 6 built-in styles and custom packs live in the browser without re-compiling, and deliver multi-style revisions in seconds.
---

# Live Style Switcher & Multi-Style Revisions

PraisonAI Film lets you switch visual styles **instantaneously** — both in the CLI (`--style`) and live inside an interactive browser preview — without changing a single camera cut or action.

## Live Animated Example (Studio Ink → Realistic 3D → Revised Client Cut)

Watch the exact same scene switch from **`studio_ink`** to sculpted **`realistic`** 3D lighting, and then apply a one-line client script revision:

![Animated comparison showing Studio Ink, Realistic 3D, and Client Revision V2 with transparent PraisonAI Film watermark](../images/demo-revision-compare.gif)

---

## 1. Switch Styles from the CLI (`aifilm`)

Render the exact same `film.yaml` in multiple visual styles back-to-back:

```bash
aifilm render hello/film.yaml --style studio_ink --out cut_studio.mp4
aifilm render hello/film.yaml --style realistic --out cut_realistic.mp4
aifilm render hello/film.yaml --style clean_vector --out cut_vector.mp4
aifilm render hello/film.yaml --style blueprint_ink --out cut_blueprint.mp4
```

Because automatic camera editing uses a **style-independent cache key**, camera cuts stay locked frame-for-frame when comparing styles!

---

## 2. Interactive Live Browser Switcher

When previewing a compiled scene page from the repository checkout, you can build an interactive side-by-side style switcher HTML page or call `window.__setStyle(name)` live in the browser:

```bash
python3 bin/film style switcher films/street-corner.yaml --out switcher.html
```

Open `switcher.html` to scrub the timeline and swap live across all 6 built-in styles (`studio_ink`, `realistic`, `clean_vector`, `storybook_watercolor`, `riso_print`, `blueprint_ink`) in real time with zero page reload.
