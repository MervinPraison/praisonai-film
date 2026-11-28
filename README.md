# PraisonAI Film (`aifilm`)

**Turn a short plain-English YAML script into an animated MP4 video on your own computer — switch visual styles in one line and revise in seconds.**

[![Docs](https://img.shields.io/badge/Docs-film.praison.ai-blue)](https://film.praison.ai)
[![PyPI](https://img.shields.io/pypi/v/aifilm?label=PyPI%20aifilm)](https://pypi.org/project/aifilm/)
[![License](https://img.shields.io/badge/License-Personal%20Free%20%7C%20Commercial-green)](./LICENSE)

<img alt="First animated film rendered by PraisonAI Film" src="./docs/images/hero-first-film.jpg" width="880" />

No timeline editor. No cloud uploads. Edit one line — a title, a line of dialogue, a camera angle, or a visual style — and render a new MP4 offline.

---

## Step-by-Step Guide (5 Minutes)

> Works on **macOS** and **Ubuntu / Debian Linux** with Python 3.10+ *(Windows is currently unverified)*.

### Step 1 — Install `aifilm`

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install aifilm
```

### Step 2 — Install FFmpeg & Headless Chromium (One-Time)

- **macOS:**
  ```bash
  brew install ffmpeg
  python -m playwright install --only-shell chromium
  ```
- **Ubuntu / Debian Linux:**
  ```bash
  sudo apt update && sudo apt install -y ffmpeg libatomic1
  python -m playwright install --with-deps --only-shell chromium
  ```

Check that everything is ready:

```bash
aifilm doctor
```

### Step 3 — Create & Render Your First Film

```bash
aifilm new hello
aifilm render hello/film.yaml --out hello.mp4
```

Open **`hello.mp4`** — you now have your first animated video!

### Step 4 — Change One Line & Render a Revision

Open **`hello/film.yaml`** in any text editor, change `title: Hello from Film` to `title: Second take`, save, and run:

```bash
aifilm render hello/film.yaml --out revision.mp4
```

Want to try another look or export **Full-HD (1920×1080)**?

```bash
# Switch to Realistic 3D style in one command
aifilm render hello/film.yaml --style realistic --out realistic.mp4

# Export Full-HD 1920x1080 @ 24 fps with automatic quality checks
aifilm render hello/film.yaml --final --out hello-hd.mp4
```

---

## Every Feature at a Glance

| Feature | What You Can Do | Full Guide |
|---|---|---|
| **Plain YAML Scripts** | Write scenes like a checklist (`set`, `cast`, `action`, `cameras`, `edits`) with built-in VS Code autocomplete (`film.schema.json`). | [How film.yaml Works](docs/features/film-yaml.md) |
| **6 Built-in Visual Styles** | Switch between `studio_ink`, `realistic`, `clean_vector`, `storybook_watercolor`, `riso_print`, and `blueprint_ink` without changing your story. | [Visual Style Gallery](docs/styles-guide/index.md) |
| **7 Ready-Made Sets & 39 Props** | Pick `garden`, `park`, `street_corner`, `cafe`, `kitchen`, `living_room`, or `office` and customize 39 modular props. | [Sets & Props](docs/features/sets-and-props.md) |
| **11 Characters & 6 Body Kinds** | Ready-to-use people, pets, and robots (`human`, `dog`, `quad`, `cat`, `bird`, `robot`) with outfits, palettes, blinking, breathing, and moods. | [Cast & Actions](docs/features/cast-and-actions.md) |
| **26 Built-in Actions** | `walk`, `run`, `sit`, `wave`, `say` (auto speech bubbles & captions), `open`, `give`, `point`, and more — with automatic obstacle routing. | [Cast & Actions](docs/features/cast-and-actions.md) |
| **16 Cameras & Auto-Editing** | Let the automatic director cut your scene (`classic`, `cinematic`, `documentary`) or use 16 presets (`wide`, `medium`, `closeup`, `orbit`, `follow`, …) with smooth blends. | [Cameras & Editing](docs/features/cameras-and-editing.md) |
| **Landscape & Vertical Video** | Render widescreen **`16x9`** (1920×1080) or vertical Shorts/Reels **`9x16`** (1080×1920) with one line (`size: 9x16`). | [Cameras & Editing](docs/features/cameras-and-editing.md) |
| **Quality Gates (`--final`)** | Automatic G0–G3 checks verify syntax, collisions, framing, and faces — and protect existing MP4s from accidental overwrites. | [Quality Gates](docs/guides/quality-gates.md) |
| **Transparent Watermark** | Generated films include a subtle transparent **`PraisonAI Film`** corner watermark by default (commercial licences may set `watermark: false`). | [Quality Gates & Watermark](docs/guides/quality-gates.md) |
| **Custom Style Plugins** | Scaffold, inherit (`extends:`), validate, and install your own style packs (`aifilm style new --package`) without affecting existing styles. | [Custom Style Packs](docs/styles-guide/custom-styles.md) |
| **Python SDK** | Automate batch renders and style variations in 4 lines of Python (`new_project`, `render`). | [Python SDK](docs/guides/python-sdk.md) |
| **100% Offline & Portable** | Zero cloud accounts, zero telemetry. Zip or move any project folder anywhere and it renders identically. | [Studio Revisions](docs/guides/studio-revisions.md) |

---

## All 6 Built-In Visual Styles

Switch styles with `--style <name>` or `style: <name>` in `film.yaml`:

| `studio_ink` *(Default)* | `realistic` *(Sculpted 3D)* |
| :---: | :---: |
| <img alt="studio_ink style" src="./docs/images/style-studio-ink.jpg" width="420" /> | <img alt="realistic style" src="./docs/images/style-realistic.jpg" width="420" /> |
| **`clean_vector`** | **`storybook_watercolor`** |
| <img alt="clean_vector style" src="./docs/images/style-clean-vector.jpg" width="420" /> | <img alt="storybook_watercolor style" src="./docs/images/style-storybook-watercolor.jpg" width="420" /> |
| **`riso_print`** | **`blueprint_ink`** |
| <img alt="riso_print style" src="./docs/images/style-riso-print.jpg" width="420" /> | <img alt="blueprint_ink style" src="./docs/images/style-blueprint-ink.jpg" width="420" /> |

---

## Python Example

```python
from aifilm import new_project, render

film = new_project("greeting")
render(film, "greeting.mp4", style="realistic")
```

---

## Full Documentation

Browse the full step-by-step documentation site powered by **PraisonAIUI** at **[https://film.praison.ai](https://film.praison.ai)** (or explore the [`docs/`](./docs/) folder):

- **Get Started:** [Overview](docs/index.md) · [Step-by-Step Setup](docs/getting-started/install.md) · [First Film & Revision](docs/getting-started/first-film.md)
- **Core Features:** [How film.yaml Works](docs/features/film-yaml.md) · [Sets & Props](docs/features/sets-and-props.md) · [Cast & Actions](docs/features/cast-and-actions.md) · [Cameras & Editing](docs/features/cameras-and-editing.md)
- **Visual Styles:** [Style Gallery](docs/styles-guide/index.md) · [Custom Style Packs](docs/styles-guide/custom-styles.md)
- **Guides & Reference:** [CLI Reference](docs/guides/cli-reference.md) · [Python SDK](docs/guides/python-sdk.md) · [Quality Gates & Watermark](docs/guides/quality-gates.md) · [Studio Revisions](docs/guides/studio-revisions.md) · [Licensing](docs/reference/licensing.md) · [Troubleshooting](docs/reference/troubleshooting.md)

---

## Licensing

- **Personal, non-commercial use:** **Free**, including full-HD 1920×1080 local export with the default transparent **`PraisonAI Film`** corner watermark. See [LICENSE](./LICENSE).
- **Commercial use:** Requires a separate paid commercial licence from **[PraisonAI](https://praison.ai/)** (licensed commercial projects may disable the watermark with `watermark: false`).
- **Bundled fonts:** Nunito Sans, JetBrains Mono, and Inter are licensed under the SIL Open Font License 1.1 ([fonts/README.md](./fonts/README.md)).
