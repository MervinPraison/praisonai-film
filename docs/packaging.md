# Working on the creator package

| Change | Source of truth |
|---|---|
| Commands, Python SDK and portable starter | `packages/pypi/aifilm/src/aifilm/`. The CLI delegates to project creation and rendering functions. A short-lived worker isolates existing plugin imports and Chromium from the caller's Python process. |
| Authoring, validation and drawing | `bin/film` compiles the film. The public renderer encodes from the already validated browser page. The legacy CLI and creator worker share frame capture in `bin/film_chromium.py`, the quality gates and the x264 encoder. |
| Built-in art and extensions | `src/load.yaml`, `library/`, `styles/`, `schema/`, `fonts/` and the existing `praisonai_motion.styles` discovery protocol. See [style authoring](styles.md). |
| Release contents | `packages/pypi/aifilm/hatch_build.py` stages runtime resources from their original sources. A source archive can rebuild without the checkout. The public distribution owns only the `aifilm` namespace. The root manifest continues to own the legacy `praisonai_motion` package and commands. |

Build wheel and source archive with `python -m build packages/pypi/aifilm --outdir dist` from the repository root. Install the wheel outside the checkout and run `python tests/installed/smoke.py` with that environment's interpreter. The smoke test checks real frames, a moved project, a third-party pack, revision, output preservation and the full-size gated render. The release workflow exercises the same artifacts on macOS and Ubuntu. Run the checkout's engine tests separately when changing its behaviour.

Stage external runtime files deliberately. Keep distributed host definitions, client work, development caches, Git history and private production footage outside the release. Check the final wheel and sdist with `python tests/installed/audit.py dist`. Publish the exact reviewed files only after approving their hashes and licences. npm remains a reserved namespace.

## Direct release candidate `0.1.0`, 28 November 2026

The following hashes identify the clean `0.1.0` release artifacts (including all 6 built-in styles, sculpted realistic renderers for all 6 cast kinds `human`, `dog`, `quad`, `cat`, `bird`, `robot`, the live style switcher, and the default transparent `PraisonAI Film` corner watermark). A second clean build produced the exact same bytes.

| Artifact | Size | SHA-256 |
|---|---:|---|
| `aifilm-0.1.0-py3-none-any.whl` | 968,967 bytes | `047d6dd2b4cba87ea354b18cf219d3fd1d979bfd248f52b2ae21925485ee4e8d` |
| `aifilm-0.1.0.tar.gz` | 791,792 bytes | `2f62cd8c9155aaeb93b761e0ee8ddbf15d603b928c39ac37cb24948453befd75` |

Both archives use Core Metadata 2.5 (Hatchling `>=1.27`), ship `LICENSE` and the SIL OFL font notices (`fonts/README.md`, `OFL-Inter.txt`, `OFL-JetBrainsMono.txt`, `OFL-NunitoSans.txt`), pass `python -m twine check --strict` with Twine `>=7` (`7.0.0`), and pass `tests/installed/audit.py`. Both the wheel and sdist were verified in separate fresh virtual environments outside the checkout (`aifilm --version` = `0.1.0`, `aifilm.__version__` = `0.1.0`, `aifilm doctor`, `aifilm new hello`, starter and revised MP4 renders, and `tests/installed/smoke.py`). Commercial licensing summary: [commercial-licensing.md](commercial-licensing.md) and [examples/studio-revision-demo/README.md](../examples/studio-revision-demo/README.md).

Windows support is currently unverified. Hosted Ubuntu and macOS verification runs via `.github/workflows/publish-reserved-packages.yml` on the private release PR.

The arm64 macOS tests use Python 3.13.7 and the wheel. The isolated Ubuntu 24.04 arm64 test uses Python 3.12.3 and rebuilds the source archive. The browser, FFmpeg and virtual environment are installed before timing the first film. The protected-output tests cover malformed YAML, an unknown edit, concurrent renders, interruption and successful retry. The external style test installs a separately built package, validates its manifest and checks for changed decoded pixels. A legacy checkout and creator render using the same Chromium produced the same 48 decoded frames for the starter.

The public package can coexist with the root `praisonai-motion` distribution. Upgrading the public 0.0.1 placeholder retained the legacy CLI. Uninstalling the creator package left the legacy flow import and its CLI functional. The existing auto-video CLI drew a still from the migrated Mira’s Letter scene. Windows and the hosted CI jobs have not been verified in this local release.

The Film licence is also standard wheel metadata under `.dist-info/licenses/`. The artifact audit compares runtime contents, checks the included notices and tests for selected credential patterns, private filesystem paths, consumer contacts and known operator aliases. The Git repository and production assets are outside the archives.
