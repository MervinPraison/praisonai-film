---
title: Background Music, Ducking & Per-Character Voices
description: Add looping background music with automatic dialogue ducking, fades, volume controls, and assign unique voices per character or per line in film.yaml.
---

# Background Music, Ducking & Per-Character Voices

Combine any voice provider with a background soundtrack (`music:`) and give every character (or individual line) its own voice and pacing.

---

## 1. Assigning Voices Per Character & Per Line

If you don't specify voices, PraisonAI Film **automatically assigns a different voice to each character**. To choose exact voices, set them in any of three places (most specific wins):

1. **On a single `say` step** (`voice:`):
   ```yaml
   action:
     - {who: mira, do: say, text: "Breaking news!", voice: coral}
   ```
2. **In `audio.voices:`** (central map at the top of `film.yaml`):
   ```yaml
   audio:
     provider: openai
     voices:
       mira: coral
       leo: ash
   ```
3. **Directly on `cast:`** (next to each character's appearance):
   ```yaml
   cast:
     mira: {from: mira, at: mark.A, voice: rachel}
     leo:  {from: leo,  at: mark.B, voice: adam}
   ```

---

## 2. Adding Background Music (`music:`)

Drop any `.mp3` or `.wav` track next to `film.yaml` and reference it under `audio.music:`. It works with **any** voice provider — or on its own for a silent visual montage with music!

### Simple One-Line Music

```yaml
audio:
  provider: auto
  music: ./cafe-jazz.mp3
```

### Full Music & Automatic Dialogue Ducking

```yaml
audio:
  provider: elevenlabs
  volume: 1.0                   # Dialogue loudness (default 1.0)
  sync: true                    # Auto-sync say beat duration to real audio length
  pad: 0.35                     # Natural breathing pause after each spoken line (seconds)
  music:
    file: ./cafe-jazz.mp3       # Path relative to film.yaml (or absolute path)
    volume: 0.18                # Base music level (0.0 to 1.0, default 0.18)
    duck: 0.35                  # Automatically lowers music while someone speaks (0..1)
    fade_in: 0.8                # Gentle fade-in at start (seconds)
    fade_out: 1.5               # Gentle fade-out at end (seconds)
    loop: true                  # Loop music smoothly to match the film's exact length
```

### Music Settings Reference

| Key | Default | What It Controls |
|---|---|---|
| `file` | *(required)* | Path to a local `.mp3` or `.wav` soundtrack |
| `volume` | `0.18` | Base music loudness (`0.0` = muted, `1.0` = full) |
| `duck` | `0.35` | Sidechain ducking intensity under dialogue (`0` = off, `0.5` = strong cinema ducking) |
| `fade_in` | `0.6` | Fade-in duration in seconds |
| `fade_out` | `1.2` | Fade-out duration in seconds before the video ends |
| `loop` | `true` | Automatically loops shorter tracks to cover the full film |

---

## 3. Controlling Sync, Pauses & Speaking Speed

| Key | Default | What It Controls |
|---|---|---|
| `sync` | `true` | Automatically matches each `say` step's duration to the actual spoken audio length (unless the step sets `dur:` explicitly) |
| `pad` | `0.35` | Extra seconds of breathing pause after each spoken line |
| `speed` | `1.0` | Speaking speed multiplier (`0.5` slower to `2.0` faster) |
| `volume` | `1.0` | Dialogue track loudness multiplier |

> **Tip:** Always use `duration: auto` (the default in `aifilm new`) when audio is enabled so your video automatically extends to fit every spoken line cleanly.
