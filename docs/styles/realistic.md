---
title: Realistic 3D Studio
description: Sculpted 3D miniature style with Blinn-Phong lighting, soft feathered shadows, rim highlights, and sculpted humans, pets, and robots.
---

# `realistic`

**`realistic`** transforms any `film.yaml` into a physically shaded **3D studio miniature** with smooth Blinn-Phong gradients, rim highlights, soft feathered shadows, and dedicated sculpted renderers for all **6 body kinds** (`human`, `dog`, `quad`, `cat`, `bird`, and `robot`).

![Street corner scene rendered in realistic style](../images/style-realistic.jpg)

## How to Use

```bash
aifilm render hello/film.yaml --style realistic --out realistic.mp4
```

```yaml
style: realistic
```

## What Changes Under the Hood

- **Sculpted Cast Renderers:** Dedicated realistic renderers for `human`, `dog`, `quad`, `cat`, `bird`, and `robot` with natural proportions, expressive faces, soft shading, and clean contact shadows.
- **Physically Shaded Surfaces:** Smooth Blinn-Phong lighting with subtle ambient occlusion creases and optical grading instead of heavy ink outlines.
- **Zero Impact on Other Styles:** Switching back to `studio_ink` or any other style renders byte-identically to before.
