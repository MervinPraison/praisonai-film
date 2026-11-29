"""Lane r13-wd6 (docs/gaps.md WD6): window.__faceBoxes must cover the drawn face features (eyes and mouth) on every
head proportion (chibi, child, lanky, adult) in three-quarter view too, not only a 0.1*H plane through the head's
centre. On demo-chars at 9.66-13.36 s Bo (chibi, monk-07, faceShare 0.44) got a 33x73 px cheek-only strip whose
face_contrast measured 1.075 (< 1.1), even though his eye and smile read clearly in the frame."""
from __future__ import annotations

import importlib.util
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))


@pytest.fixture(scope="module")
def fm():
    loader = SourceFileLoader("film_cli_r13_wd6", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_r13_wd6", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    yield m
    m.close_browser()


# A chibi person with dark skin in dusk light, turned ~64 deg from the camera (three-quarter view, faceShare ~0.44),
# mirroring demo-chars 9.66 s Bo: the drawn eye and mouth read clearly, so face_contrast must pass (>= 1.1).
CHIBI_THREE_QUARTER = """title: chibi three-quarter face contrast
set: garden
theme: dusk
env: {time: dusk}
cast:
  bo: {kind: human, style: chibi, skin: monk-07, hair: {style: afro, color: black-hair}, mood: happy, at: [150, 176], facing: [150, 216]}
action:
  - {who: bo, do: look, at: [200, 192], dur: 0.2}
  - {who: bo, do: nod, after: prev, dur: 2.0}
cameras:
  three_q: {preset: medium, who: bo, yaw: 82, pitch: 6, distance: 96}
edits:
  cut: [[0, three_q]]
"""


def test_face_box_covers_features_on_chibi_three_quarter_face(fm):
    """(WD6) On demo-chars (Bo, chibi, monk-07 in dusk, three-quarter view at 9.66-13.36 s), face_contrast must pass
    (>= 1.1) because window.__faceBoxes includes the drawn eyes and mouth anchors, not just a narrow cheek strip."""
    import film_gate as gate
    fc = importlib.util.spec_from_file_location("fc_wd6", ROOT / "src" / "checks" / "face_contrast.py")
    mod = importlib.util.module_from_spec(fc)
    fc.loader.exec_module(mod)

    ctx = gate.Ctx(fm, ROOT / "films" / "demo-chars.yaml", "cut")
    try:
        faults = mod.run(ctx)
        assert faults == [], faults
    finally:
        ctx.close()
