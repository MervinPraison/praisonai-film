"""Modularity drift (docs/gaps.md M1-M4): the lists the engine is built from are data, and every copy of them agrees.
No browser."""
from __future__ import annotations

import glob
import importlib.machinery
import importlib.util
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
LOAD = yaml.safe_load((ROOT / "src" / "load.yaml").read_text())


def _film():
    loader = importlib.machinery.SourceFileLoader("film_cli_modular", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_modular", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


FILM = _film()


def test_the_page_is_built_from_src_load_yaml():
    files = [p.relative_to(ROOT).as_posix() for p in FILM.plugin_files()]
    assert files[:len(LOAD["core"])] == LOAD["core"]
    assert all((ROOT / c).is_file() for c in LOAD["core"])
    first = [d for d in LOAD["plugin_dirs_first"] if any((ROOT / "src" / d).rglob("*.js"))]
    order = [f.split("/")[1] for f in files if f.count("/") >= 2 and f.startswith("src/")]
    seen = list(dict.fromkeys(order))
    assert seen[:len(first)] == first, seen


def test_the_plugin_types_agree_with_src_registry_js():
    js = (ROOT / "src" / "registry.js").read_text()
    types = re.findall(r"'(\w+)'", re.search(r"const TYPES = \[([^\]]*)\]", js).group(1))
    assert types == list(LOAD["types"]), (types, list(LOAD["types"]))
    assert FILM.TYPES == LOAD["types"]


def test_the_cast_sheet_loads_the_same_core_as_a_film():
    spec = importlib.util.spec_from_file_location("bcs_modular", ROOT / "tools" / "build_cast_sheet.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.CORE == [c for c in FILM.CORE if c not in LOAD.get("sheet_skip", [])]


def _film_files():
    for f in sorted(glob.glob(str(ROOT / "films" / "*.yaml")) + glob.glob(str(ROOT / "tests" / "films" / "**" / "*.yaml"), recursive=True)):
        d = yaml.safe_load(Path(f).read_text())
        if isinstance(d, dict) and ("action" in d or "cast" in d):
            yield Path(f), d


def test_every_film_key_is_documented_in_the_schema_and_read_by_the_engine():
    """A top-level film key: in bin/film TOP (documented), in schema/film.schema.json, written by some film, and read by
    code outside its own documentation (else it is accepted and ignored)."""
    top = set(FILM.TOP)
    props = set(json.loads((ROOT / "schema" / "film.schema.json").read_text())["properties"])
    assert top == props, {"documented, not in the schema": top - props, "in the schema, undocumented": props - top}
    undocumented = {(f.name, k) for f, d in _film_files() for k in d if k not in top}
    assert not undocumented, undocumented
    film = (ROOT / "bin" / "film").read_text()
    film = film.replace(film[film.index("TOP = {"):film.index("STEP_COMMON = {")], "")
    code = film + "".join(Path(p).read_text() for pat in ("src/**/*.js", "src/**/*.py", "bin/*.py")
                          for p in glob.glob(str(ROOT / pat), recursive=True))
    ignored = {"notes"}                                 # documented as ignored
    unread = [k for k in top - ignored if not re.search(r"""["'.]""" + re.escape(k) + r"\b", code)]
    assert not unread, f"documented film keys no code reads: {unread}"


def test_every_check_is_a_plugin_listed_once_and_named_nowhere_else_in_code():
    """src/checks: a check is one file; _tiers.yaml lists it at most once; no other engine code imports a check module
    by path (it is reached through film_gate.load_checks)."""
    tiers = yaml.safe_load((ROOT / "src" / "checks" / "_tiers.yaml").read_text())
    listed = [n for r in tiers for n in r.get("checks") or []]
    assert len(listed) == len(set(listed)), listed
    files = {p.stem for p in (ROOT / "src" / "checks").glob("*.py")}
    assert set(listed) <= files, set(listed) - files
    for p in [*glob.glob(str(ROOT / "bin" / "*.py")), str(ROOT / "bin" / "film"), *glob.glob(str(ROOT / "tools" / "*.py"))]:
        text = Path(p).read_text()
        assert not re.search(r"(from|import)\s+(src\.)?checks\b|src/checks/\w+\.py\"\)", text), p


def test_bin_film_needs_no_check_by_name(monkeypatch):
    """M4: engine code reaches checks only through film_gate.load_checks, never one by name, so a check file renamed or
    taken out leaves bin/film working (it read FACE_COVER from face_hidden by name: with no checks it did not load)."""
    import sys
    sys.path.insert(0, str(ROOT / "bin"))
    import film_gate
    monkeypatch.setattr(film_gate, "load_checks", lambda *a, **k: {})
    mod = _film()
    assert callable(mod.picture_faults) and callable(mod.check_film)


def test_the_gate_help_lists_the_tiers_from_the_tiers_file(tmp_path, monkeypatch):
    """M8: the gate's stages are named in src/checks/_tiers.yaml only; `bin/film gate --help` prints them from it, so a
    tier added or renamed there shows in the help with no other edit."""
    import argparse
    import sys
    sys.path.insert(0, str(ROOT / "bin"))
    import film_gate
    rows = yaml.safe_load((ROOT / "src" / "checks" / "_tiers.yaml").read_text())
    rows.insert(-1, {"tier": "G9", "name": "sound check", "doc": "a tier added by the test", "checks": []})
    (tmp_path / "_tiers.yaml").write_text(yaml.safe_dump(rows))
    monkeypatch.setattr(film_gate, "CHECKS", tmp_path)
    ap = argparse.ArgumentParser()
    film_gate.add_parser(ap.add_subparsers())
    sub = next(a for a in ap._actions if isinstance(a, argparse._SubParsersAction))
    text = sub.choices["gate"].format_help() + " ".join(c.help or "" for c in sub._choices_actions)
    for r in rows:   # every gate stage is listed; a tier marked gate: false (judge) is a referee, never a gate stage
        if r["tier"] != "frame" and r.get("gate", True):
            assert f"{r['tier']} {r['name']}" in " ".join(text.split()), (r, text)
        else:
            assert f"{r['tier']} {r['name']}" not in " ".join(text.split()), (r, text)


def test_one_engine_list_feeds_the_gate_stamp_the_cache_key_and_impact(tmp_path, monkeypatch):
    """M7: src/load.yaml `engine:` is the one list of the files a film's result depends on. The gate's stamp changes with
    any of them (a schema change once left the stamp as it was: lint judges against the schema); the shared cache's code
    key covers every engine file under bin/ (bin/film_measure.py, whose JS measures the frames, was missing, so a change
    to it could serve stale measurements); tools/impact.py's engine folders are the same list's."""
    import shutil
    import sys
    sys.path.insert(0, str(ROOT / "bin"))
    sys.path.insert(0, str(ROOT / "tools"))
    import film_gate
    import filmcache
    import impact
    for d in ("bin", "schema", "src"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(film_gate, "ROOT", tmp_path)
    before = film_gate.engine_hash()
    (tmp_path / "schema" / "film.schema.json").write_text((tmp_path / "schema" / "film.schema.json").read_text() + "\n")
    assert film_gate.engine_hash() != before, "a schema change left the gate's stamp as it was"
    monkeypatch.setattr(filmcache, "CODE_FILES", filmcache.code_files(tmp_path))
    filmcache._CODE.clear()
    k0 = filmcache.code_key()
    (tmp_path / "bin" / "film_measure.py").write_text((tmp_path / "bin" / "film_measure.py").read_text() + "\n# changed\n")
    filmcache._CODE.clear()
    assert filmcache.code_key() != k0, "a change to the measuring code kept the cache's keys"
    globs = LOAD["engine"]
    assert set(impact.ENGINE) == {g.split("/")[0] + "/" for g in globs} | {"films/"}, impact.ENGINE


def test_which_kinds_have_a_face_is_the_kinds_own_flag(tmp_path):
    """(docs/gaps.md M9) PM.film.HAS_FACE, the kinds the edit judges as people (faces seen, backs of heads), is every kind
    defined with `face: true`, read from the registry: a film's own kind joins it without an edit to src/stage.js (it was
    the list ['human', 'robot'] there)."""
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("film_cli_modular", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_modular", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    plug = tmp_path / "sentry.js"
    plug.write_text("PM.define('kind', 'sentry', Object.assign({}, PM.get('kind', 'robot'), { doc: 'a test kind with a face', face: true }));\n"
                    "PM.define('kind', 'statue', Object.assign({}, PM.get('kind', 'human'), { doc: 'a test kind without one', face: false }));\n")
    html = fm.page_html("faces", fm.plugin_files([plug]), fm.load_library(), None, False)
    with fm.Page(html) as p:
        got = p.pg.evaluate("() => PM.film.HAS_FACE")
    assert sorted(got) == ["human", "robot", "sentry"], got


TAIL_JS = """() => { const d = PM.get('kind', 'cat'), look = PM.params(d, {}), out = [];
  const pts = d.tailLine({ x: 0, y: 0, h: 0, t: 0 }, look, { base: 3 });
  for (let k = 0; k < 16; k++){ const a = k * Math.PI / 8, v = [Math.cos(a), Math.sin(a), 0], w = [-Math.sin(a), Math.cos(a), 0];
    const q = pts.map(p => [p[0] * w[0] + p[1] * w[1], p[2]]), A = q[0], B = q[q.length - 1], L = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1e-6;
    out.push(Math.max(...q.map(p => Math.abs((B[0] - A[0]) * (A[1] - p[1]) - (A[0] - p[0]) * (B[1] - A[1])) / L)) / L); }
  return out; }"""


def test_a_cats_tail_reads_as_a_curve_from_every_side():
    """(docs/gaps.md G6) tea-time 21.1-22.0 s: the walking cat's tail, seen from the front, was a straight stick up from its
    back (it curled only in the plane of its spine). Its centre line, seen from 16 directions round it, bows at least 8% of
    its chord off straight from every one (it was 0 from the front and back)."""
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("film_cli_modular_tail", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_modular_tail", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    html = fm.page_html("tail", fm.plugin_files([]), fm.load_library(), None, False)
    with fm.Page(html) as p:
        bows = p.pg.evaluate(TAIL_JS)
    assert min(bows) >= .08, [round(b, 3) for b in bows]
