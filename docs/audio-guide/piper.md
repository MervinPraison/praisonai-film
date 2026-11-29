---
title: Piper ONNX Local CPU Voices
description: Run ultra-fast, lightweight offline CPU neural voices using Piper ONNX in PraisonAI Film.
---

# Piper ONNX Voices (`piper`)

**Piper** is an ultra-fast, lightweight ONNX neural TTS engine designed to run in real time on low-power CPUs, laptops, and even Raspberry Pi (~300 MB RAM, 100% offline).

---

## Step 1: Install Piper & Download a Voice `.onnx` Model

```bash
pip install piper-tts
```

Download an `.onnx` voice model (plus its `.onnx.json` config file) from the Piper voice catalog, for example `en_US-lessac-medium.onnx`, and place it in `./voices/` (or set `export PIPER_MODEL=/path/to/en_US-lessac-medium.onnx`).

Verify:

```bash
aifilm audio providers
```

---

## Step 2: Test a Voice

```bash
aifilm audio test --provider piper --model ./voices/en_US-lessac-medium.onnx --out test-piper.mp3
```

---

## Step 3: Add `audio:` to `film.yaml`

```yaml
title: Lightweight Offline Film
set: kitchen

audio:
  provider: piper
  model: ./voices/en_US-lessac-medium.onnx
  speed: 1.0

cast:
  mira: {from: mira, at: mark.A}

action:
  - {who: mira, do: say, text: "Fast offline voices running purely on CPU!"}

edits:
  cut: auto
```

Render:

```bash
aifilm render film.yaml --out fast-local.mp4
```
