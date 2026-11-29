---
title: Audio, Voices & Music
description: Step-by-step guide to automatic spoken dialogue, lip-synced timing, background music ducking, and all 10 voice providers (ElevenLabs, OpenAI, Ollama, Kokoro, Edge, LM Studio, Piper, System, and pre-recorded files).
---

# Audio, Voices & Music

Turn any `film.yaml` with `do: say` lines into a **fully voiced, audio-synced MP4** — with automatic distinct voices per character, lip-synced timing, and optional background music that ducks smoothly under speech.

> **Dedicated Page for Every Provider:** Browse the **[Audio & Voices Guide](../audio-guide/index.md)** or jump directly to your provider:
> **[ElevenLabs](../audio-guide/elevenlabs.md)** · **[OpenAI TTS](../audio-guide/openai.md)** · **[Edge TTS](../audio-guide/edge.md)** · **[Ollama](../audio-guide/ollama.md)** · **[LM Studio & OpenAI-Compatible](../audio-guide/lmstudio.md)** · **[Kokoro-82M](../audio-guide/kokoro.md)** · **[Piper](../audio-guide/piper.md)** · **[System OS Voices](../audio-guide/system.md)** · **[Pre-Recorded Files](../audio-guide/prerecorded-files.md)** · **[Background Music & Ducking](../audio-guide/music-and-ducking.md)**

---

## 1. Does Audio Run Automatically When You Render a YAML?

- **By default (no `audio:` line):** Your film renders **silently** so fast visual previews stay instant and never make surprise API calls.
- **Add ONE line (`audio: true`) to `film.yaml`** — or pass **`--audio`** in the terminal — and PraisonAI Film immediately generates spoken voices for every `do: say` line and muxes stereo AAC audio into your `.mp4`:

```yaml
title: Morning Coffee
set: cafe
audio: true                     # <-- ONE LINE enables automatic voices!

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "Want a flat white?", to: leo}
  - {who: leo,  do: say, text: "Always. Two sugars.", to: mira, after: prev}

edits:
  cut: auto
```

Or keep `film.yaml` unchanged and turn audio on or off from the CLI:

```bash
# Speak every say line using the best ready provider on your computer
aifilm render film.yaml --out coffee.mp4 --audio

# Pick a specific provider on the command line
aifilm render film.yaml --out coffee.mp4 --audio elevenlabs
aifilm render film.yaml --out coffee.mp4 --audio ollama
aifilm render film.yaml --out coffee.mp4 --audio system

# Temporarily mute a film that has audio: enabled (fast silent visual check)
aifilm render film.yaml --out preview-silent.mp4 --no-audio
```

---

## 2. How Audio-First Sync Works

PraisonAI Film generates audio **before** rendering video frames so sound and picture never drift out of sync:

1. **Synthesize & Cache:** Every `do: say` line is synthesized using your chosen provider and cached on disk by SHA-256 hash (`~/.cache/aifilm/audio/`). Re-rendering unchanged lines is **instant and free**.
2. **Measure Exact Duration:** Each spoken clip is measured with `ffprobe`.
3. **Sync the Animation:** For any `say` step without a hard-coded `dur:`, the engine automatically sets its duration to `clip_duration + pad` (default `0.35 s` breathing room) — so character mouth animation, speech bubbles, captions, and automatic camera cuts stay locked to the real voice!
4. **Mix & Master:** FFmpeg places every spoken clip at its exact millisecond timestamp, optionally ducks background music underneath dialogue, and muxes 192 kbps stereo AAC straight into your `.mp4`.

### Hear Real Output Clips

Listen to real `.mp3` clips generated directly by `aifilm audio test`:

- **[Listen: Built-in Offline System Voice (`provider: system`, $0, zero install)](/docs/audio/sample-system.mp3)** (`5.4 s`, macOS `Samantha`)
- **[Listen: Neural Cloud Voice (`provider: openai`, voice `coral`)](/docs/audio/sample-openai.mp3)** (`8.8 s`, `gpt-4o-mini-tts`)

