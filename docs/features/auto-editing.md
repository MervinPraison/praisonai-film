---
title: Automatic Director Editing
description: Let PraisonAI Film's automatic director cut your scenes with 3 director styles, 180-degree continuity, and shot pinning.
---

# Automatic Director Editing

Don't want to time every camera cut by hand? Set `cut: auto` and let PraisonAI Film direct the edit automatically.

```yaml
edits:
  cut: auto
```

## What the Automatic Director Does

- **Chooses shots by story beat:** Establishing shots when a scene opens, two-shots and close-ups during dialogue, follow shots during movement, and reaction cuts on gestures.
- **Respects the 180-degree line:** Keeps left-to-right screen geography consistent so viewers never feel disoriented.
- **Enforces framing rules:** Avoids cut-off faces, awkward tangents, jump cuts under 30 degrees, and shots that flash by too quickly.
- **Style-independent caching:** Switching visual styles (`studio_ink` → `realistic`) reuses the exact same edit plan automatically so style comparisons stay locked frame-for-frame.

---

## Pick a Director Style (3 Built-In Styles)

Customize pacing and framing energy with `style:` inside an automatic edit:

```yaml
edits:
  cut:
    auto: true
    style: cinematic    # classic | cinematic | documentary
    seed: 1             # Deterministic edit variation
```

| Director Style | Feel & Pacing |
|---|---|
| **`classic`** | Balanced establishing shots, clean medium coverage, steady rhythm |
| **`cinematic`** | Closer framing, expressive angles, dramatic emphasis |
| **`documentary`** | Eye-level observational angles following the action naturally |

---

## Pin Specific Shots While Keeping Auto-Editing

You can pin one or two hero moments and let the director handle the rest:

```yaml
edits:
  cut:
    auto: true
    pin:
      - {at: 0, camera: opening, dur: 2.0}
```
