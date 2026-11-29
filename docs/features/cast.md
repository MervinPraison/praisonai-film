---
title: Cast, Characters, Outfits & Life
description: Visual guide to all 11 library characters, 6 body kinds, body proportions (chibi/lanky/realistic), and wear outfit presets.
---

# Cast, Characters, Outfits & Life

Populate your scene with any of the **11 library characters** (`from:`) or build custom characters across **6 body kinds**, **3 body proportions**, and **4 ready-made outfits (`wear:`)**.

---

## 1. All 6 Body Kinds (`human`, `robot`, `dog`, `cat`, `bird`, `quad`)

Every body kind works across all illustrated styles **and** has a dedicated sculpted 3D renderer in `realistic` style:

| Illustrated (`style: studio_ink`) | Sculpted 3D (`style: realistic`) |
| :---: | :---: |
| ![All 6 body kinds in studio_ink](../images/showcase/cast-kinds-illustrated.jpg) | ![All 6 body kinds in sculpted realistic 3D](../images/showcase/cast-kinds-realistic.jpg) |

```yaml
cast:
  a_human: {from: mira, at: [35, 70], h: 45}
  b_robot: {from: bolt, at: [68, 70], h: 45}
  c_dog:   {from: rex, at: [100, 70], h: 45}
  d_cat:   {from: marmalade, at: [130, 70], h: 45}
  e_bird:  {from: pip, at: [155, 70], h: 45}
  f_fox:   {kind: quad, species: fox, at: [182, 70], h: 45}
```

### All 11 Ready-Made Library Characters (`from:`)

- **Humans:** `ada`, `leo`, `mira`, `nana-rose`, `priya`, `sam`
- **Animals:** `marmalade` (cat), `pip` (bird), `rex` (dog), `rusty` (dog/animal)
- **Robot:** `bolt`

---

## 2. Changing Character Proportions (`style:` on a Cast Member)

Change `style:` inside a cast entry to reshape character proportions without changing the film's visual style:

| `style: chibi` | `style: lanky` | `style: realistic` |
| :---: | :---: | :---: |
| ![chibi proportions](../images/showcase/cast-prop-chibi.jpg) | ![lanky proportions](../images/showcase/cast-prop-lanky.jpg) | ![realistic proportions](../images/showcase/cast-prop-realistic.jpg) |

```yaml
cast:
  mira: {from: mira, style: chibi, at: [100, 80]}   # chibi | lanky | realistic
```

---

## 3. Built-In Outfits (`wear: [...]`)

Dress any human character using a list of outfit presets under **`wear:`** (plus `seed:` for deterministic hair/skin/color picks):

| `wear: [office]` | `wear: [winter-coat]` |
| :---: | :---: |
| ![office outfit](../images/showcase/cast-outfit-office.jpg) | ![winter-coat outfit](../images/showcase/cast-outfit-winter-coat.jpg) |
| **`wear: [backpacker]`** | **`wear: [rainy-day]`** |
| ![backpacker outfit](../images/showcase/cast-outfit-backpacker.jpg) | ![rainy-day outfit](../images/showcase/cast-outfit-rainy-day.jpg) |

```yaml
cast:
  host:
    kind: human
    wear: [office]       # office | winter-coat | backpacker | rainy-day
    seed: 7
    at: [100, 80]
```

You can also customize `species:` (`fox`, `rabbit`), per-character `voice:` (see the **[Audio Guide](../audio-guide/index.md)**), and idle `life:` (see **[Natural Character Life & Moods](life-and-moods.md)**).

---

## 4. Colour Themes (`theme:`) & Seeded Background Crowds (`crowd:`)

Remap named colours across the entire film with **`theme:`** (`dusk`, `winter`, or `{from: dusk, blush: '#c58fb8'}`), or populate lively background extras automatically with **`crowd:`** (respecting props, marks, and cast positions):

| `theme: dusk` (Whole-Film Palette Remap) | `crowd: {count: 4, seed: 3, do: wander}` |
| :---: | :---: |
| ![Film colour palette remapped with theme: dusk](../images/showcase/theme-dusk.jpg) | ![Four procedural background crowd extras wandering around the garden](../images/showcase/crowd-park.jpg) |

```yaml
theme: dusk                         # dusk | winter | {from: dusk, blush: '#c58fb8'}

crowd:
  count: 4                          # Number of extras (1..60)
  seed: 3                           # Deterministic look & placement
  gap: 55                           # Minimum spacing from props and cast
  do: wander                        # wander | idle
```
