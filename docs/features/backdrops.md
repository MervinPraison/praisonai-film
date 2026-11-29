---
title: Horizon Backdrops
description: Add world-anchored distant hills, city skylines, treelines, or ocean horizons with automatic parallax as cameras turn.
---

# Horizon Backdrops (`backdrop:`)

Give outdoor and low-angle shots real depth with **world-anchored silhouette horizon bands** that shift naturally with parallax as the camera pans or cuts.

## Step-by-Step Usage

Add `backdrop:` to your `film.yaml`:

```yaml
set: street_corner
backdrop: auto    # Automatically picks skyline for streets, hills for grass, etc.
```

Or choose a specific backdrop and tune its shape:

```yaml
backdrop:
  type: hills     # auto | hills | skyline | treeline | sea
  seed: 4         # Deterministic horizon layout
  height: 1.3     # Scale horizon height
```

---

## All 4 Built-In Backdrops

| Backdrop | Shape & Behavior | Auto-Picked For |
|---|---|---|
| **`hills`** | Layered rolling hills fading gently into atmospheric haze | `grass`, `plain` sets (`garden`, `park`) |
| **`skyline`** | City rooftops & towers with **lit windows automatically at dusk and night** | `street` sets (`street_corner`) |
| **`treeline`** | Distant layered tree crowns along the horizon | `floor` / interior window views |
| **`sea`** | Clean level ocean band with a bright horizon line | `sand` / coastal sets |

---

## World-Anchored Continuity

Backdrops are anchored to world compass directions rather than pinned flat to the screen. When a camera turns or cuts to another angle, the same hills or skyline remain in the right geographic direction behind your set.
