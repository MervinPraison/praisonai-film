"""Step 4 tests: optional deterministic 2D canvas post-stage (`frame.canvas`), async `__seekReady`, probe bypass."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import io
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def _load_film():
    loader = importlib.machinery.SourceFileLoader("film_cli_style_canvas", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_style_canvas", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


FM = _load_film()


def _film(tmp_path: Path, name: str, style_name: str | None, plug: Path | None) -> Path:
    plug_line = f"plugins: [{str(plug)!r}]\n" if plug else ""
    style_line = f"style: {style_name}\n" if style_name else ""
    p = tmp_path / f"{name}.yaml"
    p.write_text(
        f"title: {name}\n"
        f"{plug_line}"
        f"{style_line}"
        "set: {ground: grass, bounds: [0, 0, 100, 100]}\n"
        "cast:\n"
        "  ada: {from: ada, at: [50, 50]}\n"
        "action:\n"
        "  - {who: ada, do: say, text: 'Canvas post-stage!', at: 0.2, dur: 1.5}\n"
        "cameras:\n"
        "  shot1: {preset: closeup, who: ada, distance: 35}\n"
        "edits:\n"
        "  cut: [[0, shot1, {exact: true}]]\n"
    )
    return p


def test_sync_and_async_canvas_post_stage_are_deterministic_and_awaited(tmp_path):
    plug = tmp_path / "canvas_styles.js"
    plug.write_text(
        r"""
PM.define('style', 'sync_canvas', {
  api_version: 1,
  surface: { filterId: null },
  frame: {
    canvas(ctx, canvas, st, params, h){
      const rand = h.rng(17);
      ctx.fillStyle = 'rgba(20, 180, 120, 0.95)';
      ctx.fillRect(0, 0, 40, 40);
      ctx.fillStyle = `rgb(${Math.floor(rand()*200)}, 40, 200)`;
      ctx.fillRect(40, 0, 20, 20);
    },
  },
});
PM.define('style', 'async_canvas', {
  api_version: 1,
  surface: { filterId: null },
  frame: {
    canvasMode: 'replace',
    async canvas(ctx, canvas, st, params, h){
      const img = await h.rasterizeSvg();
      if (img) ctx.drawImage(img, 0, 0, h.VW, h.VH);
      await new Promise(r => setTimeout(r, 25));
      ctx.fillStyle = 'rgb(240, 120, 10)';
      ctx.fillRect(0, 0, 50, 50);
    },
  },
});
"""
    )
    checks = FM.gate.load_checks(FM)

    # 1. Sync canvas: draws expected corner pixel, passes style_contract (determinism)
    p_sync = _film(tmp_path, "sync_c", "sync_canvas", plug)
    ctx1 = FM.gate.Ctx(FM, p_sync, "cut")
    try:
        assert checks["style_contract"].run(ctx1) == []
        im = ctx1.still(0.5)
        r, g, b = im.getpixel((10, 10))
        assert g > 150 and r < 80, f"expected sync canvas green corner pixel, got {(r, g, b)}"
    finally:
        ctx1.close()

    # 2. Async canvas: film_chromium.screenshot awaits window.__seekReady so the delayed orange rect is captured
    p_async = _film(tmp_path, "async_c", "async_canvas", plug)
    ctx2 = FM.gate.Ctx(FM, p_async, "cut")
    try:
        assert checks["style_contract"].run(ctx2) == []
        im2 = ctx2.still(0.5)
        r, g, b = im2.getpixel((10, 10))
        assert r > 220 and 100 < g < 150 and b < 30, f"expected awaited async canvas orange pixel, got {(r, g, b)}"
    finally:
        ctx2.close()


def test_canvas_post_stage_bypasses_probes_and_idbuf_and_absent_on_default(tmp_path):
    plug = tmp_path / "opaque_canvas.js"
    plug.write_text(
        r"""
PM.define('style', 'opaque_canvas', {
  api_version: 1,
  surface: { filterId: null },
  frame: {
    svg(s){ return s.replace(/<rect[^>]*fill="url\(#pm-sky\)"[^>]*\/>/g, ''); },
    canvas(ctx, canvas, st, params, h){
      ctx.fillStyle = '#001133';
      ctx.fillRect(0, 0, h.VW, h.VH);
    },
  },
});
"""
    )
    # Default film: never creates #pm-canvas
    p_def = _film(tmp_path, "def_c", None, None)
    f_def = FM.Film(p_def)
    s_def, probs_def, _, _ = FM.check_film(f_def, measure=False)
    assert not probs_def
    with FM.Page(FM.page_html("def", FM.plugin_files(f_def.plugins), f_def.library, s_def, True), (480, 270)) as pg:
        pg.pg.evaluate("window.__seek('cut', 0.5)")
        assert pg.pg.evaluate("document.getElementById('pm-canvas') === null")

    # Styled film with opaque full-screen canvas: must hide #pm-canvas during __PAPER_PROBE and __IDBUF
    p_op = _film(tmp_path, "op_c", "opaque_canvas", plug)
    p_op.write_text(p_op.read_text().replace("distance: 35", "distance: 350, pitch: 55"))
    ctx = FM.gate.Ctx(FM, p_op, "cut")
    try:
        pg = ctx.page()
        pg.evaluate("() => { window.__WORLD_OFF = true; }")
        checks = FM.gate.load_checks(FM)
        # During normal frame, corner is canvas's dark #001133
        im_norm = ctx.still(0.5)
        assert im_norm.getpixel((5, 5))[2] > 30 and im_norm.getpixel((5, 5))[0] < 20
        # During paper_at_frame_edge (__PAPER_PROBE), canvas MUST hide so magenta edge is caught
        probs = checks["paper_at_frame_edge"].run(ctx)
        assert probs and any("blank paper" in m for m in probs), probs
        # During __IDBUF, canvas MUST hide
        pg.evaluate("() => { window.__IDBUF = { mode: 'full' }; window.__seek('cut', 0.5); }")
        assert pg.evaluate("getComputedStyle(document.getElementById('pm-canvas')).display === 'none'")
    finally:
        ctx.close()
