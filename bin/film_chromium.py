"""How every Chromium that draws a frame is started, and what it waits for: one place for bin/film, bin/render, the
tools and the tests, so a frame is drawn the same way everywhere.

Measured on macOS and two Linux workers (tools/pixel_check.py, docs/gaps.md "Same pixels on Mac and
Linux"): with the bundled fonts (src/fonts.js) the drawing and its layout are identical, but the pixels are not: macOS
rasterises glyphs with CoreText and Linux with FreeType, and the hand-drawn SVG filters land a few levels apart.
--font-render-hinting=none brings Linux glyphs closest to the Mac's (largest glyph difference 220 -> 65 of 255); the
switch exists only on Linux (the Mac's headless shell refuses it)."""
from __future__ import annotations

import os, sys

CHROMIUM_ARGS = [
    "--disable-partial-raster",          # a frame never keeps pixels from the one before (measured: 120 px drifted without it)
    "--force-device-scale-factor=1",     # one CSS pixel is one device pixel on every machine
] + (["--font-render-hinting=none"] if sys.platform.startswith("linux") else [])

# Before the first frame: the bundled fonts loaded (text measured or drawn with a fallback font differs per machine).
FONTS_READY_JS = ("() => (window.__fontsReady || Promise.resolve(0)).then(() => document.fonts.ready)"
                  ".then(() => document.fonts.size)")
# After FONTS_READY_JS: the bundled faces that did NOT load (empty: all did). A Linux render host draws text as final
# (render/base.py Host.final_text) only because every glyph comes from these faces; one that failed to load would fall
# back to the machine's own font, so bin/render refuses to draw then.
FONTS_FAILED_JS = "() => (window.__fontFaces || []).filter(f => f.status !== 'loaded').map(f => f.family + ':' + f.status)"


PAGE_TIMEOUT_MS = 120000   # a page's default timeout (load, screenshots): park-day took over 30 s to open under load


def page_timeout_ms() -> float:
    """The default timeout of every film page, in ms: FILM_PAGE_TIMEOUT_MS when set, else 120 s (the 30 s default timed
    park-day out on a loaded host; run fix7-parkday-gate needed 240 s on a Linux worker under load)."""
    v = os.environ.get("FILM_PAGE_TIMEOUT_MS", "").strip()
    return float(v) if v else float(PAGE_TIMEOUT_MS)


def screenshot(pg, tries: int = 3, timeout=None, **kwargs):
    """One screenshot, tried again when the browser times out (a busy machine: docs/gaps.md R10, R11).
    Awaits `window.__seekReady` first when an async canvas post-stage is pending."""
    tries = max(1, int(tries))
    kw = dict(kwargs)
    if timeout is not None:
        kw["timeout"] = timeout
    for k in range(tries):
        try:
            if hasattr(pg, "evaluate"):
                pg.evaluate("() => window.__seekReady || null")
            return pg.screenshot(**kw)
        except Exception as e:          # playwright's TimeoutError; anything else is raised at once
            if "Timeout" not in type(e).__name__ or k == tries - 1:
                raise
            where = kw.get("path") or "page"
            print(f"screenshot timed out ({where}), trying again", file=sys.stderr)


def capture_frames(page, clip, fps, start, end, directory):
    """Seek once per frame and use the same screenshot policy for previews and final cuts."""
    from pathlib import Path
    for index in range(start, end):
        page.evaluate("([name, time]) => window.__seek(name, time)", [clip, index / fps])
        screenshot(page, path=str(Path(directory) / f"f{index - start:05d}.png"), timeout=90000)