---

## 3. Check What Is Ready Right Now

Run one command to see every voice provider and which ones are already ready on your machine:

```bash
aifilm audio providers
```

Test any provider in 2 seconds before rendering a full film:

```bash
aifilm audio test --provider system --out test.mp3
aifilm audio test --provider openai --voice coral --out test.mp3
aifilm audio test --provider elevenlabs --voice rachel --out test.mp3
aifilm audio test --provider ollama --model phonon --voice Zoey --out test.mp3
```

---

## 4. All Supported Audio Providers

| Provider | Best For | Runs Where | Cost | One-Line Setup |
|---|---|---|---|---|
| **`auto`** *(default)* | Easiest start — picks best ready provider automatically | Local or Cloud | Varies | `audio: true` |
| **`system`** | Zero-setup instant voices (`say` / `espeak-ng` / Windows SAPI) | 100% Offline | Free | `audio: system` |
| **`edge`** | Free studio-quality neural voices (no API key) | Cloud | Free | `pip install edge-tts` → `audio: edge` |
| **`ollama`** | Local open-weight AI voices via Ollama (`phonon`) | 100% Offline | Free | `ollama pull phonon` → `audio: ollama` |
| **`kokoro`** | Best open-weight local neural voices (Kokoro-82M, Apache-2.0) | 100% Offline | Free | Kokoro-FastAPI `:8880` or `pip install kokoro-onnx` |
| **`piper`** | Ultra-fast local CPU voices (laptops & Raspberry Pi) | 100% Offline | Free | `pip install piper-tts` → `provider: piper` |
| **`lmstudio`** | Local LM Studio server (`:1234/v1`) with a TTS plugin | 100% Offline | Free | `provider: lmstudio` (see LM Studio note below) |
| **`openai-compatible`** | Any `/v1/audio/speech` server (Speaches, OpenedAI-Speech, LiteLLM) | Local or Cloud | Varies | `provider: openai-compatible` + `base_url:` |
| **`openai`** | Expressive neural TTS (`gpt-4o-mini-tts` with style `instructions:`) | Cloud API | Paid API | `export OPENAI_API_KEY="sk-..."` → `audio: openai` |
| **`elevenlabs`** | Cinema-grade storytelling voices (`eleven_multilingual_v2`) | Cloud API | Paid API | `export ELEVENLABS_API_KEY="sk_..."` → `audio: elevenlabs` |
| **`file`** | Your own pre-recorded `.mp3` / `.wav` voice actor files | 100% Offline | Free | `audio: file` + `audio: ./line1.mp3` on `say` steps |

### How `provider: auto` Chooses Automatically

When you write `audio: true`, PraisonAI Film checks in order and picks the first ready backend:
1. **`elevenlabs`** if `ELEVENLABS_API_KEY` is set
2. **`openai`** if `OPENAI_API_KEY` is set
3. **`ollama`** if local Ollama is running with a speech model (such as `phonon`)
4. **`edge`** if `edge-tts` is installed
5. **`kokoro`** if `kokoro-onnx` or a local Kokoro-FastAPI server (`:8880`) is running
6. **`piper`** if `piper` is installed
7. **`system`** (built-in OS voice — always works offline!)

---

## 5. Step-by-Step Setup for Each Provider

> **Security rule:** Never put raw API keys inside `film.yaml`. Always set them as environment variables in your terminal (or specify a custom variable name with `api_key_env:`).

### A. ElevenLabs (Best Cinema Quality)

**Step 1:** Export your API key in the terminal:

```bash
export ELEVENLABS_API_KEY="sk_your_elevenlabs_key"
```

**Step 2:** Add `audio:` to `film.yaml` (use built-in voice names like `rachel`, `adam`, `aria`, `sarah`, `george`, `daniel`, `lily`, `charlie` — or paste any ElevenLabs `voice_id`):

