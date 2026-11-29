"""Lane r13-p3 (docs/gaps.md WD10): judge_half_empty flags non-opening shots where one whole half of the frame
(left, right, top or bottom) has almost no actor or standing prop drawn in it (empty share >= HALF_EMPTY)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))


def _load():
    spec = importlib.util.spec_from_file_location("jhe_r13", ROOT / "src" / "checks" / "judge_half_empty.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Frame:
    def __init__(self, full, rect):
        self.full = full
        self.rect = rect
        x0, y0, x1, y1 = rect
        self.inside = Image.new("L", full.size, 0)
        ImageDraw.Draw(self.inside).rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
        self.frame_px = (x1 - x0) * (y1 - y0)


class _JC:
    def __init__(self, frames, shots):
        import film_judge as J

        self.J = J
        self._frames = frames
        self._shots = shots

    def times(self):
        return list(self._frames.keys())

    def shot_at(self, t):
        return self._shots.get(t)

    def frame(self, t):
        return self._frames[t]


def test_judge_half_empty_flags_empty_half_and_passes_balanced_frame():
    """(WD10) A frame with all actors/props packed into the right half (left half >= 95% empty) is flagged; a
    balanced frame with content in both halves passes; the opening shot (t0 == 0) is skipped."""
    mod = _load()
    # Left half completely empty, right half has drawn actors/props
    im_empty_left = Image.new("L", (200, 100), 0)
    ImageDraw.Draw(im_empty_left).rectangle((110, 10, 190, 90), fill=255)
    fr_bad = _Frame(im_empty_left, (0, 0, 200, 100))

    # Balanced frame: content across left, right, top, bottom
    im_ok = Image.new("L", (200, 100), 0)
    ImageDraw.Draw(im_ok).rectangle((30, 20, 170, 80), fill=255)
    fr_ok = _Frame(im_ok, (0, 0, 200, 100))

    # Opening shot (t0=0) skipped even if half empty
    jc_open = _JC({1.0: fr_bad}, {1.0: {"t0": 0}})
    assert mod.run(jc_open) == []

    # Non-opening half-empty shot flagged
    jc_bad = _JC({5.0: fr_bad}, {5.0: {"t0": 3.0}})
    faults = mod.run(jc_bad)
    assert len(faults) == 1 and "left" in faults[0], faults

    # Balanced shot passes
    jc_ok = _JC({5.0: fr_ok}, {5.0: {"t0": 3.0}})
    assert mod.run(jc_ok) == []
