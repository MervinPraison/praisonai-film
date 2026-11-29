---
title: Camera Effects & Shot Sizes
description: Add dutch-angle roll, handheld camera shake, impact impulse, and classic film shot sizes (ELS to ECU) to any camera.
---

# Camera Effects & Shot Sizes

Add cinematic camera feel — Dutch tilts, gentle handheld motion, impact jolts, and classic cinematography shot sizes — right inside any camera in `film.yaml`.

---

## 1. Camera Effects (`roll`, `shake`, `impulse`)

Attach any camera effect directly to a named camera under `cameras:`:

```yaml
cameras:
  tense_angle:
    preset: medium
    who: mira
    roll: 8          # Dutch angle tilt (-45 to +45 degrees, auto-scaled so corners stay filled)

  handheld_walk:
    preset: follow
    who: sam
    shake: 0.4       # Subtle organic handheld camera motion

  door_slam:
    preset: closeup
    who: ada
    impulse: {at: 2.2, amount: 0.6}   # Brief impact jolt at a specific second
```

| Effect | Purpose | Notes |
|---|---|---|
| **`roll`** | Dutch angle tilt (`-45` to `45` degrees) | Automatically zooms slightly so no empty corner ever shows |
| **`shake`** | Continuous subtle handheld camera weave | Great for documentary or action beats |
| **`impulse`** | Short shock/impact jolt at a timestamp | Emphasizes a jump, landing, or surprise beat |

---

## 2. Standard Film Shot Sizes (`size:`)

On actor cameras (`medium`, `closeup`, `follow`, etc.), you can also request standard cinematography framing using **`size:`**:

| Code | Shot Name | Framing |
|---|---|---|
| **`ELS`** | Extreme Long Shot | Full landscape and tiny figure |
| **`LS`** | Long Shot | Full body with generous surrounding set |
| **`FS`** | Full Shot | Head to toe framing |
| **`MLS`** | Medium Long Shot | Knees up |
| **`MS`** | Medium Shot | Waist up |
| **`MCU`** | Medium Close-Up | Chest and head |
| **`CU`** | Close-Up | Head and shoulders |
| **`ECU`** | Extreme Close-Up | Tight focus on face and eyes |

```yaml
cameras:
  reaction:
    preset: medium
    who: mira
    size: MCU
```
