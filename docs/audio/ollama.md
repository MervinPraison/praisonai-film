---
title: Local Ollama Voices (Offline & Free)
description: Run 100% local, free, open-weight AI voices with Ollama's native /v1/audio/speech endpoint and Phonon in PraisonAI Film.
---

# Local Ollama Voices (`ollama`)

Run **100% offline, free, private AI voices** directly on your Mac or Linux machine using **Ollama's native `/v1/audio/speech` endpoint** and lightweight open-weight speech models like **`phonon`** (~65 MB, Apache-2.0) — with **zero extra pip packages**.

---

## Step 1: Install Ollama & Pull a Local Speech Model

Install Ollama from [ollama.com](https://ollama.com/), then pull a local speech model:

```bash
ollama pull phonon
```

Verify Ollama is serving it and PraisonAI Film detects it:

```bash
aifilm audio providers
```

You should see **`ollama  READY`** showing `phonon`.

---

## Step 2: Test a Local Ollama Voice

```bash
aifilm audio test --provider ollama --model phonon --voice Zoey --out test-ollama.mp3
```

---

## Step 3: Add `audio:` to `film.yaml`

### Quickest Setup (1 Line)

```yaml
audio: ollama
```

### Full Local Multi-Character Film Example

```yaml
title: Offline Studio
set: office
style: studio_ink

audio:
  provider: ollama
  model: phonon                          # Default Ollama speech model
  base_url: http://localhost:11434/v1    # Optional (reads OLLAMA_HOST automatically)
  voices:
    mira: Zoey
    leo: Easton

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "This entire film rendered offline with Ollama.", to: leo}
  - {who: leo,  do: say, text: "Zero cloud uploads and zero API fees.", to: mira, after: prev}

edits:
  cut: auto
```

Render:

```bash
aifilm render film.yaml --out offline-studio.mp4
```

---

## Built-In `phonon` Voices

Run `ollama show phonon` to inspect all voices bundled in your installed checkpoint. Common built-in profiles include:
- `Zoey` *(default actor 1)*
- `Easton` *(default actor 2)*
- `Freya` *(default actor 3)*
- `default`

---

## Remote Ollama Server (`OLLAMA_HOST` or `base_url`)

Running Ollama on another machine (like a GPU workstation or DGX box on your LAN)? Set `OLLAMA_HOST` or `base_url:` in `film.yaml`:

```yaml
audio:
  provider: ollama
  model: phonon
  base_url: http://192.168.1.50:11434/v1
```

---

## Troubleshooting

- **"Could not reach TTS server at http://127.0.0.1:11434/v1/audio/speech"**: Start Ollama (`ollama serve` or launch the Ollama app) and verify with `ollama list`.
- **HTTP 404 / model not found**: Make sure you pulled the speech model (`ollama pull phonon`) and are running a version of Ollama that supports `/v1/audio/speech`.
