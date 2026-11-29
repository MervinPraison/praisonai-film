---
title: CLI Command Reference
description: Complete reference for every aifilm command and option — doctor, new, render, and style management.
---

# CLI Command Reference

Every creator workflow is available from one simple command: **`aifilm`**.

## Quick Summary

| Command | Purpose |
|---|---|
| `aifilm --version` | Show the installed `aifilm` version (`0.1.0`) |
| `aifilm doctor` | Verify FFmpeg (`libx264`), Playwright Chromium, and ready audio providers |
| `aifilm new <dir>` | Create a portable starter project (`film.yaml` + `film.schema.json`) |
| `aifilm check <film> [--style ...]` | Validate `film.yaml` syntax, staging, cameras, and audio file paths without rendering |
| `aifilm list [--json]` | List every built-in set, prop, character, action, camera, outfit, theme, and style |
| `aifilm expand <film>` | Expand a film and its generated set into plain editable YAML |
| `aifilm from-script <story.fountain>` | Convert a Fountain screenplay straight into valid `film.yaml` |
| `aifilm render <film> --out <mp4>` | Render a fast preview or gated full-HD MP4 (silent or voiced with `--audio`) |
| `aifilm audio providers` | List all 10 TTS voice providers and show which ones are ready right now |
| `aifilm audio test [--provider ...]` | Synthesize a quick test voice `.mp3` clip before rendering |
| `aifilm style list` | List all built-in and installed third-party visual styles |
| `aifilm style new <name> [--package]` | Scaffold a new custom visual style pack |
| `aifilm style validate <name> [--film <yaml>]` | Check a style pack against the film quality gates |
| `aifilm style switcher <film> [--out html]` | Build a standalone interactive HTML page to swap all 6 styles live |

---

## `aifilm doctor`

Checks that FFmpeg with H.264 (`libx264`) encoding and Playwright's headless Chromium shell can launch locally.

```bash
aifilm doctor
```

---

## `aifilm new <directory>`

Creates a standalone project directory containing `film.yaml` and a local copy of `film.schema.json` for editor autocomplete.

```bash
aifilm new my-explainer
```

---

## `aifilm render <film.yaml> --out <output.mp4>`

Compiles and renders your film locally to an H.264 MP4 file.

| Flag | Default | Description |
|---|---|---|
| `--out <path>` | *(required)* | Destination `.mp4` path |
| `--edit <name>` | `cut` | Which edit (or `cam:<name>`) from `film.yaml` to render |
| `--style <name>` | From `film.yaml` | Temporarily override the visual style (`realistic`, `blueprint_ink`, etc.) |
| `--audio [provider]` | From `film.yaml` | Enable automatic voiceover (`auto`, `system`, `edge`, `ollama`, `kokoro`, `piper`, `lmstudio`, `openai-compatible`, `openai`, `elevenlabs`, `file`) |
| `--no-audio` | Off | Render silently even if `film.yaml` enables `audio:` |
| `--final` | Off (preview) | Run G0–G3 quality gates and render full-HD (`1920×1080` or `1080×1920`) at 24 fps |
| `--overwrite` | Off (protected) | Allow replacing an existing output `.mp4` file |

### Examples

```bash
# Fast 640x360 @ 12 fps preview
aifilm render hello/film.yaml --out hello.mp4

# Preview in Realistic 3D style
aifilm render hello/film.yaml --style realistic --out realistic.mp4

# Render a specific camera only
aifilm render hello/film.yaml --edit cam:portrait --out camera-check.mp4

# Gated full-HD 1920x1080 @ 24 fps final export
aifilm render hello/film.yaml --final --out hello-hd.mp4 --overwrite
```

---

## `aifilm style`

Manage built-in and third-party style packs:

```bash
aifilm style list
aifilm style new my_style --package
aifilm style validate my_style --film hello/film.yaml
```
