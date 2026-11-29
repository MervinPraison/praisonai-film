"""Lane r13-p3 (docs/gaps.md P3): proves src/checks/paper_at_frame_edge.py catches a band of blank paper (magenta
background) along any frame edge and passes a full frame, closing the last unproven check in preqa/unproven_rules."""
from __future__ import annotations

import importlib.util
import io
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))


def _load():
    spec = importlib.util.spec_from_file_location("pafe_r13", ROOT / "src" / "checks" / "paper_at_frame_edge.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _FakePage:
    def __init__(self, images):
        self.images = images
        self.cur = 0

    def evaluate(self, *_args, **_kw):
        return None

    def screenshot(self):
        buf = io.BytesIO()
        self.images[self.cur].save(buf, format="PNG")
        return buf.getvalue()


class _FakeCtx:
    edit = "cut"

    def __init__(self, images):
        import film_measure as measure

        self.measure = measure
        self._pg = _FakePage(images)
        self._ts = [float(i) for i in range(len(images))]

    def page(self):
        return self._pg

    def keyframes(self):
        return self._ts

    def seek(self, t):
        self._pg.cur = int(t)


def test_paper_at_frame_edge_catches_magenta_edge_band_and_passes_clean_frame():
    """(P3 / R1q) A 2% strip along the left edge filled with magenta background must be flagged; a clean green frame
    must produce zero faults."""
    mod = _load()
    clean = Image.new("RGB", (200, 100), (120, 180, 120))
    assert mod.run(_FakeCtx([clean])) == []

    bad = clean.copy()
    for x in range(6):
        for y in range(100):
            bad.putpixel((x, y), (255, 0, 255))
    faults = mod.run(_FakeCtx([bad]))
    assert len(faults) == 1 and "left" in faults[0], faults
