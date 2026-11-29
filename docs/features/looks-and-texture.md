---
title: Hand-Drawn Looks & Line Boil
description: Side-by-side animated comparison of look storybook (boiling ink on twos) vs look crisp, wobble, and custom ink/shadow palettes.
---

# Hand-Drawn Looks & Line Boil (`look:`)

While **`style:`** swaps the visual art pack (`studio_ink`, `realistic`, `blueprint_ink`, …), **`look:`** controls classic hand-drawn animation craft — **animating on twos (`twos: 12`)**, **organic line boil (`boil: 3`)**, **wobble**, and **custom ink/shadow palettes**.

## Animated Side-by-Side Comparison (`look: storybook` vs `look: crisp`)

| `look: storybook` (Warm Brown Ink + Boil on Twos) | `look: crisp` (Clean Steady Linework) |
| :---: | :---: |
| ![Animated look: storybook with boiling warm brown ink](../images/showcase/gif-look-storybook.gif) | ![Animated look: crisp with steady clean lines](../images/showcase/gif-look-crisp.gif) |

---

## Step-by-Step Usage

Use a preset in one line:

```yaml
look: storybook   # storybook | crisp
```

Or tune every hand-drawn parameter individually:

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

## What Each `look:` Setting Changes

| Setting | What Happens Visually |
|---|---|
| **`twos`** | Steps character motion to 12 drawings/sec for an authentic stop-motion / hand-drawn cadence |
| **`boil`** | Gently redraws ink wobble every N frames so static lines feel alive on paper |
| **`wobble`** | Increases or reduces hand-drawn stroke bend |
| **`palette`** | Overrides `ink` contour color, cast `shadow` hue, and warm/cool paper `tint` |
