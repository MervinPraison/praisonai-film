---
title: Audio & Voices Overview
description: Add automatic spoken dialogue, lip-synced timing, and ducked background music to any film.yaml using ElevenLabs, OpenAI, Ollama, Kokoro, LM Studio, Edge, Piper, System OS voices, or your own audio files.
---

# Audio & Voices Overview

Turn any `film.yaml` with `do: say` lines into a **fully voiced, lip-synced MP4** in one line. PraisonAI Film supports **10 voice providers** — from zero-setup offline OS voices and local Ollama / Kokoro models to studio-grade ElevenLabs and OpenAI TTS — plus background music with automatic dialogue ducking.

---

## Step 1: Turn On Audio in One Line

By default (no `audio:` key), films render silently so fast visual checks never make surprise API calls. Add **`audio: true`** to `film.yaml` to speak every `do: say` line automatically:

```yaml
title: Morning Coffee
set: cafe
audio: true                     # Enables automatic voices (uses best ready provider)

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "Want a flat white?", to: leo}
  - {who: leo,  do: say, text: "Always. Two sugars.", to: mira, after: prev}

edits:
  cut: auto
```

Or enable or override the provider directly from the command line without editing `film.yaml`:

```bash
aifilm render film.yaml --out movie.mp4 --audio              # Auto-pick best ready provider
aifilm render film.yaml --out movie.mp4 --audio elevenlabs   # Force ElevenLabs
aifilm render film.yaml --out movie.mp4 --audio ollama       # Force local Ollama
aifilm render film.yaml --out movie.mp4 --audio system       # Force free offline OS voices
aifilm render film.yaml --out silent.mp4 --no-audio          # Mute temporarily
```

---

## Step 2: Check Which Providers Are Ready Right Now

Run one command to see every supported provider and which ones are already configured on your computer:

```bash
aifilm audio providers
```

Test any voice in 2 seconds before rendering a full film:

```bash
aifilm audio test --provider system --out test.mp3
```

---

## Choose a Provider (Dedicated Step-by-Step Pages)

Click any provider below for its dedicated setup guide, voice list, copy-paste YAML, and troubleshooting:

| Provider | Best For | Runs Where | Cost | Dedicated Guide |
|---|---|---|---|---|
| **ElevenLabs** | Cinema-grade storytelling voices (`eleven_multilingual_v2`) | Cloud API | Paid API | **[ElevenLabs Guide](elevenlabs.md)** |
| **OpenAI TTS** | Expressive voices + style `instructions:` (`gpt-4o-mini-tts`) | Cloud API | Paid API | **[OpenAI TTS Guide](openai.md)** |
| **Edge TTS** | Free Microsoft neural voices with zero API key | Cloud | Free | **[Edge TTS Guide](edge.md)** |
| **Ollama** | 100% local open-weight speech (`phonon` via `/v1/audio/speech`) | 100% Offline | Free | **[Ollama Guide](ollama.md)** |
| **LM Studio & OpenAI-Compatible** | LM Studio `:1234/v1` TTS plugins, Speaches, OpenedAI-Speech, LiteLLM | Local or Cloud | Free / Varies | **[LM Studio & Custom Servers](lmstudio.md)** |
| **Kokoro-82M** | Best open-weight local neural voices (Apache-2.0) | 100% Offline | Free | **[Kokoro-82M Guide](kokoro.md)** |
| **Piper ONNX** | Ultra-fast offline CPU voices (laptops & Raspberry Pi) | 100% Offline | Free | **[Piper ONNX Guide](piper.md)** |
| **System OS Voices** | Instant zero-install voices (`say`, `espeak-ng`, Windows SAPI) | 100% Offline | Free | **[System OS Voices Guide](system.md)** |
| **Pre-Recorded Files (`file`)** | Your own recorded `.wav` / `.mp3` voice actors | 100% Offline | Free | **[Pre-Recorded Files Guide](prerecorded-files.md)** |
| **Background Music & Ducking** | Looping soundtrack with fade-in/out & automatic dialogue ducking | 100% Offline | Free | **[Music & Ducking Guide](music-and-ducking.md)** |

---

## How Audio-First Sync Works

1. **Synthesize & Cache:** Every `do: say` line is generated first and cached by SHA-256 hash (`~/.cache/aifilm/audio/`). Re-rendering unchanged lines is instant and free.
2. **Auto-Sync Animation:** `ffprobe` measures every clip's exact length and sets each `say` step's duration (`clip + pad`, default `0.35 s`) before rendering frames — keeping mouth movement, speech bubbles, captions, and camera cuts locked to the real voice.
3. **Mix & Mux:** FFmpeg places every spoken clip at its exact millisecond timestamp, ducks optional background music under dialogue, and muxes 192 kbps stereo AAC straight into your `.mp4`.

### Hear Real Sample Clips

- **[Listen: Offline System Voice (`provider: system`, $0, zero install)](/docs/samples/sample-system.mp3)** (`5.4 s`)
- **[Listen: OpenAI Neural Voice (`provider: openai`, voice `coral`)](/docs/samples/sample-openai.mp3)** (`8.8 s`)

### How `provider: auto` Picks Automatically

When you write `audio: true`, PraisonAI Film checks in order and picks the first ready backend:
1. **`elevenlabs`** (`ELEVENLABS_API_KEY` set) → 2. **`openai`** (`OPENAI_API_KEY` set) → 3. **`ollama`** (local Ollama speech model running) → 4. **`edge`** (`edge-tts` installed) → 5. **`kokoro`** (`kokoro-onnx` or `:8880` server running) → 6. **`piper`** (`piper` installed) → 7. **`system`** (built-in OS voice — always works offline).