```yaml
audio:
  provider: elevenlabs
  model: eleven_multilingual_v2   # or eleven_flash_v2_5 / eleven_turbo_v2_5
  stability: 0.5
  similarity_boost: 0.75
  voices:
    mira: rachel
    leo: adam
```

**Step 3:** Render:

```bash
aifilm render film.yaml --out movie.mp4
```

---

### B. OpenAI TTS (Great Expressive Voices + Style Instructions)

**Step 1:** Export your OpenAI API key:

```bash
export OPENAI_API_KEY="sk-your-openai-key"
```

**Step 2:** Configure `film.yaml` (voices: `coral`, `ash`, `alloy`, `ballad`, `echo`, `fable`, `nova`, `onyx`, `sage`, `shimmer`, `verse`):

```yaml
audio:
  provider: openai
  model: gpt-4o-mini-tts          # or tts-1 / tts-1-hd
  instructions: "Warm, cheerful storybook narration."
  voices:
    mira: coral
    leo: ash
```

---

### C. Local Ollama (100% Free & Offline AI Voices)

Ollama natively supports local speech models (such as **`phonon`**) over its OpenAI-compatible `/v1/audio/speech` endpoint.

**Step 1:** Pull Ollama's lightweight local speech model (~65 MB, Apache-2.0):

```bash
ollama pull phonon
```

**Step 2:** Add `audio:` to `film.yaml` (built-in voices include `Zoey`, `Easton`, `Freya`, `default`):

```yaml
audio:
  provider: ollama
  model: phonon
  base_url: http://localhost:11434/v1   # optional (reads OLLAMA_HOST automatically)
  voices:
    mira: Zoey
    leo: Easton
```

**Step 3:** Render — 100% locally with zero cloud cost!

---

### D. Local LM Studio & Any OpenAI-Compatible TTS Server

> **Important note about LM Studio:** LM Studio natively serves text LLMs on `http://localhost:1234/v1` and does **not** include a built-in TTS model out of the box yet. You have two easy options:
> 1. **Use an LM Studio TTS plugin** (such as community plugins like `LMS_Speaks` that expose `/v1/audio/speech` on `http://localhost:1234/v1`) and set `provider: lmstudio`.
> 2. **Best local combo:** Use **LM Studio** to generate/revise your `film.yaml` script, and pair it with **Ollama (`phonon`)**, **Kokoro-FastAPI**, **Piper**, or **`system`** for local voices!

```yaml
# Option 1: LM Studio with a TTS plugin exposing /v1/audio/speech
audio:
  provider: lmstudio
  base_url: http://localhost:1234/v1
  model: tts-1

# Option 2: Any OpenAI-compatible TTS server (Kokoro-FastAPI, Speaches, OpenedAI-Speech, LiteLLM)
audio:
  provider: openai-compatible
  base_url: http://localhost:8880/v1
  model: kokoro
  voices:
    mira: af_heart
    leo: am_michael
```

---

### E. Local Kokoro-82M (Highest-Quality Open-Source Local Voices)

PraisonAI Film automatically connects to a local **Kokoro-FastAPI** server on `http://localhost:8880/v1` OR uses local `kokoro-onnx` Python files:

```yaml
audio:
  provider: kokoro
  voices:
    mira: af_heart
    leo: am_michael
```

---

### F. Free Cloud Neural Voices Without an API Key (`edge`)

**Step 1:** Install the optional `edge-tts` helper:

```bash
pip install edge-tts
```

**Step 2:** Set `audio: edge` in `film.yaml`:

```yaml
audio:
  provider: edge
  voices:
    mira: en-US-AriaNeural
    leo: en-US-GuyNeural
```

---

### G. Zero-Setup Offline OS Voices (`system`)

Works immediately on macOS (`say`), Linux (`espeak-ng` / `espeak`), and Windows (PowerShell `System.Speech`) with **no extra install and no internet**:

```yaml
audio: system
```

---

### H. Local Piper ONNX (`piper`)

For ultra-fast CPU voice synthesis on older laptops or Raspberry Pi:

