---
title: Camera Presets & Framing
description: Visual comparison of built-in camera presets (wide, medium, closeup, low, top, orbit), smooth blends, and single-camera rendering.
---

# Camera Presets & Framing

Define named cameras under `cameras:` in `film.yaml`, then cut or smoothly blend between them under `edits:`.

## Visual Comparison of Camera Presets

Change `preset:` on the exact same character and set to reframe instantly:

| `preset: wide` | `preset: medium` |
| :---: | :---: |
| ![wide camera preset](../images/showcase/cam-wide.jpg) | ![medium camera preset](../images/showcase/cam-medium.jpg) |
| **`preset: closeup`** | **`preset: low`** |
| ![closeup camera preset](../images/showcase/cam-closeup.jpg) | ![low camera preset](../images/showcase/cam-low.jpg) |

| `preset: top` (Bird's-Eye) | Animated `preset: orbit` (`rate: 30`) |
| :---: | :---: |
| ![top overhead camera preset](../images/showcase/cam-top.jpg) | ![Animated orbit camera circling Mira](../images/showcase/gif-camera-orbit.gif) |

```yaml
cameras:
  opening: {preset: wide, who: mira}
  host:    {preset: medium, who: mira}
  closer:  {preset: closeup, who: mira}
  orb:     {preset: orbit, who: mira, rate: 30}   # Degrees per second

edits:
  cut:
    - [0.0, opening]
    - [2.0, host]
    - [4.0, closer, {blend: 0.8}]   # Smooth 0.8s glide between cameras
```

---

## All 16 Built-In Camera Presets

| Preset | Framing & Motion |
|---|---|
| **`master`** | Full overview covering the entire set (no `who:` needed) |
| **`wide`** | Wide establishing shot anchored on `who:` |
| **`medium`** | Waist-up framing centered on `who:` |
| **`closeup`** | Tight head-and-shoulders framing for reactions and dialogue |
| **`two_shot`** | Balanced frame holding two characters (`who: [mira, sam]`) |
| **`over_shoulder`** | Looks past one character's shoulder toward the speaker |
| **`reverse`** | Complementary reverse angle in a two-person exchange |
| **`follow`** | Smoothly tracks a walking or running character |
| **`tracking`** | Moves parallel alongside a moving subject |
| **`orbit`** | Circles smoothly around `who:` (or whole set) at `rate:` deg/s |
| **`dolly_in`** | Moves steadily closer to emphasize a key moment |
| **`crane`** | Sweeps vertically up or down across the scene |
| **`rail`** | Glides steadily along a linear camera track |
| **`low`** | Low-angle hero view looking slightly upward |
| **`eye_level`** | Natural eye-height perspective (great for [Horizon Backdrops](backdrops.md)) |
| **`top`** | Overhead bird's-eye angle |
| **`keys`** | Manual keyframed camera (`yaw`, `pitch`, center `c`, zoom `e`) |

## Render a Single Camera Directly

Preview any named camera for the full film duration without editing `edits:`:

```bash
aifilm render hello/film.yaml --edit cam:host --out host-camera.mp4
```
