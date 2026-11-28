---
title: Cameras & Automatic Editing
description: Let PraisonAI Film's automatic director cut your scenes, or compose shots with 16 camera presets, pins, and smooth blends.
---

# Cameras & Automatic Editing

Good framing makes an explainer feel like a real film. PraisonAI Film gives you **two easy ways** to shoot any scene: automatic director editing, or manual camera shots.

---

## Option 1: Automatic Editing (`edits: {cut: auto}`)

Just write:

```yaml
edits:
  cut: auto
```

The built-in director automatically chooses camera angles, respects the 180-degree continuity line, avoids blocked faces and cut-off heads, and cuts on action.

You can pick from **3 built-in director styles**:

```yaml
edits:
  cut:
    auto: true
    style: cinematic   # classic | cinematic | documentary
```

- **`classic`** — Balanced establishing shots, medium coverage, and clean cuts.
- **`cinematic`** — Dramatic framing, closer reactions, and expressive angles.
- **`documentary`** — Grounded eye-level coverage that follows the action naturally.

---

## Option 2: Named Cameras (16 Built-In Presets)

Define your own cameras under `cameras:` and list when each shot starts under `edits:`:

```yaml
cameras:
  opening: {preset: wide}
  host:    {preset: medium, who: mira}
  closer:  {preset: closeup, who: mira}

edits:
  cut:
    - [0.0, opening]
    - [2.0, host]
    - [4.5, closer, {blend: 0.8}]   # Smooth 0.8s camera transition
```

### All 16 Camera Presets

| Preset | What It Frames |
|---|---|
| **`master`** | Full overview of the whole set |
| **`wide`** | Wide establishing shot showing environment and cast |
| **`medium`** | Waist-up shot centered on one character (`who:`) |
| **`closeup`** | Tight head-and-shoulders shot for dialogue and reactions |
| **`two_shot`** | Frames two characters together in conversation |
| **`over_shoulder`** | Looks past one character's shoulder toward the speaker |
| **`reverse`** | Opposite angle of a conversation shot |
| **`follow`** | Smoothly tracks a moving character |
| **`tracking`** | Moves parallel alongside a walking or running subject |
| **`orbit`** | Circles smoothly around the subject |
| **`dolly_in`** | Moves steadily closer to build emphasis |
| **`crane`** | Sweeps vertically up or down while framing the scene |
| **`rail`** | Glides smoothly along a linear camera track |
| **`low`** | Low-angle hero shot looking slightly upward |
| **`eye_level`** | Natural human eye-height perspective |
| **`top`** | High overhead / bird's-eye angle |
| **`keys`** | Custom keyframed yaw, pitch, center, and zoom |

---

## Landscape (`16x9`) and Vertical Shorts (`9x16`)

Switch between widescreen YouTube videos and vertical Shorts/Reels with one line:

```yaml
size: 9x16    # Renders 1080×1920 (--final) or 360×640 (preview)
```

Every camera automatically reframes for vertical composition, and the default transparent **`PraisonAI Film`** corner watermark scales cleanly for both aspect ratios.
