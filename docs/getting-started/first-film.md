---
title: Make & Revise Your First Film
description: Create a portable starter film, render hello.mp4, make a one-line revision, try a new visual style, and export full-HD.
---

# Make & Revise Your First Film

This 5-minute walkthrough takes you from zero to a rendered MP4, a revised cut, a style switch, and a full-HD export.

---

## Step 1: Create a New Film Folder

Run:

```bash
aifilm new hello
```

This creates a self-contained folder `hello/` with two files:

- `hello/film.yaml` — your editable film script
- `hello/film.schema.json` — autocomplete rules for VS Code and other editors

You can move or zip the `hello/` folder anywhere on your computer (or send it to a teammate) and it will still work.

---

## Step 2: Render Your First Preview

Render a fast 640×360 preview MP4 (12 fps):

```bash
aifilm render hello/film.yaml --out hello.mp4
```

Open `hello.mp4` in QuickTime, VLC, or your browser. You will see Mira standing in a garden, waving under the title card **HELLO FROM FILM**, with a subtle transparent **`PraisonAI Film`** watermark in the bottom-right corner.

![Animated preview of hello.mp4 starter film](../images/demo-starter.gif)

---

## Step 3: Edit One Line and Render a Revision

Open `hello/film.yaml` in any text editor. It looks like this:

```yaml
# yaml-language-server: $schema=./film.schema.json
# Change the title or choose another style, then render again.
title: Hello from Film
card_seconds: 1
style: studio_ink
duration: 2
set: garden
cast:
  mira: {from: mira, at: [100, 80]}
action:
  - {who: mira, do: wave, at: 0, dur: 1}
cameras:
  portrait: {preset: medium, who: mira}
edits:
  cut: [[0, portrait]]
```

Change `title: Hello from Film` to:

```yaml
title: Second take
```

Save the file and render a second MP4:

```bash
aifilm render hello/film.yaml --out revision.mp4
```

Open `revision.mp4` — your updated title card is ready in seconds!

![Revised film preview showing Second Take](../images/revision-second-take.jpg)

> **Safe output protection:** PraisonAI Film never overwrites an existing `.mp4` by mistake. Pass `--overwrite` when you intentionally want to replace a file. If your YAML has a typo, `aifilm` stops with a clear message and keeps your previous `.mp4` intact.

---

## Step 4: Switch Visual Styles Instantly

Render the exact same story in another built-in style — no re-animating required:

```bash
aifilm render hello/film.yaml --style realistic --out realistic.mp4
aifilm render hello/film.yaml --style blueprint_ink --out blueprint.mp4
aifilm render hello/film.yaml --style storybook_watercolor --out storybook.mp4
```

Or change `style: studio_ink` inside `hello/film.yaml` to save the new look permanently.

---

## Step 5: Add Automatic Voices & Background Music (Optional)

Add `audio: true` to `film.yaml` (or pass `--audio`) and every `do: say` line is spoken automatically with lip-synced timing:

```bash
aifilm audio providers                         # See which voice providers are ready
aifilm render hello/film.yaml --out voiced.mp4 --audio
```

See **[Audio, Voices & Music](../features/audio.md)** for **ElevenLabs**, **OpenAI**, **local Ollama (`phonon`)**, **Kokoro**, **Edge**, **LM Studio**, offline **System** voices, and background music ducking.

---

## Step 6: Export Full-HD (`--final`)

When you are happy with your preview, add `--final` to run the G0–G3 quality checks and render **1920×1080 @ 24 fps** (or **1080×1920** for `size: 9x16` portrait films):

```bash
aifilm render hello/film.yaml --final --out hello-hd.mp4
```

---

## Next Steps

- Learn every key you can write in **[How a Film File Works](../features/film-yaml.md)**.
- Browse all 6 built-in looks in the **[Visual Style Gallery](../styles-guide/index.md)**.
