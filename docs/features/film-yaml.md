---
title: How a Film File Works
description: Plain-English guide to every top-level setting in film.yaml — title, size, style, watermark, set, cast, action, cameras, and edits.
---

# How a Film File Works

Every PraisonAI Film project is driven by a single plain-text file: **`film.yaml`**. You do not need to write code — each section answers one simple question about your scene.

## Anatomy of `film.yaml`

```yaml
title: Morning Coffee          # Title shown on the opening pill card
card_seconds: 2.0              # How long the title card stays visible
size: 16x9                     # 16x9 (landscape) or 9x16 (vertical Short/Reel)
style: studio_ink              # Visual style pack (6 built-in or custom)
duration: auto                 # Exact seconds, or auto (last action + tail)
tail: 1.0                      # Extra pause after the last action (seconds)
captions: true                 # Show spoken lines as bottom captions too
bubbles: true                  # Show comic speech bubbles (false hides them)
watermark: "PraisonAI Film"    # Default transparent corner marker (false hides it)

set: cafe                      # Where the scene takes place

cast:                          # Who is in the scene
  mira: {from: mira, at: [40, 20]}
  sam:  {from: sam,  at: [-20, 20], facing: mira}

action:                        # What happens, step by step
  - {who: mira, do: wave, at: 0, dur: 1.2}
  - {who: mira, do: say, after: prev, text: "Ready to film?"}

cameras:                       # Optional named camera setups
  overview: {preset: master}

edits:                         # How shots are cut together
  cut: auto                    # Automatic director editing, or manual [[t, cam], ...]
```

## Every Top-Level Option (With Visual Examples)

Click any setting name below to see real before-and-after visuals and animated GIFs of what changes when you edit it:

| Key | Default | What It Controls | Visual Guide |
|---|---|---|---|
| `title` / `card` / `card_seconds` | Uppercase `title`, `2.4s` | Opening title pill text and duration (`card: false` hides it) | [Dialogue & Cards](dialogue.md) |
| `name` / `doc` / `notes` | File stem / *(none)* | Built scene folder `name`, one-line `doc` description, and author `notes` (ignored by renderer) | [CLI Reference](../guides/cli-reference.md) |
| `size` | `16x9` | Landscape `16x9` (1920×1080) or vertical Shorts `9x16` (1080×1920) | [Formats & Lighting](formats-and-lighting.md) |
| `style` | `studio_ink` | Visual style pack (6 built-in or custom plugin) | [Visual Style Gallery](../styles-guide/index.md) |
| `look` | *(none)* | Hand-drawn cadence (`twos: 12`), ink `boil`, `wobble`, custom palette | [Looks & Line Boil](looks-and-texture.md) |
| `theme` | *(none)* | Remap named colours across the whole film (`dusk`, `winter`, or custom colour map) | [Cast, Themes & Crowds](cast.md) |
| `watermark` | `"PraisonAI Film"` | Default transparent corner marker (`false` or custom text for commercial licences) | [Watermark](watermark.md) |
| `env` | `{time: day, weather: clear}` | Time of day (`dawn`..`night`), `rain`/`snow`/`fog`, `season`, `wind` | [Weather & Seasons](weather-and-seasons.md) |
| `backdrop` | *(none)* | Horizon silhouettes (`hills`, `skyline`, `treeline`, `sea`, `auto`) | [Horizon Backdrops](backdrops.md) |
| `light` | `{az: 105, world: true}` | Directional sun angle (`az`) and world-locked shadows | [Formats & Lighting](formats-and-lighting.md) |
| `set` | *(required)* | Any of 7 ready-made sets, custom set, or `marks:` | [Built-in Sets](sets.md) · [Marks](generators-and-marks.md) |
| `props` | `[]` | Extra props (`at:`, `atop:`) or tweaks to existing set props | [Modular Props](props.md) |
| `cast` | *(required)* | Characters (`from:`, `kind:`, `wear: [...]`, `style:`, `seed:`, `voice:`) | [Cast & Outfits](cast.md) |
| `crowd` | *(none)* | Seeded background extras (`count`, `seed`, `area`, `gap`, `do: wander \| idle`) | [Cast, Themes & Crowds](cast.md) |
| `life` | `true` | Automatic blinking, breathing, head-turn blinks, and facial moods | [Life & Moods](life-and-moods.md) |
| `action` | *(required)* | Ordered actions (`walk`, `wave`, `say`, `sit`, …) with `at`/`after`/`with` | [Actions & Timing](actions.md) |
| `bubbles` / `captions` | `true` / `false` | Comic speech bubbles vs bottom subtitle captions | [Dialogue & Cards](dialogue.md) |
| `audio` | `false` *(silent)* | Automatic voiceover across 10 providers (ElevenLabs, OpenAI, Ollama, Kokoro, Edge, System, …) + ducked background `music:` | [Audio Guide](../audio-guide/index.md) |
| `cameras` | `{}` | 16 camera presets + `roll`, `shake`, `impulse`, and `size` (`LS`–`CU`) | [Cameras](cameras.md) · [Effects](camera-effects.md) |
| `edits` | `{cut: auto}` | Automatic director (`classic`/`cinematic`/`documentary`) or manual cuts & blends | [Auto-Editing](auto-editing.md) |
| `plugins` | `[]` | Optional custom `.js` / `.py` plugin files loaded relative to `film.yaml` | [Custom Style Packs](../styles-guide/custom-styles.md) |
| `duration` / `tail` | `auto` / `1.0` | Total length in seconds, or automatic end after final action + tail | [First Film](../getting-started/first-film.md) |

## Built-In Editor Autocomplete

When you create a project with `aifilm new my-film`, it places `film.schema.json` right beside `film.yaml` and links it on line 1 (`# yaml-language-server: $schema=./film.schema.json`). In VS Code (with the YAML extension), you get live autocomplete and inline descriptions for every key, set, character, action, and camera!
