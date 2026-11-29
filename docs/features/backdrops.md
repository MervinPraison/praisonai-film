---
title: Horizon Backdrops
description: Visual gallery of all 4 horizon backdrops (hills, skyline, treeline, sea) with world-anchored parallax and dusk/night lit windows.
---

# Horizon Backdrops (`backdrop:`)

Give outdoor and eye-level shots real distance with **world-anchored silhouette horizon bands** that shift naturally with parallax as cameras pan or cut.

## Visual Gallery — All 4 Built-In Backdrops

Rendered with an eye-level camera (`preset: eye_level, pitch: 4`) so you can see each horizon band clearly:

| `backdrop: {type: hills}` | `backdrop: {type: skyline}` *(dusk: lit windows!)* |
| :---: | :---: |
| ![Rolling hills horizon backdrop](../images/showcase/backdrop-hills.jpg) | ![City skyline horizon backdrop with lit dusk windows](../images/showcase/backdrop-skyline.jpg) |
| **`backdrop: {type: treeline}`** | **`backdrop: {type: sea}`** |
| ![Layered treeline horizon backdrop](../images/showcase/backdrop-treeline.jpg) | ![Ocean sea horizon backdrop](../images/showcase/backdrop-sea.jpg) |

---

## Step-by-Step Usage

Let PraisonAI Film pick automatically based on your set's ground, or choose a specific backdrop and tune its height and seed:

```yaml
backdrop: auto    # street -> skyline, grass -> hills, floor -> treeline, sand -> sea
```

```yaml
env: {time: dusk}
backdrop:
  type: skyline   # auto | hills | skyline | treeline | sea
  height: 1.5     # Scale horizon silhouette height
  seed: 3         # Deterministic shape variation
```

Backdrops are anchored to world compass directions, so cutting or orbiting keeps the same hills or skyline behind the same side of your set.