```bash
pip install piper-tts
```

```yaml
audio:
  provider: piper
  model: ./voices/en_US-lessac-medium.onnx
```

---

### I. Pre-Recorded Voice Actor Files (`file`)

Already recorded your own `.mp3` or `.wav` lines? Attach them straight to any `say` step and PraisonAI Film will auto-sync mouth animation, bubbles, and camera cuts to your real recordings:

```yaml
audio: file
action:
  - {who: mira, do: say, text: "Welcome to our studio!", audio: ./lines/mira-01.wav}
  - {who: leo,  do: say, text: "Glad to be here.", audio: ./lines/leo-01.mp3, after: prev}
```

> You can also mix and match: set `provider: elevenlabs` for most lines and add `audio: ./special.wav` on one specific `say` step!

---

## 6. Assigning Voices Per Character or Per Line

If you do not specify voices, PraisonAI Film **automatically assigns a different voice to each character** in your cast. You can override voices in three convenient places (most specific wins):

1. **Per `say` step:** `- {who: mira, do: say, text: "Shh!", voice: whisper_id}`
2. **In `audio.voices:`:** `voices: {mira: coral, leo: ash}`
3. **Directly on `cast:`:**
   ```yaml
   cast:
     mira: {from: mira, at: mark.A, voice: rachel}
     leo:  {from: leo,  at: mark.B, voice: adam}
   ```

---

## 7. Background Music & Automatic Dialogue Ducking (`music:`)

Add a `.mp3` or `.wav` soundtrack under `audio.music:` — it works with **any** voice provider (or by itself for a music-only montage!).

### Simple One-Line Music

```yaml
audio:
  provider: auto
  music: ./cafe-jazz.mp3
```

### Full Music & Ducking Controls

```yaml
audio:
  provider: elevenlabs
  volume: 1.0                   # Dialogue loudness (default 1.0)
  music:
    file: ./cafe-jazz.mp3       # Relative to film.yaml (or absolute path)
    volume: 0.18                # Music level (0.0 to 1.0, default 0.18)
    duck: 0.35                  # Automatically lowers music while characters speak (0..1)
    fade_in: 0.8                # Gentle fade-in at start (seconds)
    fade_out: 1.5               # Gentle fade-out at end (seconds)
    loop: true                  # Loop music automatically to match film length
```

---

## 8. Complete `audio:` Reference

| Key | Default | What It Does |
|---|---|---|
| `provider` | `auto` | Voice backend (`auto`, `system`, `edge`, `ollama`, `kokoro`, `piper`, `lmstudio`, `openai-compatible`, `openai`, `elevenlabs`, `file`) |
| `model` | Provider default | TTS model name (`phonon`, `gpt-4o-mini-tts`, `eleven_multilingual_v2`, `.onnx` path, etc.) |
| `voice` | Auto per actor | Default voice name or ID for every speaker |
| `voices` | `{}` | Map of character ID → voice (`{mira: rachel, leo: adam}`) |
| `base_url` | Provider default | Custom OpenAI-compatible base URL (`http://localhost:11434/v1`, `http://localhost:1234/v1`, `http://localhost:8880/v1`) |
| `api_key_env` | Provider default | Environment variable name holding your API key (never write secrets in YAML) |
| `speed` | `1.0` | Speaking speed multiplier (`0.5` to `2.0`) |
| `instructions` | *(none)* | Voice style instructions for OpenAI `gpt-4o-mini-tts` |
| `stability` / `similarity_boost` | `0.5` / `0.75` | ElevenLabs voice settings (`0.0` to `1.0`) |
| `sync` | `true` | Automatically adjust each `say` step's duration to match its real spoken audio length |
| `pad` | `0.35` | Seconds of natural breathing room added after each spoken line when `sync: true` |
| `volume` | `1.0` | Dialogue track volume multiplier |
| `music` | *(none)* | Path string or `{file, volume, duck, fade_in, fade_out, loop}` background track |
