# PraisonAI Film (`aifilm`)

Create a short animated film from editable YAML, change a shot, weather, or visual style, and render a revised MP4 locally.

- **Documentation & Visual Guides:** [https://film.praison.ai](https://film.praison.ai)
- **Personal, non-commercial use:** Free, including full-HD 1920×1080 local export. Generated films include a subtle transparent **`PraisonAI Film`** corner watermark by default.
- **Commercial use:** Requires a separate paid commercial licence from PraisonAI — contact [PraisonAI](https://praison.ai/) before using the engine for client commissions, agency work, brand campaigns, or sponsored videos (licensed projects can omit the watermark with `watermark: false`).

## Install

Use Python 3.10 or newer inside a virtual environment on **macOS**, **Ubuntu/Linux (including WSL)**, or **Windows**.

```sh
python -m pip install -U aifilm
```

### System and browser setup (one-time)

PraisonAI Film renders locally using FFmpeg (`libx264`) and Playwright's Chromium headless shell. Once installed, rendering works completely offline.

- **macOS:**
  ```sh
  brew install ffmpeg
  python -m playwright install --only-shell chromium
  ```
- **Ubuntu / Debian Linux (or WSL):**
  ```sh
  sudo apt install -y ffmpeg libatomic1
  python -m playwright install --with-deps --only-shell chromium
  ```
- **Windows (PowerShell):**
  ```powershell
  winget install Gyan.FFmpeg
  python -m playwright install --only-shell chromium
  ```

*(With Playwright 1.65.2, the macOS arm64 headless shell download measured ~101 MiB.)*

## Render your first MP4 and revise it

Verify your environment, create a portable starter project, and render your first preview:

```sh
aifilm doctor
aifilm new hello
aifilm render hello/film.yaml --out hello.mp4
```

1. Open `hello.mp4` (a two-second greeting with a title card and a waving character).
2. Open `hello/film.yaml` and edit one field — for example, change `title: Hello from Film` to `title: Second take` (or change the spoken line).
3. Render the revised cut:
   ```sh
   aifilm render hello/film.yaml --out revision.mp4
   ```

Move the entire `hello/` folder anywhere to share the editable project and its local editor schema (`./film.schema.json`).

Previews render at 640×360 @ 12 fps (landscape). Add `--final` to run the G0–G3 quality checks and export 1920×1080 @ 24 fps (portrait films use vertical dimensions). A failed check reports the failing stage and leaves any previous output intact; replacing an existing file requires `--overwrite`.

## Audio, voices, and background music

Add `audio: true` to `film.yaml` (or pass `--audio` on the CLI) to automatically speak every `do: say` line with lip-synced timing and optional ducked background music (`music:`):

```sh
aifilm audio providers                                  # Check which voice providers are ready
aifilm audio test --provider system --out test.mp3      # Quick 2-second voice test
aifilm render hello/film.yaml --out voiced.mp4 --audio  # Auto-synced voiced MP4
```

Supported providers include **System** (built-in offline OS voices), **Ollama** (`/v1/audio/speech` with `phonon`), **Kokoro**, **Piper**, **LM Studio / OpenAI-compatible servers**, **Edge**, **OpenAI TTS**, **ElevenLabs**, and pre-recorded **`.wav`/`.mp3` files**. See the **[Audio Guide](https://film.praison.ai/docs/audio)**.

## Visual styles, CLI tools, and Python SDK

Six built-in visual styles ship with `aifilm` (`studio_ink`, `clean_vector`, `storybook_watercolor`, `riso_print`, `blueprint_ink`, `realistic`), and external style plugins are discovered automatically via the `praisonai_motion.styles` Python entry-point group.

```sh
aifilm check hello/film.yaml
aifilm list
aifilm from-script story.fountain --out story.yaml
aifilm style list
aifilm style switcher hello/film.yaml --out switcher.html
aifilm render hello/film.yaml --style realistic --out realistic.mp4
aifilm render hello/film.yaml --style blueprint_ink --out blueprint.mp4
aifilm style new my_style --package
python -m pip install ./praisonai-motion-style-my-style
aifilm style validate my_style --film hello/film.yaml
aifilm render hello/film.yaml --style my_style --out custom.mp4
```

Only load trusted films and style packs; extensions can execute Python and JavaScript.

```python
from aifilm import check, new_project, render

film = new_project("greeting")
check(film)
render(film, "greeting.mp4", audio="system")
```

Projects and outputs belong to the caller. Reusable caches are stored in `$XDG_CACHE_HOME/aifilm` or `~/.cache/aifilm` (override with `FILM_CACHE_DIR`). The installed package and built-in assets can be read-only.

## Licensing and commercial contact

- **Personal, non-commercial use (free):** You may use the PraisonAI Film engine free of charge for personal, non-commercial projects, including local full-HD export. Generated films carry a subtle transparent **`PraisonAI Film`** corner marker by default. See the bundled `LICENSE` file shipped inside both the wheel and source archive.
- **Commercial use (paid licence required):** Commercial use of the engine — including paid client commissions, studio/agency deliverables, brand campaigns, or sponsored videos — requires a separate paid commercial licence from PraisonAI (commercial projects may disable the default watermark with `watermark: false` in `film.yaml`).
- **Commercial inquiries & licensing contact:** Visit [https://praison.ai/](https://praison.ai/) (documentation: [https://docs.praison.ai/](https://docs.praison.ai/)) for commercial team licensing, monetised channels, client source handoff, subcontractors, or hosted rendering terms.
- **Third-party notices:** Bundled fonts (Nunito Sans, JetBrains Mono, Inter) are licensed under the SIL Open Font License 1.1; full licence texts and attributions ship in `fonts/README.md` and `fonts/OFL-*.txt` inside both distributions.
