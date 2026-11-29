"""Step 6 tests: Style SDK CLI (`bin/film style list|new [--package]|validate|preview`)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from praisonai_motion.styles import load_pack  # noqa: E402


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "bin" / "film"), *args],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
    )


def _mini_film(tmp_path: Path) -> Path:
    p = tmp_path / "mini.yaml"
    p.write_text(
        "title: Style CLI Test\n"
        "set: kitchen\n"
        "cast:\n"
        "  ada: {from: ada, at: stove.front, facing: stove}\n"
        "action:\n"
        "  - {who: ada, do: say, text: 'Style SDK works!', at: 0.2, dur: 1.8}\n"
        "cameras:\n"
        "  wide: {preset: master}\n"
        "edits:\n"
        "  cut: [[0, wide]]\n"
    )
    return p


def test_style_cli_list_shows_all_builtin_styles():
    r = _run("style", "list", "--json")
    assert r.returncode == 0, r.stderr
    rows = json.loads(r.stdout)
    names = {row["name"] for row in rows}
    for expected in ("studio_ink", "clean_vector", "storybook_watercolor", "riso_print", "blueprint_ink", "realistic"):
        assert expected in names, names


def test_style_cli_new_validate_and_preview_local_pack(tmp_path):
    r_new = _run("style", "new", "my_custom", "--extends", "clean_vector", "--doc", "My custom test pack", "--out", str(tmp_path))
    assert r_new.returncode == 0, r_new.stdout + r_new.stderr
    pack_dir = tmp_path / "my_custom"
    pk = load_pack(pack_dir)
    assert pk.name == "my_custom" and pk.extends == "clean_vector"

    film = _mini_film(tmp_path)
    r_val = _run("style", "validate", str(pack_dir), "--film", str(film), "--json")
    assert r_val.returncode == 0, r_val.stdout + r_val.stderr
    rep = json.loads(r_val.stdout)
    assert rep["pack"] == "my_custom" and rep["gate"]["ok"] is True

    prev_dir = tmp_path / "previews"
    r_prev = _run("style", "preview", str(pack_dir), "--film", str(film), "--times", "0.5", "--out", str(prev_dir))
    assert r_prev.returncode == 0, r_prev.stdout + r_prev.stderr
    pngs = list(prev_dir.glob("*.png"))
    assert len(pngs) == 1 and pngs[0].stat().st_size > 1000


def test_style_cli_new_package_scaffolds_installable_entry_point_plugin(tmp_path):
    r = _run("style", "new", "studio_noir", "--package", "--doc", "Noir plugin", "--out", str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    pkg_root = tmp_path / "praisonai-motion-style-studio-noir"
    pyproject = (pkg_root / "pyproject.toml").read_text()
    assert '[project.entry-points."praisonai_motion.styles"]' in pyproject
    assert 'studio_noir = "pm_style_studio_noir:style_path"' in pyproject

    # Import generated __init__.py and confirm style_path() returns a valid StylePack directory
    spec = importlib.util.spec_from_file_location("pm_style_studio_noir", pkg_root / "pm_style_studio_noir" / "__init__.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pk = load_pack(mod.style_path(), source="entry_point")
    assert pk.name == "studio_noir" and pk.api_version == 1


def test_style_switcher_switches_all_six_styles_live_and_keeps_old_styles_isolated(tmp_path):
    """Build a single interactive switcher HTML with all 6 styles, switch live via window.__setStyle(),
    and prove zero page errors, distinct frames per style, and realistic kinds/ does not leak into studio_ink."""
    import importlib.machinery
    film = _mini_film(tmp_path)
    out_html = tmp_path / "switcher.html"
    r = _run("style", "switcher", str(film), "--t", "0.5", "--out", str(out_html))
    assert r.returncode == 0, r.stdout + r.stderr
    assert out_html.is_file()

    loader = importlib.machinery.SourceFileLoader("film_cli_sw_test", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_sw_test", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)

    styles = ["studio_ink", "clean_vector", "storybook_watercolor", "riso_print", "blueprint_ink", "realistic"]
    import film_chromium
    shots = {}
    with fm.Page(out_html.read_text(), (640, 360)) as pg:
        assert not pg.errors, pg.errors
        for name in styles:
            got = pg.pg.evaluate("s => window.__setStyle(s)", name)
            assert got == name
            assert not pg.errors, (name, pg.errors)
            shots[name] = film_chromium.screenshot(pg.pg)
        # Switch back to studio_ink and verify byte-identical restoration (zero style bleed!)
        assert pg.pg.evaluate("() => window.__setStyle('studio_ink')") == "studio_ink"
        restored = film_chromium.screenshot(pg.pg)
        assert restored == shots["studio_ink"], "switching back to studio_ink did not restore identical pixels!"
        assert pg.pg.evaluate("() => window.PM.draw._active === null") is True
    assert len(set(shots.values())) == len(styles), "all 6 live-switched styles must render distinct frames"


def test_style_switching_reuses_style_independent_autoedit_cache_key(tmp_path):
    """Switching --style on the same film must share the exact same style-independent autoedit cache key."""
    import importlib.machinery
    loader = importlib.machinery.SourceFileLoader("film_cli_ae_test", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_ae_test", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)

    film_path = _mini_film(tmp_path)
    keys = {}
    for st in ("studio_ink", "clean_vector", "realistic", "blueprint_ink"):
        f = fm.Film(film_path, style_override=st)
        sp, probs, _, _ = fm.check_film(f, measure=False)
        assert not probs, (st, probs)
        html = fm.page_html(f.name, fm.plugin_files(f.plugins), f.library, sp, True)
        keys[st] = fm._autoedit_source(html)
    assert len(set(keys.values())) == 1, "switching styles must produce an identical autoedit cache source"
