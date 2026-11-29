---
title: Automatic Director Editing
description: Animated visual guide to edits.cut = auto, the 3 built-in director styles (classic, cinematic, documentary), and shot pinning.
---

# Automatic Director Editing

Don't want to write camera cuts by hand? Set `edits: {cut: auto}` and let PraisonAI Film's automatic director compose and cut every shot for you.

## Live Animated Example (`edits: {cut: {auto: true, style: cinematic}}`)

Watch the director automatically open wide, cut to the speaker, and cut cleanly to the responder — with zero manually defined cameras:

![Animated automatic director cutting between Mira and Sam](../images/showcase/gif-auto-edit.gif)

Exact YAML that produced the edit above:

```yaml
set: garden
cast:
  mira: {from: mira, at: [90, 90], facing: sam}
  sam:  {from: sam, at: [130, 90], facing: mira}
action:
  - {who: mira, do: say, at: 0.2, dur: 1.8, text: "The director picks shots automatically."}
  - {who: sam, do: say, after: prev, dur: 1.8, text: "And cuts cleanly on every line!"}
edits:
  cut: {auto: true, style: cinematic}
```

---

## What Happens When You Change Director Settings

| Setting | Options / Default | What Changes |
|---|---|---|
| **`style:`** | `classic` · `cinematic` · `documentary` | `classic` favors steady establishing/medium shots; `cinematic` favors tighter expressive close-ups; `documentary` favors eye-level observational coverage |
| **`seed:`** | Number or string | Deterministic variation of camera angle choices |
| **`min_shot:`** | Number (seconds) | Minimum hold time before cutting to a new camera |
| **`pin:`** | List of `{at, camera, dur}` | Lock specific hero shots while letting the director fill every other beat |

```yaml
edits:
  cut:
    auto: true
    style: classic
    seed: 2
    pin:
      - {at: 0, camera: opening, dur: 2.0}
```

Because automatic editing uses a **style-independent cache key**, switching visual styles (`studio_ink` → `realistic`) keeps every cut locked to the exact same frame!
