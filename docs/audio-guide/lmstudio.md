---
title: LM Studio & OpenAI-Compatible TTS Servers
description: Connect PraisonAI Film to LM Studio (with a TTS plugin) or any local/cloud OpenAI-compatible /v1/audio/speech server such as Speaches, Kokoro-FastAPI, OpenedAI-Speech, or LiteLLM.
---

# LM Studio & OpenAI-Compatible Servers (`lmstudio` / `openai-compatible`)

Connect PraisonAI Film to **any server exposing the standard OpenAI `/v1/audio/speech` endpoint** — including **LM Studio** (when paired with a TTS plugin), **Kokoro-FastAPI**, **Speaches**, **OpenedAI-Speech**, **LiteLLM**, **Groq**, or **DeepInfra** — with **zero extra pip packages**.

---

## Important Note About LM Studio

**LM Studio** natively serves text LLMs at `http://localhost:1234/v1` and does **not** ship a built-in native TTS model out of the box yet. You have two great local workflows:

1. **LM Studio + TTS Plugin (`provider: lmstudio`)**: Run an LM Studio TTS plugin or middleware (such as `LMS_Speaks`) that exposes `/v1/audio/speech` on `http://localhost:1234/v1`.
2. **Recommended Local Stack (LM Studio + Local TTS)**: Use **LM Studio** to generate or revise your `film.yaml` scripts, and pair it with **[Ollama (`phonon`)](ollama.md)**, **[Kokoro-82M](kokoro.md)**, **[Piper](piper.md)**, or **[System OS Voices](system.md)** for local speech!

---

## Option 1: Using LM Studio (`http://localhost:1234/v1`)

```yaml
title: LM Studio Local Film
set: office

audio:
  provider: lmstudio
  base_url: http://localhost:1234/v1    # Default for provider: lmstudio
  model: tts-1
  voices:
    mira: alloy
    leo: echo

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "Connected to our local server!", to: leo}
  - {who: leo,  do: say, text: "Fast and completely private.", to: mira, after: prev}

edits:
  cut: auto
```

Test before rendering:

```bash
aifilm audio test --provider lmstudio --base-url http://localhost:1234/v1 --out test-lms.mp3
```

---

## Option 2: Any OpenAI-Compatible `/v1/audio/speech` Server

Use **`provider: openai-compatible`** with any `base_url:` (must start with `http://` or `https://`):

| Server | Typical `base_url` | Example `model` |
|---|---|---|
| **Kokoro-FastAPI** | `http://localhost:8880/v1` | `kokoro` |
| **Speaches (faster-whisper + Kokoro/Piper)** | `http://localhost:8000/v1` | `speaches-ai/Kokoro-82M-v1.0-ONNX` |
| **OpenedAI-Speech** | `http://localhost:8000/v1` | `tts-1` |
| **LiteLLM Proxy** | `http://localhost:4000/v1` | `openai/gpt-4o-mini-tts` |
| **Custom Cloud / Gateway** | `https://your-gateway.example/v1` | *(gateway model)* |

### Example YAML (`openai-compatible`)

```yaml
title: Custom TTS Server
set: cafe

audio:
  provider: openai-compatible
  base_url: http://localhost:8880/v1
  model: kokoro
  api_key_env: MY_TTS_API_KEY           # Optional env var (never write raw keys in YAML)
  voices:
    mira: af_heart
    leo: am_michael

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "Any OpenAI-compatible audio endpoint plugs right in.", to: leo}

edits:
  cut: auto
```

> **Security:** Never place API tokens inside `film.yaml`. Point `api_key_env:` to an environment variable (`export MY_TTS_API_KEY="..."`), or leave it out for unauthenticated local servers.
