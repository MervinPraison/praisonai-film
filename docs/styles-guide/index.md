---
title: Visual Style Gallery
description: Compare all 6 built-in visual styles side by side and switch styles in one command without editing your story.
---

# Visual Style Gallery

PraisonAI Film separates **your story** (sets, cast, actions, cameras) from **its visual style**. You can re-render the exact same `film.yaml` in any of the **6 built-in styles** — or your own custom Style Pack — without touching a single action or camera!

## Switch Styles in One Line

**Option A — CLI override (keep your `film.yaml` untouched):**

```bash
aifilm render hello/film.yaml --style realistic --out realistic.mp4
aifilm render hello/film.yaml --style blueprint_ink --out blueprint.mp4
```

**Option B — Inside `film.yaml`:**

```yaml
style: realistic
```

**List all installed styles** (built-in + external plugins):

```bash
aifilm style list
```

---

## Compare All 6 Built-In Styles

| Style | Look & Feel | Best For | Details |
|---|---|---|---|
| **`studio_ink`** *(default)* | Hand-inked isometric studio art on warm paper grain | General explainers, friendly brand stories | [Studio Ink](studio-ink.md) |
| **`realistic`** | Sculpted 3D studio miniature with Blinn-Phong lighting, rim highlights, and soft shadows | Product films, lifelike characters & pets | [Realistic](realistic.md) |
| **`clean_vector`** | Crisp modern editorial vector with clean cel-shading and flat pill bubbles | SaaS explainers, tech decks, tutorials | [Clean Vector](clean-vector.md) |
| **`storybook_watercolor`** | Warm picture-book watercolor washes & sepia pencil strokes | Children's stories, cozy narratives | [Storybook Watercolor](storybook-watercolor.md) |
| **`riso_print`** | Tactile 3-ink Risograph screen-print (coral, teal, mustard, deep navy) | Creative campaigns, editorial reels | [Riso Print](riso-print.md) |
| **`blueprint_ink`** | Architectural cyanotype Prussian-blue washes, white technical lines & grid | Engineering explainers, architecture walk-throughs | [Blueprint Ink](blueprint-ink.md) |

---

## Modular & Isolated by Design

Adding or installing new styles **never alters older styles**. Every style pack runs through an isolated 7-slot renderer pipeline (primitives, surfaces, shadows, palette, overlays, canvas, and sculpted cast kinds) and shares the same style-independent camera edit cache, making style switches fast and predictable.

Want to build your own? Read **[Create & Share Custom Style Packs](custom-styles.md)**.
