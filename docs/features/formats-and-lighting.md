---
title: Aspect Ratios & World Lighting
description: Visual side-by-side showcase of 16x9 widescreen vs 9x16 vertical Shorts and changing directional sun angle (light.az).
---

# Aspect Ratios & World Lighting

Switch between widescreen YouTube videos and vertical Shorts/Reels with one line (`size:`), and rotate sunlight and cast shadows across the entire world with `light:`.

---

## 1. Landscape (`size: 16x9`) vs Vertical Shorts (`size: 9x16`)

| Widescreen (`size: 16x9`) | Vertical Short / Reel (`size: 9x16`) |
| :---: | :---: |
| ![16x9 landscape frame](../images/showcase/format-16x9.jpg) | ![9x16 vertical portrait frame](../images/showcase/format-9x16.jpg) |

```yaml
size: 16x9    # 1920x1080 (--final) or 640x360 (preview)
# or:
size: 9x16    # 1080x1920 (--final) or 360x640 (preview)
```

Every camera, title card, speech bubble, and the transparent **`PraisonAI Film`** corner watermark automatically adapt to vertical `9x16` composition.

---

## 2. Changing Sun Direction (`light: {az: ...}`)

Compare how cast shadows and lit faces swing across the entire garden when you change `az:` from `45` to `225` degrees:

| Sun from Front-Left (`light: {az: 45, world: true}`) | Sun from Back-Right (`light: {az: 225, world: true}`) |
| :---: | :---: |
| ![Garden lit with sun azimuth 45 degrees](../images/showcase/light-az-45.jpg) | ![Garden lit with sun azimuth 225 degrees](../images/showcase/light-az-225.jpg) |

```yaml
light:
  az: 45         # Sun angle in degrees (default: 105)
  world: true    # Keep the sun fixed in the world when cameras turn (false = viewer-locked)
```
