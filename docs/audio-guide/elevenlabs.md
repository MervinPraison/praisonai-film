---
title: ElevenLabs Voices
description: Step-by-step guide to using ElevenLabs cinema-grade voices in PraisonAI Film (film.yaml), including voice aliases, models, stability, and CLI testing.
---

# ElevenLabs Voices

Use **ElevenLabs** for cinema-grade, ultra-natural storytelling voices directly from `film.yaml` — with **zero extra pip packages** (built into PraisonAI Film using standard HTTPS).

---

## Step 1: Set Your API Key

Get an API key from [elevenlabs.io](https://elevenlabs.io/) and export it in your terminal. **Never paste raw API keys into `film.yaml`.**

```bash
export ELEVENLABS_API_KEY="sk_your_elevenlabs_api_key"
```

Verify PraisonAI Film sees it:

```bash
aifilm audio providers
```

You should see **`elevenlabs  READY`**.

---

## Step 2: Test a Voice in 2 Seconds

```bash
aifilm audio test --provider elevenlabs --voice rachel --out test-el.mp3
```

---

## Step 3: Add `audio:` to `film.yaml`

### Quickest Setup (1 Line)

```yaml
audio: elevenlabs
```

PraisonAI Film automatically assigns distinct ElevenLabs voices (`rachel`, `adam`, `aria`, `george`, …) to each cast member.

### Full Multi-Character Film Example

```yaml
title: Rainy Cafe
set: cafe
env: {time: dusk, weather: rain}
style: realistic

audio:
  provider: elevenlabs
  model: eleven_multilingual_v2   # or eleven_flash_v2_5 / eleven_turbo_v2_5
  stability: 0.5                  # 0.0 (expressive) to 1.0 (steady)
  similarity_boost: 0.75          # 0.0 to 1.0
  speed: 1.0
  voices:
    mira: rachel                  # Built-in alias OR any custom ElevenLabs voice_id
    leo: adam

cast:
  mira: {from: mira, at: mark.A}
  leo:  {from: leo,  at: mark.B}

action:
  - {who: mira, do: say, text: "Made it just before the rain picked up!", to: leo}
  - {who: leo,  do: say, text: "Good timing. Let's warm up with coffee.", to: mira, after: prev}

edits:
  cut: auto
```

Render your voiced film:

```bash
aifilm render film.yaml --out rainy-cafe.mp4
```

---

## Built-In Voice Aliases (or Custom `voice_id`)

You can write any of these friendly names — or paste **any custom / cloned ElevenLabs `voice_id`** directly:

| Alias | Voice ID | Alias | Voice ID |
|---|---|---|---|
| `rachel` | `21m00Tcm4TlvDq8ikWAM` | `adam` | `pNInz6obpgDQGcFmaJgB` |
| `aria` | `9BWtsMINqrJLrRacOk9x` | `george` | `JBFqnCBsd6RMkjVDRZzb` |
| `sarah` / `bella` | `EXAVITQu4vr4xnSDxMaL` | `daniel` | `onwK4e9ZLuTAKqWW03F9` |
| `lily` | `pFZP5JQG7iQjIQuC4Bku` | `charlie` | `IKne3meq5aSn9XLyUdCD` |
| `jessica` | `cgSgspJ2msm6clMCkdW9` | `callum` | `N2lVS1w4EtoT3dr4eOWO` |
| `matilda` | `XrExE9yKIg1WjnnlVkGX` | `chris` | `iP95p4xoKVk53GoZ742B` |
| `laura` | `FGY2WhTYpPnrIDTdsKH5` | `eric` | `cjVigY5qzO86Huf0OWal` |
| `brian` | `nPczCjzI2devNBz1zQrb` | `will` | `bIHbv24MWmeRgasZH58o` |
| `josh` | `TxGEqnHWrfWFTfGW9XjX` | *(custom)* | Paste any ElevenLabs Voice ID |

---

## Supported Options

| Option | Default | Description |
|---|---|---|
| `model` | `eleven_multilingual_v2` | Any ElevenLabs TTS model (`eleven_multilingual_v2`, `eleven_flash_v2_5`, `eleven_turbo_v2_5`) |
| `stability` | `0.5` | Lower = more emotional variation; higher = steadier cadence |
| `similarity_boost` | `0.75` | How closely output sticks to the original voice |
| `api_key_env` | `ELEVENLABS_API_KEY` | Custom environment variable name if you store your key elsewhere |
| `speed` | `1.0` | Speaking rate multiplier (`0.5`–`2.0`) |

> **Cost-saving cache:** Every synthesized line is cached by content hash in `~/.cache/aifilm/audio/`. Tweaking camera angles, lighting, weather, or visual styles reuses your cached ElevenLabs clips at **$0**.
