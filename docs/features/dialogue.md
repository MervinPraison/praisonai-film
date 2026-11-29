---
title: Speech Bubbles, Captions & Title Cards
description: Before-and-after visual showcase of bubbles, captions, card, and card_seconds settings in film.yaml.
---

# Speech Bubbles, Captions & Title Cards

Control how spoken lines (`do: say`) and opening title cards look with simple top-level switches. All text renders with bundled offline fonts (`Nunito Sans`, `JetBrains Mono`, `Inter`) for identical results across macOS and Linux.

---

## 1. Speech Bubbles vs Bottom Captions (`bubbles:` & `captions:`)

| Default (`bubbles: true`, `captions: false`) | Clean Subtitles (`bubbles: false`, `captions: true`) |
| :---: | :---: |
| ![Speech bubble rendered above Mira](../images/showcase/dialogue-bubbles.jpg) | ![Bottom subtitle caption bar with bubbles disabled](../images/showcase/dialogue-captions.jpg) |

```yaml
# Default: face-safe comic speech bubbles
bubbles: true
captions: false

# Or switch to clean bottom subtitles:
# bubbles: false
# captions: true

action:
  - {who: mira, do: say, at: 0.2, text: "Edit one line and render again."}
```

- Set **both** `bubbles: true` and `captions: true` to display both simultaneously.
- Speech bubbles automatically avoid covering any character's face and calculate comfortable reading duration automatically when `dur:` is omitted.
- **Want your characters to actually speak these lines aloud?** Add `audio: true` (or choose ElevenLabs, OpenAI, local Ollama, Kokoro, Edge, or offline OS voices) — see the **[Audio Guide](../audio-guide/index.md)** for automatic lip-synced voiceover and background music!

---

## 2. Opening Title Card (`card:` & `card_seconds:`)

| Custom Title Card (`card: "EPISODE 01 · HELLO"`) | Hidden Title Card (`card: false`) |
| :---: | :---: |
| ![Opening title card pill visible top-left](../images/showcase/dialogue-card-on.jpg) | ![Clean opening frame with card: false](../images/showcase/dialogue-card-off.jpg) |

```yaml
title: Opening Title Card
card: "EPISODE 01 · HELLO"   # Custom text (default: uppercase title; false hides it)
card_seconds: 2.5            # How long the title card stays visible (default: 2.4s)
```
