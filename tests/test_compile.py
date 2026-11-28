"""Every example film compiles: staging, the automatic edit, no planning problem (bin/film check without the measured
cut). Always in stage 1 (tools/test_stages.yaml `always`): 22 Nov, a drawing change (joint anchors on the human kind)
widened every person's footprint and demo-chars stopped compiling on an overlap, while stage 1 passed."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))
_loader = importlib.machinery.SourceFileLoader("film_cli_compile", str(ROOT / "bin" / "film"))
_spec = importlib.util.spec_from_loader("film_cli_compile", _loader)
fm = importlib.util.module_from_spec(_spec)
_loader.exec_module(fm)

FILMS = sorted(p.stem for p in (ROOT / "films").glob("*.yaml"))


@pytest.mark.parametrize("name", FILMS)
def test_every_film_compiles(name):
    spec, probs, _, _ = fm.check_film(fm.Film(ROOT / "films" / f"{name}.yaml"), measure=False)
    assert not probs, probs
