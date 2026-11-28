"""Step 3 tests: style-aware G2/G3 quality gate, __PAPER_PROBE bypass, __STYLE_GATE tolerances, style_contract check."""
from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_film():
    loader = importlib.machinery.SourceFileLoader("film_cli_style_gate", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_style_gate", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


FM = _load_film()


def _mini_film(tmp_path: Path, name: str, extra: str, plugins: list[Path], cam_dist: int = 38) -> Path:
    plug_line = "plugins: [" + ", ".join(repr(str(p)) for p in plugins) + "]\n" if plugins else ""
    p = tmp_path / f"{name}.yaml"
    p.write_text(
        f"title: {name}\n"
        f"{plug_line}"
        f"{extra}"
        "set: kitchen\n"
        "cast:\n"
        "  ada: {from: ada, at: stove.front, facing: stove}\n"
        "action:\n"
        "  - {who: ada, do: say, text: 'Testing the style gate!', at: 0.2, dur: 2.0}\n"
        "cameras:\n"
        f"  shot1: {{preset: closeup, who: ada, distance: {cam_dist}}}\n"
        "edits:\n"
        "  cut: [[0, shot1, {exact: true}]]\n"
    )
    return p


def test_paper_probe_catches_exposed_edge_under_custom_background(tmp_path):
    """A style with a dark CSS background and SVG surface.background must STILL yield to #ff00ff during __PAPER_PROBE
    so paper_at_frame_edge catches an over-zoomed-out shot that leaves blank paper at the frame edges."""
    plug = tmp_path / "dark_bg.js"
    plug.write_text(
        r"""
PM.define('style', 'dark_bg_style', {
  api_version: 1,
  surface: {
    filterId: null,
    css: 'html, body, .stage, #fig { background: #0c2340; }',
    background: '<rect x="-5000" y="-5000" width="10000" height="10000" fill="#0c2340"/>',
  },
  frame: {
    svg(s){ return s.replace(/<rect[^>]*fill="url\(#pm-sky\)"[^>]*\/>/g, ''); },
  },
});
"""
    )
    # Zoomed-out high-pitch master over a small set with world off exposes blank paper at all 4 edges
    film_path = tmp_path / "edge_exposed.yaml"
    film_path.write_text(
        "title: edge_exposed\n"
        f"plugins: [{str(plug)!r}]\n"
        "style: dark_bg_style\n"
        "set: {ground: grass, bounds: [0, 0, 100, 100]}\n"
        "cast:\n"
        "  ada: {from: ada, at: [50, 50]}\n"
        "action:\n"
        "  - {who: ada, do: say, text: 'Wide!', at: 0.2, dur: 1.5}\n"
        "cameras:\n"
        "  far: {preset: master, distance: 350, pitch: 55}\n"
        "edits:\n"
        "  cut: [[0, far, {exact: true}]]\n"
    )
    ctx = FM.gate.Ctx(FM, film_path, "cut")
    try:
        ctx.page().evaluate("() => { window.__WORLD_OFF = true; }")
        checks = FM.gate.load_checks(FM)
        probs = checks["paper_at_frame_edge"].run(ctx)
        assert probs and any("blank paper" in m for m in probs), probs
    finally:
        ctx.close()


def test_style_gate_tolerances_and_hard_floors(tmp_path):
    """Monochrome styles can opt out of skin_warmth and bubble_tail via `gate:`, while face_contrast enforces >= 1.08."""
    plug = tmp_path / "mono_styles.js"
    plug.write_text(
        """
PM.define('style', 'mono_skip', {
  api_version: 1,
  material: {
    shade(n, m){
      const k = dot(n, L);
      return k > 0.3 ? '#8fc1e3' : k > -0.1 ? '#31708e' : '#183a52';
    },
  },
  surface: { filterId: null, ink: '#0b1e2d', css: 'body { background: #0d2b45; }' },
  chrome: {
    bubble(l, g){ return `<div class="pm-b" data-who="${l.who}" style="left:${g.bx}px;top:${g.by}px">${l.text}</div>`; },
  },
  gate: { skin_warmth: 'skip', bubble_tail: 'none', face_contrast_min: 1.09 },
});
PM.define('style', 'mono_strict', {
  api_version: 1,
  extends: 'mono_skip',
  gate: { skin_warmth: 'default', bubble_tail: 'none' },
});
PM.define('style', 'flat_washout', {
  api_version: 1,
  material: { shade(){ return '#cccccc'; } },
  surface: { filterId: null, ink: '#c9c9c9' },
  frame: {
    svg(s){ return s + '<rect x="-5000" y="-5000" width="10000" height="10000" fill="#cccccc" opacity="0.98"/>'; },
  },
  gate: { skin_warmth: 'skip', bubble_tail: 'none', face_contrast_min: 1.0 },
});
"""
    )
    # 1. mono_skip passes skin_warmth + bubble_tail + style_contract
    p_ok = _mini_film(tmp_path, "mono_ok", "style: mono_skip\n", [plug], cam_dist=20)
    ctx_ok = FM.gate.Ctx(FM, p_ok, "cut")
    try:
        checks = FM.gate.load_checks(FM)
        assert checks["skin_warmth"].run(ctx_ok) == []
        assert checks["bubble_tail"].run(ctx_ok) == []
        assert checks["style_contract"].run(ctx_ok) == []
    finally:
        ctx_ok.close()

    # 2. mono_strict (without skin_warmth: skip) FAILS skin_warmth because skin is blue
    p_strict = _mini_film(tmp_path, "mono_strict", "style: mono_strict\n", [plug], cam_dist=20)
    ctx_s = FM.gate.Ctx(FM, p_strict, "cut")
    try:
        checks = FM.gate.load_checks(FM)
        sw = checks["skin_warmth"].run(ctx_s)
        assert sw, "blue monochrome skin should fail skin_warmth when gate.skin_warmth is default"
    finally:
        ctx_s.close()

    # 3. flat_washout requests face_contrast_min: 1.0, but hard floor 1.08 still catches flat washed-out faces
    p_wash = _mini_film(tmp_path, "washout", "style: flat_washout\n", [plug], cam_dist=18)
    ctx_w = FM.gate.Ctx(FM, p_wash, "cut")
    try:
        checks = FM.gate.load_checks(FM)
        fc = checks["face_contrast"].run(ctx_w)
        assert fc, "washed-out flat face must fail face_contrast even when style asks for face_contrast_min: 1.0"
        assert "1.08" in fc[0], fc
    finally:
        ctx_w.close()


def test_style_contract_catches_nondeterminism_and_nan(tmp_path):
    plug = tmp_path / "broken_styles.js"
    plug.write_text(
        """
let _counter = 0;
PM.define('style', 'nondet_style', {
  api_version: 1,
  surface: { filterId: null },
  frame: {
    svg(s){
      _counter++;
      const col = ['#ff0000', '#00ff00', '#0000ff'][_counter % 3];
      return s + `<rect x="-5000" y="-5000" width="10000" height="10000" fill="${col}" opacity="0.3"/>`;
    },
  },
});
PM.define('style', 'nan_style', {
  api_version: 1,
  surface: { filterId: null },
  frame: {
    svg(s){ return s + '<circle cx="NaN" cy="10" r="5" fill="#000"/>'; },
  },
});
"""
    )
    checks = FM.gate.load_checks(FM)

    # Non-deterministic style -> caught
    p_nd = _mini_film(tmp_path, "nondet", "style: nondet_style\n", [plug], cam_dist=25)
    ctx_nd = FM.gate.Ctx(FM, p_nd, "cut")
    try:
        probs = checks["style_contract"].run(ctx_nd)
        assert any("non-deterministic" in m for m in probs), probs
    finally:
        ctx_nd.close()

    # NaN SVG attribute -> caught
    p_nan = _mini_film(tmp_path, "nan", "style: nan_style\n", [plug], cam_dist=25)
    ctx_nan = FM.gate.Ctx(FM, p_nan, "cut")
    try:
        probs = checks["style_contract"].run(ctx_nan)
        assert any("invalid SVG attribute" in m for m in probs), probs
    finally:
        ctx_nan.close()


def test_bubble_tail_9x16_portrait(tmp_path):
    """9x16 vertical films (1080x1920) scale speech-bubble tail width/length by the short edge (1080),
    not innerHeight (1920), so a normal portrait bubble passes bubble_tail cleanly."""
    p = _mini_film(tmp_path, "portrait_bubble", "size: 9x16\n", [], cam_dist=34)
    ctx = FM.gate.Ctx(FM, p, "cut")
    try:
        checks = FM.gate.load_checks(FM)
        assert checks["bubble_tail"].run(ctx) == []
    finally:
        ctx.close()
