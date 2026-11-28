"""Step 2 tests: Style Pack loader, 4-tier discovery precedence, base64 font/CSS inlining, --style CLI, gate stamps."""
from __future__ import annotations

import base64
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from praisonai_motion.styles import (  # noqa: E402
    ENTRY_POINT_GROUP,
    StylePackError,
    discover_styles,
    inline_pack_assets,
    load_pack,
    pack_hash,
    resolve_style,
    resolve_style_chain,
)


def _load_mod(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


FM = _load_mod("film_cli_style_packs", ROOT / "bin" / "film")


def _make_pack(
    folder: Path,
    name: str,
    *,
    api_version: int = 1,
    extends: str | None = None,
    accent: str = "#1188cc",
    extra_yaml: str = "",
    with_font: bool = False,
    with_palette: bool = False,
    with_part: bool = False,
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    ext_line = f"extends: {extends}\n" if extends else ""
    (folder / "style.yaml").write_text(
        f"name: {name}\n"
        f"api_version: {api_version}\n"
        f"version: 0.1.0\n"
        f"doc: Test pack {name}\n"
        f"{ext_line}"
        f"{extra_yaml}"
    )
    (folder / "style.js").write_text(
        f"""
PM.define('style', {name!r}, {{
  doc: 'Pack {name}',
  api_version: 1,
  {f"extends: {extends!r}," if extends else ""}
  params: {{ accent: {accent!r} }},
  material: {{ shade(n, m, inner, sctx){{ return sctx.params.accent; }} }},
  surface: {{ filterId: null }},
}});
"""
    )
    (folder / "style.css").write_text(f"/* pack:{name} */ body {{ background: #f4f8fc; }}\n")
    if with_font:
        (folder / "fonts").mkdir(exist_ok=True)
        (folder / "fonts" / "DemoPackFont.woff2").write_bytes(b"wOF2FAKEFONTBYTES1234567890")
    if with_palette:
        (folder / "palettes").mkdir(exist_ok=True)
        (folder / "palettes" / f"{name}_pal.yaml").write_text("colors:\n  hero: '#2244aa'\n")
    if with_part:
        (folder / "parts" / "extra").mkdir(parents=True, exist_ok=True)
        (folder / "parts" / "extra" / "pack_badge.js").write_text(
            "/* pack part */ PM.define('part', 'pack_badge_demo', { slot: 'extra', doc: 'demo', draw(){ return shape([[0,0,0],[1,0,0],[1,1,0]], '#ff0000', 1); } });\n"
        )
    return folder


def _mini_film(tmp_path: Path, style_line: str = "") -> Path:
    p = tmp_path / "story.yaml"
    p.write_text(
        "title: Pack Story\n"
        f"{style_line}"
        "set: kitchen\n"
        "cast:\n"
        "  ada: {from: ada, at: stove.front, facing: stove}\n"
        "action:\n"
        "  - {who: ada, do: say, text: 'Hello!', at: 0.3, dur: 1.5}\n"
        "cameras:\n"
        "  wide: {preset: master}\n"
        "edits:\n"
        "  cut: [[0, wide]]\n"
    )
    return p


def test_four_tier_discovery_and_precedence(tmp_path, monkeypatch):
    fake_repo = tmp_path / "repo"
    builtin_dir = _make_pack(fake_repo / "styles" / "shared", "shared", accent="#111111")
    ep_dir = _make_pack(tmp_path / "ep_pkg" / "shared", "shared", accent="#222222")
    ep_only_dir = _make_pack(tmp_path / "ep_pkg" / "thirdparty", "thirdparty", accent="#333333")
    user_dir = _make_pack(tmp_path / "user_styles" / "shared", "shared", accent="#444444")
    local_dir = _make_pack(tmp_path / "local_project" / "my_local", "shared", accent="#555555")

    fake_eps = [
        SimpleNamespace(name="shared", load=lambda d=ep_dir: (lambda: d)),
        SimpleNamespace(name="thirdparty", load=lambda d=ep_only_dir: d),
    ]
    monkeypatch.setattr("importlib.metadata.entry_points", lambda group=None: fake_eps if group == ENTRY_POINT_GROUP else [])

    # Tier 4 vs Tier 3: entry_point beats builtin when no user dir is set
    monkeypatch.delenv("PRAISONAI_MOTION_STYLES", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "empty_home")
    found = discover_styles(repo_root=fake_repo)
    assert found["shared"].source == "entry_point"
    assert found["shared"].root == ep_dir.resolve()
    assert found["thirdparty"].source == "entry_point"

    # Tier 2: $PRAISONAI_MOTION_STYLES beats entry_point and builtin
    monkeypatch.setenv("PRAISONAI_MOTION_STYLES", str(tmp_path / "user_styles"))
    found2 = discover_styles(repo_root=fake_repo)
    assert found2["shared"].source == "user"
    assert found2["shared"].root == user_dir.resolve()

    # Tier 1: explicit local path beats everything
    local_pk = resolve_style("./my_local", base_dir=tmp_path / "local_project", repo_root=fake_repo)
    assert local_pk is not None and local_pk.source == "local" and local_pk.root == local_dir.resolve()

    # Builtin alone when no entry_point / user override
    monkeypatch.setattr("importlib.metadata.entry_points", lambda group=None: [])
    monkeypatch.delenv("PRAISONAI_MOTION_STYLES", raising=False)
    found3 = discover_styles(repo_root=fake_repo)
    assert found3["shared"].source == "builtin" and found3["shared"].root == builtin_dir.resolve()


def test_manifest_validation_and_inheritance_chain(tmp_path):
    # Unsupported api_version
    bad_v = _make_pack(tmp_path / "bad_v", "bad_v", api_version=2)
    with pytest.raises(StylePackError, match="unsupported api_version"):
        load_pack(bad_v)

    # Path traversal outside pack root
    bad_path = _make_pack(tmp_path / "bad_path", "bad_path", extra_yaml="entry: ../escape.js\n")
    with pytest.raises(StylePackError, match="escapes style pack folder"):
        load_pack(bad_path)

    # Missing explicit path
    with pytest.raises(StylePackError, match="style path not found"):
        resolve_style("./does_not_exist", base_dir=tmp_path)

    # Inheritance chain parent -> child (parent loads first)
    _make_pack(tmp_path / "parent_pk", "parent_pk", accent="#123456")
    _make_pack(tmp_path / "child_pk", "child_pk", extends="parent_pk", accent="#654321")
    chain = resolve_style_chain(str(tmp_path / "child_pk"), base_dir=tmp_path)
    assert [p.name for p in chain] == ["parent_pk", "child_pk"]

    # Inheritance cycle across packs
    _make_pack(tmp_path / "loop_a", "loop_a", extends="loop_b")
    _make_pack(tmp_path / "loop_b", "loop_b", extends="loop_a")
    with pytest.raises(StylePackError, match="inheritance cycle"):
        resolve_style_chain(str(tmp_path / "loop_a"), base_dir=tmp_path)


def test_self_contained_html_inlining_fonts_css_palettes_and_parts(tmp_path):
    pack_dir = _make_pack(
        tmp_path / "full_pack",
        "full_pack",
        accent="#228866",
        with_font=True,
        with_palette=True,
        with_part=True,
    )
    film_path = _mini_film(tmp_path, f"style: {pack_dir}\n")
    film = FM.Film(film_path)
    spec, probs, _, _ = FM.check_film(film, measure=False)
    assert not probs, probs
    assert spec["style"] == "full_pack"
    assert "full_pack_pal" in film.library["palettes"]

    html = FM.page_html("pack-test", FM.plugin_files(film.plugins), film.library, spec, True)
    expected_b64 = base64.b64encode(b"wOF2FAKEFONTBYTES1234567890").decode("ascii")
    assert f"data:font/woff2;base64,{expected_b64}" in html, "woff2 font was not base64-inlined into HTML"
    assert 'id="pm-pack-css"' in html and "/* pack:full_pack */" in html
    assert "_style_pack_css" not in html.split("window.__LIBRARY")[1]
    # Pack's parts/*.js MUST be wrapped in PM.draw IIFE; pack's style.js must NOT be wrapped
    assert "/* pack part */" in html
    part_idx = html.index("/* pack part */")
    assert "(function({shape," in html[max(0, part_idx - 250):part_idx]

    with FM.Page(html, (480, 270)) as pg:
        assert not pg.errors, pg.errors
        pg.pg.evaluate("window.__seek('cut', 0.8)")
        res = pg.pg.evaluate(
            """() => ({
              active: PM.draw._active && PM.draw._active.name,
              hasAccent: document.querySelector('#fig').innerHTML.includes('#228866'),
              hasPart: PM.list('part').includes('pack_badge_demo'),
              hasPackCss: !!document.getElementById('pm-pack-css'),
            })"""
        )
        assert res["active"] == "full_pack"
        assert res["hasAccent"]
        assert res["hasPart"]
        assert res["hasPackCss"]


def test_cli_style_override_and_gate_stamp_invalidation(tmp_path):
    pack_a = _make_pack(tmp_path / "pack_a", "pack_a", accent="#aa3344", with_font=True)
    pack_b = _make_pack(tmp_path / "pack_b", "pack_b", accent="#44aa33")
    film_path = _mini_film(tmp_path)

    # Gate stamp key differs by --style override
    k_none, _, _ = FM.gate.stamp_key(FM, film_path, style_override=None)
    k_a1, _, _ = FM.gate.stamp_key(FM, film_path, style_override=str(pack_a))
    k_b, _, _ = FM.gate.stamp_key(FM, film_path, style_override=str(pack_b))
    assert len({k_none, k_a1, k_b}) == 3

    # Editing an external style pack's CSS or font invalidates the gate stamp key
    (pack_a / "style.css").write_text("/* mutated */ body { background: #101010; }\n")
    k_a2, _, _ = FM.gate.stamp_key(FM, film_path, style_override=str(pack_a))
    assert k_a2 != k_a1, "modifying a CSS file inside an external style pack did not invalidate the gate stamp"

    # CLI check with --style works end-to-end
    ok = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "film"), "check", str(film_path), "--style", str(pack_a)],
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr

    bad = subprocess.run(
        [sys.executable, str(ROOT / "bin" / "film"), "check", str(film_path), "--style", str(tmp_path / "nope")],
        capture_output=True,
        text=True,
    )
    assert bad.returncode != 0
