---
title: Weather, Time of Day & Seasons
description: Visual guide with animated GIFs and stills for every env setting — dawn, golden hour, dusk, night, rain, snow, fog, wind, and all 4 seasons.
---

# Weather, Time of Day & Seasons (`env:`)

Change the time of day, weather, season, and wind with a single **`env:`** block in `film.yaml`. Streetlamps and windows automatically glow at dusk and night across every visual style.

---

## 1. Live Animated Weather Examples (`rain` & `snow`)

| Twilight Dusk & Rain (`env: {time: dusk, weather: rain, wind: 0.2}`) | Winter Snow (`env: {time: day, weather: snow, season: winter}`) |
| :---: | :---: |
| ![Rainy evening animated clip](../images/demo-rain-dusk.gif) | ![Winter snow animated clip](../images/demo-snow-robot.gif) |

---

## 2. Time of Day, Fog & Season Stills

See exactly how `time:`, `weather: fog`, and `season: autumn` transform the exact same park set:

| `env: {time: dawn}` | `env: {time: golden}` |
| :---: | :---: |
| ![Park at dawn](../images/showcase/env-dawn.jpg) | ![Park at golden hour](../images/showcase/env-golden.jpg) |
| **`env: {time: day, weather: fog}`** | **`env: {time: golden, season: autumn}`** |
| ![Park in daytime fog](../images/showcase/env-fog.jpg) | ![Park in golden autumn colors](../images/showcase/env-autumn.jpg) |

---

## All Supported `env:` Options

```yaml
env:
  time: dusk        # dawn | day | golden | dusk | night
  weather: rain     # clear | rain | snow | fog
  season: autumn    # spring | summer | autumn | winter
  wind: 0.2         # 0.0 (calm) to 1.0 (strong breeze)
```

| Setting | Available Values | Visual Result |
|---|---|---|
| **`time`** | `dawn`, `day`, `golden`, `dusk`, `night` | Sky color, ambient tint, shadow warmth, and glowing lamps/windows at dusk/night |
| **`weather`** | `clear`, `rain`, `snow`, `fog` | Falling rain + puddles, drifting snow, or soft atmospheric fog |
| **`season`** | `spring`, `summer`, `autumn`, `winter` | Foliage & grass palette shift across the 4 seasons |
| **`wind`** | `0.0` – `1.0` | Slant and motion speed of falling rain and snow |
