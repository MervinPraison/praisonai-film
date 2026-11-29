---
title: Screenplay Import (Fountain)
description: Turn a plain-text Fountain (.fountain) screenplay directly into an editable film.yaml with sets, time of day, weather, cast, moods, and actions.
---

# Screenplay Import (Fountain)

Already write scripts in standard **Fountain** (`.fountain`) screenplay format? PraisonAI Film includes a built-in zero-dependency Fountain importer that converts your screenplay straight into a valid `film.yaml`.

---

## Step 1: Write a `.fountain` Script

Save `story.fountain`:

```text
Title: Rainy Hello

EXT. STREET CORNER - DUSK (RAIN)

Sam walks to the bench.

SAM
(happy)
Made it just before the rain picked up!

PRIYA
(surprised)
Good timing — let's grab coffee!
```

---

## Step 2: Convert to `film.yaml`

Run one command:

```bash
aifilm from-script story.fountain --out story.yaml
```

Validate and render with `aifilm`:

```bash
aifilm check story.yaml
aifilm render story.yaml --style realistic --out story.mp4 --audio
```

---

## What Maps Automatically

| Fountain Element | Maps to in `film.yaml` |
|---|---|
| `INT.` / `EXT.` scene heading | Built-in `set:` (`kitchen`, `park`, `street_corner`, `garden`, `living_room`, `cafe`, `office`) |
| Time words (`DAY`, `NIGHT`, `DAWN`, `DUSK`, `SUNSET`) | `env.time` (`day`, `night`, `dawn`, `dusk`, `golden`) |
| Weather words (`RAIN`, `SNOW`, `FOG`, `WIND`) | `env.weather` (`rain`, `snow`, `fog`, `wind`) |
| Character cue (`SAM`, `NANA ROSE`) | Library cast member (`sam`, `nana-rose`) placed on a set mark |
| `(happy)` / `(sad)` / `(surprised)` parenthetical | `mood:` on the `do: say` step |
| Action lines (`walks to`, `sits`, `waves`, `enters`, `leaves`) | Corresponding `action:` steps |

Any line the importer cannot map cleanly becomes a `# TODO:` comment in the generated `film.yaml` — never a silent guess — so the output always passes validation cleanly.
