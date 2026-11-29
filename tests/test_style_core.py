"""Step 1 tests for the modular Visual Style runtime (src/draw.js, src/style.js, PM.draw IIFE dispatch)."""
from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_film():
    loader = importlib.machinery.SourceFileLoader("film_cli_style_core", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_style_core", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


FM = _load_film()


def _base_film(tmp_path: Path, extra_yaml: str = "", plugins: list[Path] | None = None) -> Path:
    plug_line = ""
    if plugins:
        plug_line = "plugins: [" + ", ".join(repr(str(p)) for p in plugins) + "]\n"
    p = tmp_path / "mini.yaml"
    p.write_text(
        "title: Style Test\n"
        f"{plug_line}"
        f"{extra_yaml}"
        "set: kitchen\n"
        "cast:\n"
        "  ada: {from: ada, at: stove.front, facing: stove}\n"
        "action:\n"
        "  - {who: ada, do: set, what: stove.power, to: 1, at: 0, dur: 0.2}\n"
        "  - {who: ada, do: say, text: 'Tea is ready!', at: 0.5, dur: 2}\n"
        "captions: true\n"
        "cameras:\n"
        "  wide: {preset: master}\n"
        "edits:\n"
        "  cut: [[0, wide]]\n"
    )
    return p


def _boot_page(film_path: Path, size=(480, 270)):
    film = FM.Film(film_path)
    spec, probs, _, _ = FM.check_film(film, measure=False)
    return film, spec, probs


def test_default_and_studio_ink_fast_path_are_byte_identical(tmp_path):
    p_none = _base_film(tmp_path)
    p_cf = tmp_path / "cf.yaml"
    p_cf.write_text(p_none.read_text() + "style: studio_ink\n")

    f1, s1, probs1 = _boot_page(p_none)
    f2, s2, probs2 = _boot_page(p_cf)
    assert not probs1 and not probs2, (probs1, probs2)

    html1 = FM.page_html("none", FM.plugin_files(f1.plugins), f1.library, s1, True)
    html2 = FM.page_html("cf", FM.plugin_files(f2.plugins), f2.library, s2, True)
    with FM.Page(html1, (480, 270)) as pg1, FM.Page(html2, (480, 270)) as pg2:
        assert not pg1.errors and not pg2.errors
        pg1.pg.evaluate("window.__seek('cut', 1.0)")
        pg2.pg.evaluate("window.__seek('cut', 1.0)")
        assert pg1.pg.evaluate("PM.draw._active === null")
        assert pg2.pg.evaluate("PM.draw._active === null")
        svg1 = pg1.pg.evaluate("document.querySelector('#fig').innerHTML")
        svg2 = pg2.pg.evaluate("document.querySelector('#fig').innerHTML")
        assert svg1 == svg2
        assert pg1.pg.screenshot() == pg2.pg.screenshot()


def test_custom_style_overrides_all_six_slots_and_preserves_colored_accents(tmp_path):
    plug = tmp_path / "custom_style.js"
    plug.write_text(
        """
PM.define('style', 'test_flat', {
  doc: 'Test custom flat lineless style with magenta ink, green shade, custom chrome',
  api_version: 1,
  params: { accent: '#00aa55', lineless: true },
  types: { accent: 'colour', lineless: 'boolean' },
  material: {
    shade(n, m, inner, sctx){ return sctx.params.accent; },
  },
  draw: {
    ink(d, w, col, meta, sctx){
      if (col) return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" data-accent-ink="1"/>`;
      return sctx.params.lineless ? '' : `<path d="${d}" fill="none" stroke="#ff00aa" stroke-width="${w}"/>`;
    },
    hullInk(h, effW, w, meta, sctx){
      return sctx.params.lineless ? '' : `<path d="${sp(h)}" fill="none" stroke="#00ffaa" stroke-width="${effW}"/>`;
    },
    shadow(pts, z, clip, sctx){
      const d = pd(pts.map(p => [p[0], p[1], z]));
      return `<path d="${d}" fill="#123456" opacity="0.5"/>`;
    },
  },
  surface: {
    filterId: null,
    ink: '#112233',
    shadow: '#445566',
    css: 'body { background: #eef6ff; }',
  },
  chrome: {
    css: '.pm-b.custom-bubble { border-radius: 0px; }',
    bubble(l, geom, params){
      return `<div class="pm-b custom-bubble" data-who="${l.who}" style="left:${geom.bx}px;top:${geom.by}px">${l.text}</div>`;
    },
    caption(lines, geom, params){
      return `<div class="pm-cap custom-cap">${lines.map(l => l.text).join(' ')}</div>`;
    },
  },
  frame: {
    svg(svg, st, params){ return svg + '<!-- styled-by-test-flat -->'; },
  },
  gate: {
    skin_warmth: 'skip',
    face_contrast_min: 1.05,
  },
});
"""
    )
    p = _base_film(tmp_path, "style: {preset: test_flat, accent: '#33aa77', lineless: true}\n", [plug])
    film, spec, probs = _boot_page(p)
    assert not probs, probs
    html = FM.page_html("custom", FM.plugin_files(film.plugins), film.library, spec, True)
    with FM.Page(html, (480, 270)) as pg:
        assert not pg.errors, pg.errors
        pg.pg.evaluate("window.__seek('cut', 1.0)")
        info = pg.pg.evaluate(
            """() => {
            const svg = document.querySelector('#fig');
            const html = svg.innerHTML;
            const css = document.querySelector('#pm-style-css')?.textContent || '';
            const bub = document.querySelector('.custom-bubble');
            const cap = document.querySelector('.custom-cap');
            const filter = document.querySelector('#art')?.getAttribute('filter') || '';
            return {
              active: PM.draw._active && PM.draw._active.name,
              hasAccentFill: html.includes('fill="#33aa77"'),
              hasOldInk: html.includes('stroke="' + INK + '"'),
              hasStoveGlow: html.includes('data-accent-ink="1"'),
              hasCustomShadow: html.includes('fill="#123456"'),
              hasFrameMarker: html.includes('<!-- styled-by-test-flat -->'),
              hasCss: css.includes('#eef6ff') && css.includes('custom-bubble'),
              hasBubble: !!bub && bub.textContent.includes('Tea is ready!'),
              hasCap: !!cap && cap.textContent.includes('Tea is ready!'),
              filter,
              gateContrast: window.__STYLE_GATE && window.__STYLE_GATE.face_contrast_min,
              gateSkin: window.__STYLE_GATE && window.__STYLE_GATE.skin_warmth,
            };
          }"""
        )
        assert info["active"] == "test_flat"
        assert info["hasAccentFill"], "material.shade did not intercept prop/character fills via PM.draw wrapper"
        assert not info["hasOldInk"], "lineless style still emitted default studio ink strokes"
        assert info["hasStoveGlow"], "explicit colored stroke (stove glow) was lost under custom ink"
        assert info["hasCustomShadow"], "draw.shadow did not override cast shadows"
        assert info["hasFrameMarker"], "frame.svg hook did not run"
        assert info["hasCss"], "surface.css / chrome.css did not inject into #pm-style-css"
        assert info["hasBubble"] and info["hasCap"], "chrome.bubble / chrome.caption did not render"
        assert info["filter"] == "", f"filterId: null should clear #pm-world filter, got {info['filter']!r}"
        # face_contrast_min floor is clamped at 1.08
        assert info["gateContrast"] == pytest.approx(1.08)
        assert info["gateSkin"] == "skip"


def test_idbuf_bypasses_active_style_completely(tmp_path):
    plug = tmp_path / "idbuf_style.js"
    plug.write_text(
        """
PM.define('style', 'noisy_style', {
  doc: 'Replaces fills and adds SVG marker; must be bypassed when window.__IDBUF is true',
  api_version: 1,
  material: { shade(){ return '#ff00ff'; } },
  draw: {
    fill(d, c){ return `<path d="${d}" fill="#ff00ff"/>`; },
    ink(d, w){ return `<path d="${d}" fill="none" stroke="#00ff00" stroke-width="4"/>`; },
  },
  surface: { filterId: 'hand' },
  frame: { svg(s){ return s + '<!-- style-marker -->'; } },
});
"""
    )
    p = _base_film(tmp_path, "style: noisy_style\n", [plug])
    film, spec, probs = _boot_page(p)
    assert not probs, probs
    html = FM.page_html("idbuf", FM.plugin_files(film.plugins), film.library, spec, True)
    with FM.Page(html, (480, 270)) as pg:
        assert not pg.errors, pg.errors
        pg.pg.evaluate("window.__seek('cut', 1.0)")
        normal_svg = pg.pg.evaluate("document.querySelector('#fig').innerHTML")
        assert "#ff00ff" in normal_svg and "<!-- style-marker -->" in normal_svg

        # Enable ID buffer mode (as bin/film_judge.py does) and re-render
        pg.pg.evaluate("window.__IDBUF = true; window.__seek('cut', 1.0);")
        id_state = pg.pg.evaluate(
            """() => ({
              svg: document.querySelector('#fig').innerHTML,
              filter: document.querySelector('#art')?.getAttribute('filter') || '',
              inkTest: PM.draw.ink('M0 0 L10 10', 1),
            })"""
        )
        assert "#ff00ff" not in id_state["svg"], "style material/fill leaked into __IDBUF pass"
        assert "<!-- style-marker -->" not in id_state["svg"], "frame.svg leaked into __IDBUF pass"
        assert id_state["filter"] == "", "SVG filter leaked into __IDBUF pass"
        assert "#00ff00" not in id_state["inkTest"], "draw.ink leaked into __IDBUF pass"


def test_style_extends_inheritance_validation_and_look_composition(tmp_path):
    plug = tmp_path / "inherit_styles.js"
    plug.write_text(
        """
PM.define('style', 'base_s', {
  api_version: 1,
  params: { a: 1, b: 2 },
  surface: { filterId: null, css: '/* base-css */' },
  frame: { svg(s, st, p){ return s + `<!-- a=${p.a},b=${p.b} -->`; } },
});
PM.define('style', 'child_s', {
  api_version: 1,
  extends: 'base_s',
  params: { b: 20, c: 30 },
  chrome: { css: '/* child-css */' },
});
PM.define('style', 'cyc_a', { api_version: 1, extends: 'cyc_b' });
PM.define('style', 'cyc_b', { api_version: 1, extends: 'cyc_a' });
PM.define('style', 'future_v2', { api_version: 2 });
"""
    )
    # 1. Inheritance + param override + look composition
    p_ok = _base_film(tmp_path, "style: {preset: child_s, a: 9}\nlook: {preset: crisp, twos: 12}\n", [plug])
    film, spec, probs = _boot_page(p_ok)
    assert not probs, probs
    html = FM.page_html("child", FM.plugin_files(film.plugins), film.library, spec, True)
    with FM.Page(html, (480, 270)) as pg:
        assert not pg.errors, pg.errors
        pg.pg.evaluate("window.__seek('cut', 0.6)")
        res = pg.pg.evaluate(
            """() => ({
              svg: document.querySelector('#fig').innerHTML,
              css: document.querySelector('#pm-style-css')?.textContent || '',
            })"""
        )
        assert "<!-- a=9,b=20 -->" in res["svg"]
        assert "/* base-css */" in res["css"] and "/* child-css */" in res["css"]

    # 2. Inheritance cycle -> lint error
    p_cyc = tmp_path / "cyc.yaml"
    p_cyc.write_text(_base_film(tmp_path, "style: cyc_a\n", [plug]).read_text())
    _, _, probs_cyc = _boot_page(p_cyc)
    assert any("inheritance cycle" in m for m in probs_cyc), probs_cyc

    # 3. Unsupported api_version -> lint error
    p_v2 = tmp_path / "v2.yaml"
    p_v2.write_text(_base_film(tmp_path, "style: future_v2\n", [plug]).read_text())
    _, _, probs_v2 = _boot_page(p_v2)
    assert any("unsupported api_version 2" in m for m in probs_v2), probs_v2

    # 4. Unknown param -> lint error
    p_badp = tmp_path / "badp.yaml"
    p_badp.write_text(_base_film(tmp_path, "style: {preset: child_s, bogus: 42}\n", [plug]).read_text())
    _, _, probs_badp = _boot_page(p_badp)
    assert any("unknown setting 'bogus'" in m for m in probs_badp), probs_badp

    # 5. Unknown style name -> lint error
    p_unk = tmp_path / "unk.yaml"
    p_unk.write_text(_base_film(tmp_path, "style: nonexistent_style_xyz\n", [plug]).read_text())
    _, _, probs_unk = _boot_page(p_unk)
    assert any("nonexistent_style_xyz" in m for m in probs_unk), probs_unk


def test_robot_far_ear_drawn_behind_face_screen(tmp_path):
    """Robot ear spheres are depth-sorted around the head box so the far ear renders behind the face screen
    rather than occluding the robot's eye in three-quarter views."""
    p = tmp_path / "bolt_ear.yaml"
    p.write_text(
        "title: bolt_ear\n"
        "set: office\n"
        "cast:\n"
        "  bolt: {from: bolt, at: [70, 60], facing: [100, 80]}\n"
        "action:\n"
        "  - {who: bolt, do: say, text: 'Hello!', at: 0.1, dur: 1.0}\n"
        "cameras:\n"
        "  cu: {preset: closeup, who: bolt, yaw: 35, pitch: 15, distance: 35}\n"
        "edits:\n"
        "  cut: [[0, cu, {exact: true}]]\n"
    )
    film, spec, probs = _boot_page(p)
    assert not probs, probs
    html = FM.page_html("bolt_ear", FM.plugin_files(film.plugins), film.library, spec, True)
    with FM.Page(html, (640, 360)) as pg:
        assert not pg.errors, pg.errors
        # Draw Bolt in a 3/4 view with a distinctive trim colour so ear paths are uniquely identifiable
        res = pg.pg.evaluate(
            """() => {
              setView(35, 15);
              const k = PM.get('kind', 'robot');
              const look = { color: '#cccccc', trim: '#00cc44', eyes: '#93d3f0', antenna: false, mood: 'happy' };
              const out = k.draw({ x: 0, y: 0, h: 0.4, t: 0.5, talk: 0 }, look, { base: 0, t: 0.5 });
              const screenIdx = out.svg.indexOf('fill="#1d2430"');
              const trimHex = CAST.mat('#00cc44');
              const re = new RegExp(trimHex.l + '|' + trimHex.m + '|' + trimHex.d, 'g');
              const countPatches = s => (s.match(re) || []).length;
              const oneEar = countPatches(ball([0, 0, 0], 1, trimHex, .8));
              // After the face screen, ONLY the near ear should be drawn (plus maybe arms/legs if closer — at h=0.4, yaw=35 head is top/front, check exact ear count in head tail)
              // Compare the tail after screenIdx against oneEar vs 2*oneEar:
              const afterScreen = countPatches(out.svg.slice(screenIdx));
              return { screenIdx, oneEar, afterScreen };
            }"""
        )
        assert res["screenIdx"] > 0 and res["oneEar"] > 10, res
        # With depth sorting, only ONE ear draws after the face screen (~1x oneEar); without it, BOTH ears draw after (~2x oneEar).
        assert res["afterScreen"] < res["oneEar"] * 1.5, (
            f"far ear was drawn AFTER face screen (expected ~1 ear = {res['oneEar']}, got {res['afterScreen']})"
        )
