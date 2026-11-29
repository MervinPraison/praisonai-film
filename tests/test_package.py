"""praisonai-motion: the engine is untouched, every scene seeks cleanly, frames repeat, and the film layer's camera
and light behave as documented. Needs Playwright + Chromium (`python3 -m playwright install chromium`).

UPDATE_REFS=1 python3 -m pytest tests  rewrites tests/reference.json (do it only after looking at the new frames)."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import pytest
import yaml

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
from film_chromium import FONTS_READY_JS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCENES = sorted(p.parent for p in (ROOT / "scenes").glob("*/scene.yaml"))
REF = ROOT / "tests" / "reference.json"
FILM = ROOT / "scenes" / "miras-letter" / "miras-letter.html"


def test_engine_is_self_contained_with_no_vendored_third_party_code():
    assert (ROOT / "src" / "engine.js").is_file(), "missing clean-room src/engine.js"
    assert not (ROOT / "vendor").exists(), "vendor/ directory should not exist"


def test_every_scene_names_its_page_and_licence():
    assert {s.name for s in SCENES} >= {"sorter", "miras-letter"}
    for s in SCENES:
        meta = yaml.safe_load((s / "scene.yaml").read_text())
        assert meta["name"] == s.name and (s / meta["page"]).is_file()
        assert "praisonai-motion" in meta["license"]
        assert yaml.safe_load(meta["example"])["scenes"], f"{s.name}: example has no scenes"


@pytest.fixture(scope="module")
def browser():
    """bin/film's shared Chromium (conftest.shared_browser; 8 errors here under xdist without it, gaps R4-10b)."""
    from conftest import shared_browser
    yield shared_browser()


def _open(browser, page: Path, query: str = ""):
    pg = browser.new_page(viewport={"width": 960, "height": 540})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(page.resolve().as_uri() + (f"?{query}" if query else ""))
    pg.evaluate(FONTS_READY_JS)
    pg.wait_for_timeout(400)
    return pg, errs


@pytest.mark.parametrize("scene", SCENES, ids=lambda p: p.name)
def test_every_clip_seeks_with_no_page_errors(browser, scene):
    meta = yaml.safe_load((scene / "scene.yaml").read_text())
    pg, errs = _open(browser, scene / meta["page"])
    assert not errs, errs
    for clip in meta["clips"]:
        dur = float(pg.evaluate("n => window.__seek(n, 0)", clip))
        assert 0 < dur <= 60, (clip, dur)
        for t in (dur / 2, dur - 0.01):
            pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
    assert not errs, errs
    assert pg.evaluate("() => document.documentElement.dataset.errors || ''") == ""
    pg.close()


def test_the_same_time_renders_the_same_pixels(browser):
    pg, errs = _open(browser, FILM)
    shots = []
    for t in (7.3, 2.0, 7.3):
        pg.evaluate("t => window.__seek('cut', t)", t)
        shots.append(hashlib.sha256(pg.screenshot()).hexdigest())
    assert shots[0] == shots[2] != shots[1]
    assert not errs, errs
    pg.close()


def test_world_light_keeps_the_sun_still_when_the_camera_turns(browser):
    """Shading of a world face, and the shadow direction on the ground, must not change with the camera's turn.
    The same probe with core's own setLight must change (so this test can tell the difference)."""
    pg, _ = _open(browser, FILM)
    probe = """light => [30, 120, 215, 300].map(yaw => { setView(yaw, 30);
        if (light === 'world') worldLight(105); else setLight(105);
        const n = [0.6, 0.0, 0.8], r = rotV(n), sh = yawTurn(SH);
        return [r[0]*L[0] + r[1]*L[1] + r[2]*L[2], sh[0], sh[1]]; })"""
    world = pg.evaluate(probe, "world")
    viewer = pg.evaluate(probe, "viewer")
    for row in world[1:]:
        assert row == pytest.approx(world[0], abs=1e-9), world
    assert max(abs(r[0] - viewer[0][0]) for r in viewer) > 0.05, viewer   # core's light does move with the camera
    pg.close()


def test_set_view_reaches_eye_level_and_straight_down(browser):
    pg, _ = _open(browser, FILM)
    assert pg.evaluate("() => { setCam(80, 2); return PITCH; }") == 6           # core's clamp
    assert pg.evaluate("() => { setView(80, 2); return PITCH; }") == 2
    assert pg.evaluate("() => { setView(45, 89); return PITCH; }") == 89
    pg.close()


