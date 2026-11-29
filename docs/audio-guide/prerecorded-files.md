---
title: Pre-Recorded Voice Files (Bring Your Own Audio)
description: Drop your own recorded .wav or .mp3 dialogue clips directly onto say steps in film.yaml for automatic lip-sync, camera timing, and music ducking.
---

# Pre-Recorded Voice Files (`file`)

Already recorded your own voiceover, hired voice actors, or generated clips in another DAW? Attach `.wav`, `.mp3`, or `.m4a` files directly to individual `say` steps and PraisonAI Film will:

- Automatically convert and normalize every clip to 48 kHz stereo
- Measure each clip's real duration and **sync character mouth motion, speech bubbles, captions, and camera cuts**
- Place every clip at its exact millisecond timestamp and duck optional background `music:` underneath!

---

## Mode 1: 100% Pre-Recorded Film (`audio: file`)

Put your voice recordings in a `lines/` folder next to `film.yaml` and attach each file to its `do: say` step:

```yaml
audio: file

action:
  - {who: mira, do: say, text: "Welcome to our studio!", audio: ./lines/mira-01.wav, to: leo}
  - {who: leo,  do: say, text: "Glad to be here.", audio: ./lines/leo-01.mp3, to: mira, after: prev}
```

> **Early validation:** Running `aifilm check film.yaml` immediately verifies that every `audio:` file path exists on disk before rendering starts.

---

## Mode 2: Hybrid Mode (Mix Pre-Recorded Clips + TTS Provider)

Want to record the hero character yourself while letting **ElevenLabs**, **OpenAI**, or **Ollama** voice the other characters? Just set your TTS provider at the top and attach `audio:` only on the lines you recorded:

```yaml
audio:
  provider: elevenlabs
  music: ./theme.mp3

action:
  # Uses your own microphone recording:
  - {who: mira, do: say, text: "Hi, I recorded this line myself!", audio: ./lines/my-intro.wav}
  # Synthesized automatically with ElevenLabs:
  - {who: leo,  do: say, text: "And I am voiced automatically by ElevenLabs.", after: prev}
```

---

## Mode 3: Background Music Only (No Dialogue)

Even if your film has zero `do: say` steps, you can still add a background soundtrack — see **[Background Music & Ducking](music-and-ducking.md)**:

```yaml
audio:
  provider: file
  music:
    file: ./montage-score.mp3
    volume: 0.35
    fade_in: 1.0
    fade_out: 1.5
```
