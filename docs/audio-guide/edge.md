---
title: Microsoft Edge Neural Voices (Free)
description: Generate free studio-quality neural voices with zero API key using edge-tts in PraisonAI Film.
---

# Microsoft Edge Neural Voices (`edge`)

Get **free, studio-quality neural voices across 50+ languages** with **no API key and no account** using Microsoft Edge's online neural TTS via `edge-tts`.

> **Note:** `edge` requires an active internet connection. For 100% offline local neural voices, see **[Ollama](ollama.md)**, **[Kokoro-82M](kokoro.md)**, **[Piper](piper.md)**, or **[System OS Voices](system.md)**.

---

## Step 1: Install `edge-tts` (One Time)

```bash
pip install edge-tts
```

Verify it is ready:

```bash
aifilm audio providers
```

You should see **`edge  READY`**.

---

## Step 2: Test a Voice

```bash
aifilm audio test --provider edge --voice en-US-AriaNeural --out test-edge.mp3
```

---

## Step 3: Add `audio:` to `film.yaml`

### Quickest Setup (1 Line)

```yaml
audio: edge
```

### Multi-Character Example

```yaml
title: Park Hello
set: park

audio:
  provider: edge
  speed: 1.0
  voices:
    mira: en-US-AriaNeural
    leo: en-US-GuyNeural

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.C}

action:
  - {who: mira, do: say, text: "Free neural voices with zero API keys!", to: leo}
  - {who: leo,  do: say, text: "And every cut stays synced automatically.", to: mira, after: prev}

edits:
  cut: auto
```

---

## Popular Edge Neural Voices

| Voice | Accent / Style |
|---|---|
| `en-US-AriaNeural` *(default actor 1)* | US English — expressive, natural |
| `en-US-GuyNeural` *(default actor 2)* | US English — friendly narrator |
| `en-GB-SoniaNeural` *(default actor 3)* | British English — warm |
| `en-GB-RyanNeural` *(default actor 4)* | British English — clear |
| `en-AU-NatashaNeural` | Australian English |
| `en-US-JennyNeural` | US English — conversational |

Run `edge-tts --list-voices` in your terminal to browse hundreds of multilingual voices (Spanish, French, Hindi, Tamil, Japanese, German, etc.).
