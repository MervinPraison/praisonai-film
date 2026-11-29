---
title: Weather, Time of Day & Seasons
description: Add rain, snow, fog, wind, dawn, golden hour, dusk, night lighting, and all 4 seasons with a single env block in film.yaml.
---

# Weather, Time of Day & Seasons (`env:`)

Change the mood of any scene in one line. PraisonAI Film's **`env:`** system controls **time of day**, **weather**, **seasons**, and **wind** across every built-in visual style — automatically lighting streetlamps and windows at dusk and night.

## Live Animated Examples

### Twilight Dusk & Rain (`env: {time: dusk, weather: rain, wind: 0.2}`)

![Rainy evening animated clip with glowing streetlamps and transparent PraisonAI Film watermark](../images/demo-rain-dusk.gif)

### Winter Snow (`env: {time: day, weather: snow, season: winter}`)

![Winter snow animated clip with sculpted robot, human, and fox](../images/demo-snow-robot.gif)

---

## Step-by-Step Usage

Add an `env:` block at the top of `film.yaml`:

```yaml
title: Rainy Evening at the Corner Bakery
style: realistic
set: street_corner
env:
  time: dusk        # dawn | day | golden | dusk | night
  weather: rain     # clear | rain | snow | fog
  season: autumn    # spring | summer | autumn | winter
  wind: 0.2         # 0.0 (calm) to 1.0 (strong breeze)
```

## All Supported `env:` Options

| Setting | Available Values | What Changes Visually |
|---|---|---|
| **`time`** | `dawn`, `day`, `golden`, `dusk`, `night` | Sky tint, ambient grade, shadow warmth, and glowing lamps/windows after sunset |
| **`weather`** | `clear`, `rain`, `snow`, `fog` | Falling raindrops with puddles, drifting snow particles, or atmospheric mist |
| **`season`** | `spring`, `summer`, `autumn`, `winter` | Foliage colors, ground tint, and seasonal palette shift |
| **`wind`** | Number (`0` – `1`) | Slant and motion speed of falling rain, snow, and swaying elements |

---

## Works Across All 6 Visual Styles

Whether you render in `studio_ink`, `realistic`, `storybook_watercolor`, or `blueprint_ink`, the same `env:` block adapts automatically to the active style.
