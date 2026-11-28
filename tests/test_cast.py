"""praisonai-motion cast: every body kind and library character draws cleanly, repeats exactly, reacts to every pose
key it claims, keeps planted feet still while walking, and names what exists when asked for something that does not.
Needs Playwright + Chromium. Behaviour only: everything is measured on the drawn page."""
from __future__ import annotations

import hashlib
import importlib.util
import io
from pathlib import Path

import pytest
import yaml
from PIL import Image

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
from film_chromium import FONTS_READY_JS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "scenes" / "cast-sheet" / "cast-sheet.html"
LIB = sorted(p.stem for p in (ROOT / "library" / "characters").glob("*.yaml"))
KINDS = ["bird", "cat", "dog", "human", "quad", "robot"]   # quad: any animal from library/species
VOCAB = ["walk", "run", "sit", "reach", "hold", "give", "wave", "point", "talk", "nod", "lookAt", "jump"]


def test_the_sheet_page_is_built_from_the_current_library():
    spec = importlib.util.spec_from_file_location("build_cast_sheet", ROOT / "tools" / "build_cast_sheet.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for rel, text in mod.build().items():
        assert (ROOT / rel).read_text() == text, f"{rel} is stale: run python3 tools/build_cast_sheet.py"


def test_library_files_name_a_kind_and_keep_colours_as_strings():
    assert len(LIB) >= 8
    kinds = set()
    for n in LIB:
        data = yaml.safe_load((ROOT / "library" / "characters" / f"{n}.yaml").read_text())
        assert data["kind"] in KINDS and data.get("doc"), n
        kinds.add(data["kind"])
    assert kinds == set(KINDS)


@pytest.fixture(scope="module")
def page():
    from conftest import shared_browser  # bin/film's Chromium: a second sync_playwright fails under xdist (R4-10b)
    b = shared_browser()
    pg = b.new_page(viewport={"width": 800, "height": 450})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(SHEET.resolve().as_uri())
    pg.evaluate(FONTS_READY_JS)
    pg.wait_for_timeout(400)
    pg.errs = errs
    yield pg
    pg.close()


def _art(pg) -> str:
    return pg.evaluate("() => document.getElementById('art').innerHTML")


def test_every_kind_and_character_draws_with_no_error_and_no_nan(page):
    assert page.evaluate("() => PM.list('kind')") == KINDS
    clips = ["turnaround", "actions", "seeds", "walk", "run"] + [f"actions:{n}" for n in LIB] + [f"turn:{n}" for n in LIB]
    for clip in clips:
        for t in (0.0, 0.73, 1.9, 3.3):
            page.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
            svg = _art(page)
            assert "NaN" not in svg and "Infinity" not in svg, (clip, t)
            assert svg.count("<path") > 50, (clip, t)
    assert not page.errs, page.errs


def test_the_same_time_renders_the_same_pixels(page):
    shots = []
    for clip, t in (("actions", 1.37), ("actions", 2.6), ("actions", 1.37)):
        page.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
        shots.append(hashlib.sha256(page.screenshot()).hexdigest())
    assert shots[0] == shots[2] != shots[1]


# one pose per key, at a time when the cyclic ones (talk, nod, wave) are away from rest
POSE_JS = """([kind, key]) => {
  const a = PM.character({kind, seed: 3}), H = a.height, h = .6;
  const fw = [Math.cos(h), Math.sin(h), 0];
  const base = {x: 0, y: 0, h, t: .7, phase: 0};
  const extra = {
    walk: {walk: 1, phase: 1.3}, run: {run: 1, phase: 1.3}, sit: {sit: 1}, wave: {wave: 1}, talk: {talk: 1}, nod: {nod: 1},
    reach: {reach: 1, target: [fw[0]*H*.4 + 4, fw[1]*H*.4 - 6, H*.2]},
    hold: {hold: 1, held: (c) => ball(c, 1.5, PALS.tomato, .8)},
    give: {give: 1, held: (c) => ball(c, 1.5, PALS.tomato, .8), giveTo: [fw[0]*H, fw[1]*H, H*.5]},
    point: {point: 1, pointAt: [fw[0]*40 - 20, fw[1]*40 + 20, H]},
    lookAt: {lookAt: [-fw[1]*40, fw[0]*40, H*1.5]}, jump: {jump: H*.3}, fly: {fly: 1, z: H},
  }[key];
  return [a.def.poses, a.draw(base, {base: 0}).svg, a.draw(Object.assign({}, base, extra), {base: 0}).svg];
}"""


def _shot(page, svg: str, tf: str) -> str:
    """Draw svg where the sheet put its one cell, and hash the pixels (refusing a frame with nothing drawn)."""
    page.evaluate("([s, tf]) => { document.getElementById('art').innerHTML = `<g transform=\"${tf}\">${inkScale(s)}</g>`; }", [svg, tf])
    png = page.screenshot()
    im = Image.open(io.BytesIO(png)).convert("L").resize((200, 112))
    inked = sum(1 for v in im.getdata() if v < 190)                        # anything darker than the paper
    assert inked > 150, f"nothing drawn in the frame ({inked} dark pixels)"
    return hashlib.sha256(png).hexdigest()


@pytest.mark.parametrize("kind", KINDS)
def test_every_pose_key_a_kind_claims_changes_the_drawing(page, kind):
    claimed = page.evaluate("k => PM.get('kind', k).poses", kind)
    if kind in ("human", "robot"):
        assert set(VOCAB) <= set(claimed), claimed
    else:
        assert {"walk", "run", "sit", "lookAt", "nod", "jump", "talk"} <= set(claimed), claimed
    name = next(n for n in LIB if yaml.safe_load((ROOT / "library" / "characters" / f"{n}.yaml").read_text())["kind"] == kind)
    for key in claimed:
        page.evaluate("n => window.__seek(n, 0)", f"char:{name}")          # frames this kind's size
        tf = page.evaluate("() => document.querySelector('#art > g[transform]').getAttribute('transform')")
        _, still, moved = page.evaluate(POSE_JS, [kind, key])
        assert "NaN" not in moved
        assert _shot(page, still, tf) != _shot(page, moved, tf), f"{kind}: pose key '{key}' draws nothing different"
    assert not page.errs, page.errs


# walk along +x with phase from distance; a foot on the ground (at its lowest) must not move
STANCE_JS = """([kind, anchor, run]) => {
  const a = PM.character({kind, seed: 5}), out = [];
  for (let d = 0; d <= 2.5*a.strideOf({run}); d += .05){
    const pose = {x: d, y: 0, h: 0, t: 0, walk: run ? 0 : 1, run: run ? 1 : 0};
    pose.phase = d / a.strideOf(pose) * 2*Math.PI;
    const p = a.anchors(pose, {base: 0})[anchor]; out.push([p[0], p[2]]);
  }
  return out;
}"""


@pytest.mark.parametrize("kind,anchor", [("human", "foot_l"), ("human", "foot_r"), ("robot", "foot_l"),
                                         ("dog", "paw_fl"), ("dog", "paw_hr"), ("cat", "paw_hl"), ("bird", "feet")])
@pytest.mark.parametrize("run", [0, 1])
def test_planted_feet_do_not_slide(page, kind, anchor, run):
    pts = page.evaluate(STANCE_JS, [kind, anchor, run])
    zmin = min(z for _, z in pts)
    groups, cur = [], []
    for x, z in pts:
        if z < zmin + 1e-4:
            cur.append(x)
        elif cur:
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    on_ground = sum(len(g) for g in groups)
    assert on_ground >= 0.2 * len(pts), f"{kind} {anchor}: the foot is on the ground for only {on_ground} of {len(pts)} samples"
    for g in groups:
        assert max(g) - min(g) < 0.02, f"{kind} {anchor}: a planted foot slid {max(g) - min(g):.3f} units"


def test_unknown_kind_library_name_or_param_names_what_exists(page):
    err = page.evaluate("() => { try { PM.character({kind: 'dragon'}); } catch (e) { return e.message; } }")
    assert "dragon" in err and all(k in err for k in KINDS), err
    err = page.evaluate("() => { try { PM.character({from: 'nobody'}); } catch (e) { return e.message; } }")
    assert "nobody" in err and all(n in err for n in LIB), err
    err = page.evaluate("() => { try { PM.character({kind: 'human', hiar: {style: 'long'}}); } catch (e) { return e.message; } }")
    assert "hiar" in err and "hair" in err, err
    err = page.evaluate("() => { try { PM.character({kind: 'human', hair: {style: 'mohawk'}}); } catch (e) { return e.message; } }")
    assert "mohawk" in err and "ponytail" in err, err
    err = page.evaluate("() => { try { PM.character({kind: 'dog', color: 'sky'}); } catch (e) { return e.message; } }")
    assert "sky" in err and "cobalt" in err, err


def test_a_seed_gives_a_whole_look_and_given_slots_win(page):
    r = page.evaluate("""() => {
      const a = PM.character({kind: 'human', seed: 7}), b = PM.character({kind: 'human', seed: 7}), c = PM.character({kind: 'human', seed: 8});
      const d = PM.character({kind: 'human', seed: 7, hair: {color: '#ff0000'}, top: {style: 'coat'}});
      const e = PM.character({from: 'mira', top: {color: 'mint'}});
      return [a.look, b.look, c.look, d.look, e.look, e.name];
    }""")
    a, b, c, d, e, ename = r
    assert a == b and a != c
    assert d["hair"]["color"] == "#ff0000" and d["hair"]["style"] == a["hair"]["style"]
    assert d["top"]["style"] == "coat" and d["top"]["color"] == a["top"]["color"]
    assert e["top"] == {"style": "tshirt", "color": "mint"} and e["hair"]["style"] == "bun" and ename == "mira"
    looks = page.evaluate("() => Array.from({length: 12}, (_, i) => JSON.stringify(PM.character({kind: 'human', seed: i + 1}).look))")
    assert len(set(looks)) == 12


def test_actor_matches_the_agreed_interface(page):
    r = page.evaluate("""() => { const a = PM.character({kind: 'human', from: 'mira'});
      const out = a.draw({x: 10, y: 20, h: 0, t: 0}, {base: 3, view: {yaw: 45, pitch: 30}, t: 0}), an = a.anchors({x: 10, y: 20, h: 0, t: 0});
      return {name: a.name, kind: a.kind, stride: a.stride, height: a.height, keys: Object.keys(out).sort(), box: out.box,
              an: Object.keys(an), feet: an.feet}; }""")
    assert r["name"] == "mira" and r["kind"] == "human" and 15 < r["stride"] < 30 and 28 < r["height"] < 40
    assert r["keys"] == ["box", "shadowPts", "svg"]
    assert {"hand_r", "hand_l", "head", "eye", "chest", "feet"} <= set(r["an"])
    assert r["feet"][2] == pytest.approx(3) and r["box"][0][2] == pytest.approx(3)    # anchors follow the last draw's base
