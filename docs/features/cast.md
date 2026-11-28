---
title: Cast, Characters, Outfits & Life
description: Add any of 11 library characters or build custom casts across 6 body kinds, outfits, palettes, species, proportions, and natural idle life.
---

# Cast, Characters, Outfits & Life

Populate your film with ready-made characters in one line, or design custom characters with outfits, color palettes, body proportions, and natural idle life.

---

## 1. Ready-Made Library Characters (11 Cast Members)

Include any built-in character with `from: <name>`:

```yaml
cast:
  mira: {from: mira, at: [100, 80]}
  sam:  {from: sam,  at: [40, 80], facing: mira}
  rex:  {from: rex,  at: [70, 50], facing: mira}
```

| Category | Library Names |
|---|---|
| **Humans** | `ada`, `leo`, `mira`, `nana-rose`, `priya`, `sam` |
| **Pets & Animals** | `marmalade` (cat), `pip` (bird), `rex` (dog), `rusty` (dog/animal) |
| **Robots** | `bolt` (robot) |

---

## 2. Custom Characters & All 6 Body Kinds

Build new characters by choosing a `kind:` and optional look settings:

```yaml
cast:
  presenter:
    kind: human
    name: "Jordan"
    at: [0, 0]
    outfit: office
    palette: dusk
    style: realistic
    seed: 17
```

- **6 Body Kinds:** `human`, `dog`, `quad`, `cat`, `bird`, `robot` — all 6 include dedicated sculpted renderers when rendering in `realistic` style, and full support in all 5 illustrated styles.
- **Built-in Outfits:** `backpacker`, `office`, `rainy-day`, `winter-coat`
- **Built-in Color Palettes:** `dusk`, `house`, `monk`, `winter`
- **Species Presets:** `fox`, `rabbit`
- **Body Proportions (`style:` on an actor):** `chibi`, `lanky`, `realistic`
- **Deterministic `seed:`** — pick any number or word to generate a consistent complete look automatically.

---

## 3. Natural Life (Blinking, Breathing & Moods)

Characters never look frozen between actions:

- **Enabled by default:** Characters automatically blink, breathe subtly, and show natural brow/mouth expressions.
- **Customize globally or per character:**
  ```yaml
  life:
    blink: {every: [2, 5]}
    breathe: 0.3
  ```
- Set `life: false` on the film or on a single character to turn idle motion off.
