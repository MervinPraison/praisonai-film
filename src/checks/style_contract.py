"""check: style_contract (G3). Verifies the active custom visual style obeys the engine's rendering contract:
  1. Zero JS runtime page errors.
  2. Zero NaN / Infinity / undefined numeric attributes in the rendered SVG.
  3. Determinism: seeking a keyframe twice (with another time in between) produces byte-identical PNG pixels.
  4. Non-blank output: the drawn frame contains real visual variance (never wiped to a single flat color).
Runs only when a non-default visual style is active (`PM.draw._active !== null`)."""
NAME = "style_contract"
KIND = "check"
TIER = "G3"
DOC = "active visual style is deterministic, error-free, NaN-free, and non-blank"


def run(ctx):
    import io
    import re
    from PIL import Image
    import film_chromium

    pg = ctx.page()
    active = pg.evaluate("() => (window.PM && PM.draw && PM.draw._active) ? PM.draw._active.name : null")
    if not active:
        return []

    out = []
    # 1. Zero JS page errors collected by Page
    page_obj = ctx._pages.get("quarter")
    if page_obj and page_obj.errors:
        out.append(f"style '{active}': JS page error: {page_obj.errors[0]}")

    kfs = ctx.keyframes()
    if not kfs:
        return out

    bad_attr = re.compile(r'(?:d|cx|cy|x|y|width|height|transform|viewBox|stroke-width|opacity)="[^"]*(?:\bNaN\b|\bInfinity\b|\bundefined\b)[^"]*"')
    t0 = kfs[0]
    t1 = kfs[-1] if len(kfs) > 1 else round(t0 + 0.5, 2)

    # Seek t0 (pass 1), check NaN/blank, capture PNG 1
    ctx.seek(t0)
    svg0 = pg.evaluate("() => document.getElementById('fig')?.innerHTML || ''")
    m = bad_attr.search(svg0)
    if m:
        out.append(f"style '{active}' at {t0:.1f} s: invalid SVG attribute ({m.group(0)[:60]})")
    png1 = film_chromium.screenshot(pg)

    im = Image.open(io.BytesIO(png1)).convert("RGB")
    extrema = im.getextrema()
    if all(lo == hi for lo, hi in extrema):
        out.append(f"style '{active}' at {t0:.1f} s: rendered frame is completely flat/blank ({[lo for lo, _ in extrema]})")

    # Seek t1, then seek back to t0 (pass 2) -> must be byte-identical
    ctx.seek(t1)
    ctx.seek(t0)
    png2 = film_chromium.screenshot(pg)
    if png1 != png2:
        out.append(f"style '{active}' at {t0:.1f} s: non-deterministic output (seeking {t0:.1f} s twice gave different pixels)")

    if page_obj and page_obj.errors and not any("JS page error" in e for e in out):
        out.append(f"style '{active}': JS page error: {page_obj.errors[0]}")
    return out
