---
title: Camera Effects & Shot Sizes
description: Before-and-after visual showcase of Dutch roll, animated handheld shake, impact impulse, and cinematography shot sizes (ELS to ECU).
---

# Camera Effects & Shot Sizes

Add cinematic camera feel — Dutch tilts, handheld camera shake, impact jolts, and classic cinematography shot sizes — right inside any camera in `film.yaml`.

---

## 1. Dutch Angle (`roll:`) — Before vs After

Adding `roll: 12` rotates the frame 12° and automatically zooms slightly so no empty corner ever appears:

| Default (`roll: 0`) | Dutch Tilt (`roll: 12`) |
| :---: | :---: |
| ![Normal level camera roll: 0](../images/showcase/camfx-roll-0.jpg) | ![Dutch angle camera tilted 12 degrees](../images/showcase/camfx-roll-12.jpg) |

```yaml
cameras:
  tense: {preset: medium, who: mira, roll: 12}   # -45 to +45 degrees
```

---

## 2. Handheld Camera Shake (`shake:`) & Impact Jolt (`impulse:`)

Adding `shake: 2.0` introduces deterministic, organic handheld weave on yaw, pitch, and framing:

![Animated handheld camera shake example](../images/showcase/gif-camfx-shake.gif)

```yaml
cameras:
  handheld: {preset: medium, who: mira, shake: 2.0}
  jolt:     {preset: closeup, who: mira, impulse: {at: 2.2, amount: 0.6}}
```

---

## 3. Standard Film Shot Sizes (`size:`)

Add `size:` to any actor camera to switch between standard cinematography framing instantly:

| `size: LS` (Long Shot) | `size: MS` (Medium Shot) |
| :---: | :---: |
| ![Long Shot LS](../images/showcase/shotsize-ls.jpg) | ![Medium Shot MS](../images/showcase/shotsize-ms.jpg) |
| **`size: MCU` (Medium Close-Up)** | **`size: CU` (Close-Up)** |
| ![Medium Close-Up MCU](../images/showcase/shotsize-mcu.jpg) | ![Close-Up CU](../images/showcase/shotsize-cu.jpg) |

All 8 supported shot-size codes: **`ELS`** (Extreme Long) · **`LS`** (Long) · **`FS`** (Full) · **`MLS`** (Medium Long) · **`MS`** (Medium) · **`MCU`** (Medium Close-Up) · **`CU`** (Close-Up) · **`ECU`** (Extreme Close-Up).
