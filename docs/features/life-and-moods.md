---
title: Natural Character Life & Moods
description: Bring characters to life automatically with blinking, breathing, head-turn blinks, and expressive facial moods during dialogue.
---

# Natural Character Life & Moods (`life:` & `mood:`)

Characters in PraisonAI Film never stand stiffly like mannequins. Built-in **`life:`** animations add automatic blinking, subtle breathing, and facial expressions across every frame.

## Live Animated Example

Watch natural eye blinks, facial expression (`mood: happy`), and dialogue timing inside a cozy evening living room:

![Friday movie night animated clip showing facial moods, speech bubbles, and transparent PraisonAI Film watermark](../images/demo-movie-night.gif)

---

## 1. Configuring `life:` Globally or Per Character

`life:` is enabled by default. You can fine-tune it at the top of `film.yaml` or override it on any individual character:

```yaml
life:
  blink:
    every: [2, 5]     # Natural randomized blink interval (seconds)
    on_turn: 30       # Blink automatically on head turns over 30 degrees
  breathe: 0.4        # Subtle chest/shoulder breathing amplitude
  mood: true          # Expressive eyebrows & mouth during actions
```

To turn idle motion off for a specific character (for example, a statue or powered-off robot):

```yaml
cast:
  bolt: {from: bolt, at: [20, 40], life: false}
```

---

## 2. Facial Moods (`mood:`) on Dialogue Steps

Set `mood:` on any `do: say` step to drive eyebrow angle and mouth expression automatically:

```yaml
action:
  - {who: sam,  do: say, text: "We shipped on time!", mood: happy}
  - {who: mira, do: say, after: prev, text: "Wait — really?", mood: surprised}
  - {who: ada,  do: say, after: prev, text: "It started raining.", mood: sad}
```

Supported moods include **`happy`**, **`sad`**, **`surprised`**, and **`neutral`** — verified by the G3 `brow_mood` quality check during `--final` exports.