# A frame matches its reference when its pixels are identical (same machine kind), or, on another machine, when every
# 4x4 block's mean colour is within FRAME_TOLERANCE of the stored block means (tests/reference/*.png, 1/4 size).
# Measured (tools/pixel_check.py, Mac vs dgxspark vs massedcomputemain, bundled fonts): the same frame differs by up to
# 21 levels of 255 in a block between macOS and Linux (CoreText vs FreeType glyphs, path anti-aliasing), 1 between the
# two Linux boxes; one added 1 px ink line moves a block 44, a 2x2 dot 43, the frame shifted 1 px 63.
FRAME_TOLERANCE = 32
REF_DIR = ROOT / "tests" / "reference"


def _blocks(png: bytes):
    from PIL import Image
    import io
    return Image.open(io.BytesIO(png)).convert("RGB").reduce(4)


def _block_diff(png: bytes, ref: Path) -> int:
    from PIL import Image, ImageChops
    d = ImageChops.difference(_blocks(png), Image.open(ref).convert("RGB"))
    return max(d.getextrema(), key=lambda e: e[1])[1]


def test_film_frames_match_the_reference(browser):
    pg, errs = _open(browser, FILM)
    got, pngs = {}, {}
    for t in (0.3, 3.0, 6.0, 11.0, 15.5):
        pg.evaluate("t => window.__seek('film', t)", t)
        png = pg.screenshot()
        got[f"film@{t}"], pngs[f"film@{t}"] = hashlib.sha256(png).hexdigest(), png
    pg.close()
    assert not errs, errs
    if os.environ.get("UPDATE_REFS") == "1" or not REF.is_file():
        REF.write_text(json.dumps(got, indent=1) + "\n")
        REF_DIR.mkdir(exist_ok=True)
        for k, png in pngs.items():
            _blocks(png).save(REF_DIR / f"{k}.png", optimize=True)
        pytest.skip(f"reference written to {REF.name} and {REF_DIR.name}/: look at the frames, then commit them")
    want = json.loads(REF.read_text())
    assert got.keys() == want.keys()
    far = {k: _block_diff(pngs[k], REF_DIR / f"{k}.png") for k in got if got[k] != want[k]}
    assert all(v <= FRAME_TOLERANCE for v in far.values()), \
        f"frames changed (largest 4x4-block difference per frame {far}, tolerance {FRAME_TOLERANCE}): render stills, look at them, then UPDATE_REFS=1 if the change is wanted"


TEXT_REF_DIR = REF_DIR / "text"


def test_text_frames_match_the_mac_reference(tmp_path):
    """Shots with text are final on Linux render hosts (render/base.py text_on_mac): the text-heavy frames of
    tools/pixel_check.py (the miras-letter scene, the demo-chars and tea-time speech bubbles) drawn on this machine are
    within FRAME_TOLERANCE of the Mac's, block by block (tests/reference/text/*.png: 1/4 size, recorded on the Mac).
    Run the Linux side through the guarded runner: tools/run.py --host dgxspark ... -- python3 -m pytest -k text_frames.
    Measured 22 Nov 2026: Linux vs Mac at most 11 in a block that holds text, 21 elsewhere; with each machine's own fonts
    (before the bundle) 230; with Linux hinting on (--font-render-hinting=full) 196."""
    import subprocess
    import sys
    from PIL import Image, ImageChops
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "pixel_check.py"), "render", str(tmp_path)],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-800:]
    rec = json.loads((tmp_path / "frames.json").read_text())["frames"]
    bubbles = [k for k in rec if not k.startswith("miras-scene")]
    assert len(bubbles) >= 6 and all(rec[k]["text_boxes"] for k in bubbles), "the frames hold no text: not a text test"
    if os.environ.get("UPDATE_REFS") == "1" or not TEXT_REF_DIR.is_dir():
        assert sys.platform == "darwin", "the text reference is recorded on the Mac"
        TEXT_REF_DIR.mkdir(parents=True, exist_ok=True)
        for k, f in rec.items():
            _blocks((tmp_path / "frames" / f["file"]).read_bytes()).save(TEXT_REF_DIR / f["file"], optimize=True)
        pytest.skip(f"text reference written to {TEXT_REF_DIR.relative_to(ROOT)}/: look at the frames, then commit them")
    far = {}
    for k, f in rec.items():
        ref = Image.open(TEXT_REF_DIR / f["file"]).convert("RGB")
        d = ImageChops.difference(_blocks((tmp_path / "frames" / f["file"]).read_bytes()), ref)
        far[k] = max(e[1] for e in d.getextrema())
    assert all(v <= FRAME_TOLERANCE for v in far.values()), \
        f"text frames differ from the Mac's (largest 4x4-block difference per frame {far}, tolerance {FRAME_TOLERANCE})"


