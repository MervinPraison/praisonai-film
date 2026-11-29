"""Step 5 tests: verify all 6 built-in showcase Style Packs discover cleanly, pass G0-G3 gates, and produce distinct visuals."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from praisonai_motion.styles import discover_styles  # noqa: E402

BUILTIN_STYLES = ["studio_ink", "clean_vector", "storybook_watercolor", "riso_print", "blueprint_ink", "realistic"]


def _load_film():
    loader = importlib.machinery.SourceFileLoader("film_cli_builtin_styles", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_builtin_styles", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


FM = _load_film()


def test_all_five_builtin_style_packs_are_discovered():
    found = discover_styles(repo_root=ROOT)
    for name in BUILTIN_STYLES:
        assert name in found, f"missing built-in style pack: {name}"
        assert found[name].api_version == 1
        assert found[name].doc


@pytest.mark.parametrize("style_name", BUILTIN_STYLES)
def test_builtin_style_passes_full_gate_on_tea_time(style_name):
    film_path = ROOT / "films" / "tea-time.yaml"
    rep = FM.gate.run(FM, film_path, edit="cut", stamp=False, out=lambda *a: None, style=style_name)
    assert rep["ok"], f"style '{style_name}' failed gate at {rep.get('stopped')}: {rep['tiers']}"


def test_five_builtin_styles_render_distinct_images_for_same_frame():
    film_path = ROOT / "films" / "tea-time.yaml"
    pngs = {}
    for name in BUILTIN_STYLES:
        film = FM.Film(film_path, style_override=name)
        spec, probs, _, _ = FM.check_film(film, measure=False)
        assert not probs, (name, probs)
        html = FM.page_html(name, FM.plugin_files(film.plugins), film.library, spec, True)
        with FM.Page(html, (480, 270)) as pg:
            assert not pg.errors, (name, pg.errors)
            pg.pg.evaluate("window.__seek('cut', 4.0)")
            import film_chromium
            pngs[name] = film_chromium.screenshot(pg.pg)
    # Every pair of the 5 styles must produce distinct rendered frames
    assert len(set(pngs.values())) == len(BUILTIN_STYLES), "two built-in styles rendered identical frames!"
