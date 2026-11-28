"""The shared film cache's keys cover every input that can change a result, and nothing else (docs/gaps.md CK1-CK3).

Two copies of the repo in other folders, measured one after the other into ONE cache folder (as two checkouts on one
host share ~/film-check/film-cache): a copy whose one plugin file differs gets its own cut (the same as with the edit
cache off), never the other copy's; a copy with the same files at another path reads the first copy's stored edit
(the key was the checkout's path too, so a remote run's new folder never hit the host's shared cache: CK1)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = ("bin", "src", "praisonai_motion", "styles", "library", "schema", "fonts")

_CUT = r'''
import importlib.util, json, sys
from importlib.machinery import SourceFileLoader
from pathlib import Path
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "bin"))
loader = SourceFileLoader("film_cut_ck", str(root / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cut_ck", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)
assert Path(fm.cache.__file__).resolve().parents[1] == root, "filmcache came from another checkout"
film = fm.Film(root / "films" / sys.argv[2])
sp, probs, ex, _ = fm.check_film(film, measure=False)
print(json.dumps({"edits": sp.get("edits"), "shots": {k: [[s["t0"], s["camera"]] for s in v] for k, v in ex.items()},
                  "problems": probs, "stats": fm.cache.STATS}))
'''


def _copy(dst: Path, film: str) -> Path:
    for d in COPY:
        shutil.copytree(ROOT / d, dst / d, ignore=shutil.ignore_patterns("__pycache__"))
    (dst / "films").mkdir()
    shutil.copy(ROOT / "films" / film, dst / "films" / film)
    return dst


def _cut(root: Path, film: str, cache: Path, script: Path, **env) -> dict:
    import os
    e = {k: v for k, v in os.environ.items() if not k.startswith("FILM_")}
    e.update(FILM_CACHE="1", FILM_CACHE_DIR=str(cache), **env)
    r = subprocess.run([sys.executable, str(script), str(root), film], capture_output=True, text=True, env=e, timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_two_checkouts_sharing_one_cache_each_get_their_own_cut_and_equal_files_share_it(tmp_path):
    film = "demo-life.yaml"
    script = tmp_path / "cut.py"
    script.write_text(_CUT)
    cache = tmp_path / "cache"
    a = _copy(tmp_path / "a", film)
    b = _copy(tmp_path / "b", film)
    edit = b / "src" / "edit.js"
    old = "min_shot: 1.6, establish"
    assert edit.read_text().count(old) == 1, "src/edit.js's defaults moved: update the test"
    edit.write_text(edit.read_text().replace(old, "min_shot: 3.2, establish"))   # one plugin file differs (it cuts demo-life otherwise)

    ra = _cut(a, film, cache, script)
    assert ra["problems"] == [] and ra["stats"]["hit"] == 0
    rb = _cut(b, film, cache, script)                                   # after a, into the same cache folder
    rb_off = _cut(b, film, tmp_path / "cache-off", script, FILM_EDIT_CACHE="0")
    assert rb["edits"] == rb_off["edits"] and rb["shots"] == rb_off["shots"], "b with the cache differs from b without it"
    assert rb["shots"] != ra["shots"], "b (one plugin changed) was given a's cut"

    c = tmp_path / "elsewhere" / "c"                                    # a's files at another path: a's stored cut
    _copy(c, film)
    rc = _cut(c, film, cache, script)
    assert rc["stats"]["hit"] >= 1, "the same files at another path missed the cache (the key held the checkout's path)"
    assert rc["edits"] == ra["edits"] and rc["shots"] == ra["shots"]
    rc_verify = _cut(c, film, cache, script, FILM_CACHE_VERIFY="1")     # every hit recomputed and compared
    assert rc_verify["shots"] == ra["shots"]


def test_every_data_file_and_plugin_is_in_the_page_key(tmp_path):
    """The key is the page the browser runs: a changed library data file (library/edit/weights.yaml) or a new plugin
    file (a new src/rules/*.js) is a new key; the checkout's path is not."""
    sys.path.insert(0, str(ROOT / "bin"))
    from test_film import fm  # noqa: F401  (the module bin/film, loaded once)
    import importlib.util
    from importlib.machinery import SourceFileLoader

    def load(root):
        loader = SourceFileLoader(f"film_ck_{root.name}", str(root / "bin" / "film"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        m = importlib.util.module_from_spec(spec)
        loader.exec_module(m)
        return m

    def page(m, root):
        film = m.Film(root / "films" / "demo-life.yaml")
        return m.portable(m.page_html("k", m.plugin_files(film.plugins), film.library, film.expand(), True))

    film = "demo-life.yaml"
    base = _copy(tmp_path / "base", film)
    same = _copy(tmp_path / "x" / "same", film)
    data = _copy(tmp_path / "data", film)
    w = data / "library" / "edit" / "weights.yaml"
    w.write_text(w.read_text().replace("weight: 20}", "weight: 21}", 1))
    plug = _copy(tmp_path / "plug", film)
    (plug / "src" / "rules" / "zz_ck_probe.js").write_text("/* a new rule plugin file */\n")
    keys = {n: page(load(r), r) for n, r in (("base", base), ("same", same), ("data", data), ("plug", plug))}
    assert keys["same"] == keys["base"]
    assert keys["data"] != keys["base"], "a changed library data file is not in the key"
    assert keys["plug"] != keys["base"], "a new plugin file is not in the key"


def test_the_measured_cut_key_holds_the_browser(monkeypatch, tmp_path):
    """measure_paper reads rendered pixels: its key holds the machine and Chromium, as the frame keys do (CK2)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_film import fm
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.delenv("FILM_CACHE_VERIFY", raising=False)
    calls = []
    monkeypatch.setattr(fm, "_measure_paper", lambda film, spec, size, rounds=10: calls.append(1) or setattr(film, "paper_px", {}))
    film = fm.Film(ROOT / "films" / "demo-cams.yaml")
    for bid in ("Linux-x86_64-chromium-1", "Linux-x86_64-chromium-1", "Linux-x86_64-chromium-2"):
        monkeypatch.setattr(fm, "_browser_id", lambda bid=bid: bid)
        fm._MEASURED.clear()
        fm.measure_paper(film, film.expand(), (480, 270))
    assert len(calls) == 2, f"measured {len(calls)} times for two browsers (want 2: the second asked the first's key)"


def test_disk_cache_preserves_edit_order_for_page_fingerprints(film_cache):
    import json
    edit = {"style": "classic", "auto": True, "seed": 1}
    film_cache.put_json("measure_paper", "1234", edit)
    assert json.dumps(film_cache.get_json("measure_paper", "1234")) == json.dumps(edit)