def test_render_refuses_a_page_whose_bundled_fonts_did_not_load(tmp_path):
    """A render host draws text as final on Linux only because every glyph comes from the bundled faces (render/base.py
    text_on_mac): a face that fails to load would fall back to the machine's own font, so bin/render must refuse."""
    import subprocess
    import sys
    fonts = (ROOT / "src" / "fonts.js").read_text()
    body = "<p style='font:20px \"PM Sans\"'>Hello</p><script>window.__seek = () => 1;</script>"
    good = tmp_path / "good.html"
    good.write_text(f"<html><head><script>{fonts}</script></head><body>{body}</body></html>")
    bad = tmp_path / "bad.html"                  # the same page, one face's bytes broken
    bad.write_text(f"<html><head><script>{fonts}</script><script>{{ const f = new FontFace('PM Sans', new Uint8Array([1, 2, 3, 4]).buffer);"
                   f" document.fonts.add(f); window.__fontFaces.push(f);"
                   f" window.__fontsReady = window.__fontsReady.then(() => f.load()).catch(() => 0); }}</script></head><body>{body}</body></html>")
    run = lambda page: subprocess.run([sys.executable, str(ROOT / "bin" / "render"), str(page), "--clip", "x", "--frames", "0:1",
                                       "--fps", "1", "--size", "64x64", "--png-dir", str(tmp_path / page.stem)],
                                      capture_output=True, text=True, timeout=180)
    ok, refused = run(good), run(bad)
    assert ok.returncode == 0, ok.stderr[-500:]
    assert (tmp_path / "good" / "f00000.png").is_file()
    assert refused.returncode != 0 and "bundled fonts did not load" in refused.stderr, refused.stderr[-500:]
    assert not (tmp_path / "bad" / "f00000.png").exists()


def test_pages_draw_text_only_with_the_bundled_fonts():
    """src/fonts.js holds exactly fonts/*.woff2, and every font family a page names (src/, scenes/)
    is either bundled (or an alias of a bundled face) or a generic fallback that comes after one."""
    import base64
    js = (ROOT / "src" / "fonts.js").read_text()
    faces = json.loads(re.search(r"const FACES = (\[.*?\]);\n", js).group(1))
    assert {f["file"] for f in faces} == {p.name for p in (ROOT / "fonts").glob("*.woff2")}
    for f in faces:
        assert base64.b64decode(f["data"]) == (ROOT / "fonts" / f["file"]).read_bytes(), f"{f['file']}: rebuild src/fonts.js"
    bundled = {n for f in faces for n in f["names"]}
    generic = {"system-ui", "sans-serif", "serif", "monospace", "inherit"}
    stacks = set()
    files = [*(ROOT / "src").rglob("*.js"), *(ROOT / "scenes").rglob("*.html"),
             *(ROOT / "scenes").rglob("*.js")]
    for p in files:
        if p.name == "fonts.js":
            continue
        t = p.read_text()
        stacks |= set(re.findall(r'font-family[=:]\s*"?([^;"}>]+)', t))
        stacks |= set(re.findall(r"font:\s*(?:\$\{[^}]*\}|[\w.]+(?:px)?[\s/]*)*[\d.]+px(?:/[\d.]+)?\s+([^;`'}]+)", t))
    assert stacks
    for st in stacks:
        names = [n.strip().strip('"').strip("'") for n in st.split(",")]
        first = names[0]
        assert first in bundled or first == "inherit", f"text drawn first with an unbundled font: {st!r} (bundled: {sorted(bundled)})"
