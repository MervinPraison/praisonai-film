---
title: Natural Character Life & Moods
description: Visual showcase of all 4 facial moods (happy, sad, surprised, neutral) plus automatic blinking, head-turn blinks, and breathing.
---

# Natural Character Life & Moods (`life:` & `mood:`)

Characters blink, breathe, and shift facial expressions naturally across every frame so nobody ever looks frozen.

---

## 1. All 4 Dialogue Moods (`mood:`) — Visual Comparison

Set `mood:` on any `do: say` step to change eyebrow angle and mouth shape automatically:

| `mood: happy` | `mood: sad` |
| :---: | :---: |
| ![Close-up showing happy mood](../images/showcase/mood-happy.jpg) | ![Close-up showing sad mood](../images/showcase/mood-sad.jpg) |
| **`mood: surprised`** | **`mood: neutral`** |
| ![Close-up showing surprised mood](../images/showcase/mood-surprised.jpg) | ![Close-up showing neutral mood](../images/showcase/mood-neutral.jpg) |

```yaml
action:
  - {who: sam,  do: say, text: "We shipped on time!", mood: happy}
  - {who: mira, do: say, after: prev, text: "Wait — really?", mood: surprised}
  - {who: ada,  do: say, after: prev, text: "It started raining.", mood: sad}
```

---

## 2. Live Animated Example (Blinking, Moods & Evening Lighting)

![Friday movie night animated clip showing facial moods and dialogue](../images/demo-movie-night.gif)

---

## 3. Fine-Tuning `life:` Globally or Per Character

`life:` is enabled by default. Tune blink intervals, head-turn blinks, and breathing at the top of `film.yaml` — or set `life: false` on a specific character:

```yaml
life:
  blink:
    every: [2, 5]     # Randomized natural blink interval (seconds)
    on_turn: 30       # Blink automatically on head turns over 30 degrees
  breathe: 0.4        # Gentle chest/shoulder breathing motion
  mood: true          # Expressive eyebrows and mouth during dialogue
```
