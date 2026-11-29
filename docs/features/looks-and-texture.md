---
title: Hand-Drawn Looks & Line Boil
description: Customize frame cadence (animate on twos), hand-drawn ink boil, line wobble, and color tints with look presets in film.yaml.
---

# Hand-Drawn Looks & Line Boil (`look:`)

While **`style:`** swaps the entire visual rendering pack (`studio_ink`, `realistic`, `blueprint_ink`, …), **`look:`** adds classic hand-drawn animation craft — like **animating on twos (12 fps feel)**, **boiling ink lines**, **organic wobble**, and **custom ink/shadow palettes**.

---

## Step-by-Step Usage

Use a built-in look preset in one line:

```yaml
look: storybook
```

Or customize individual parameters:

```yaml
look:
  preset: storybook
  twos: 12        # Hold moving drawings on twos (12 drawings/sec inside 24 fps)
  boil: 3         # Redraw organic ink boil every 3 frames
  wobble: 1.6     # Hand-drawn line irregularity
  palette:
    ink: "#4a2f1f"
    shadow: "#8a6c9e"
    tint: ["#ffe6bf", 0.12]
```

---

## Built-In Look Presets

| Preset | Effect | Best For |
|---|---|---|
| **`storybook`** | Animates on twos (`12`), boiling warm-brown ink every 3 frames, lilac shadows, cream tint | Cozy illustrated shorts and hand-crafted explainers |
| **`crisp`** | Clean steady linework with minimal boil and sharp contrast | Technical demos and clear UI/diagram scenes |

> **Combine with Visual Styles:** Use `style:` to choose the overall art direction (e.g., `studio_ink` vs `realistic`) and `look:` when you want extra hand-drawn temporal feel like twos and line boil.
