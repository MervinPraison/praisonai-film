---
title: Kokoro-82M Local Neural Voices
description: Use open-weight Kokoro-82M (Apache-2.0) for high-quality local offline neural voices via Kokoro-FastAPI or kokoro-onnx in PraisonAI Film.
---

# Kokoro-82M Local Neural Voices (`kokoro`)

**Kokoro-82M** is one of the highest-quality open-weight local TTS models (82M parameters, **Apache-2.0 license**), delivering natural intonation on standard CPUs or GPUs completely offline.

PraisonAI Film supports **both** ways to run Kokoro automatically:
1. **Kokoro-FastAPI server** on `http://localhost:8880/v1` *(recommended — instant startup, zero Python model-path config)*
2. **Direct local `kokoro-onnx` Python package**

---

## Option A: Kokoro-FastAPI Local Server (Recommended)

Start Kokoro-FastAPI (Docker or Python) listening on port `8880`:

```bash
docker run -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:latest
```

PraisonAI Film automatically detects `http://127.0.0.1:8880/v1`:

```bash
aifilm audio providers
aifilm audio test --provider kokoro --voice af_heart --out test-kokoro.mp3
```

---

## Option B: Direct Python `kokoro-onnx`

```bash
pip install kokoro-onnx soundfile
export KOKORO_MODEL_PATH="/path/to/kokoro-v1.0.onnx"
export KOKORO_VOICES_PATH="/path/to/voices-v1.0.bin"
```

---

## Add `audio:` to `film.yaml`

```yaml
title: Kokoro Local Voice
set: garden

audio:
  provider: kokoro
  speed: 1.0
  voices:
    mira: af_heart
    leo: am_michael

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "Kokoro sounds studio-grade right on a laptop.", to: leo}
  - {who: leo,  do: say, text: "And it is open-weight Apache two point zero.", to: mira, after: prev}

edits:
  cut: auto
```

---

## Popular Kokoro Voices

| Voice | Style |
|---|---|
| `af_heart` *(default actor 1)* | Warm American female |
| `am_michael` *(default actor 2)* | Natural American male |
| `bf_emma` *(default actor 3)* | Crisp British female |
| `bm_george` *(default actor 4)* | Rich British male |
| `af_bella` | Expressive American female |
| `am_adam` | Clear American male |
