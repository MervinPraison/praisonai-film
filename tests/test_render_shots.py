"""Modular render (docs/films.md "Modular render"): a range or a shot renders the same pixels a whole render does, the
shot cache skips unchanged shots, a camera change re-renders only its shot, the joined film equals the whole render,
hosts and encoders are plugin files, and shots spread over hosts by the text rule. Behaviour, measured on pixels."""
from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FILM = ROOT / "tests" / "films" / "shots.yaml"
FPS = 4
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not on PATH")


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_shots", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_shots", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()
from render import plugins, shots  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _one_browser():
    yield
    fm.close_browser()


def _px(path) -> str:
    from PIL import Image
    return hashlib.sha256(Image.open(path).convert("RGB").tobytes()).hexdigest()


def _pngs(page, d, *extra):
    subprocess.run([sys.executable, str(ROOT / "bin" / "render"), str(page), "--clip", "hand", "--fps", str(FPS),
                    "--png-dir", str(d), *extra], check=True, capture_output=True)
    return [_px(p) for p in sorted(Path(d).glob("f*.png"))]


def _copy_film(tmp_path, old=None, new=None) -> Path:
    text = FILM.read_text().replace("../../schema", str(ROOT / "schema"))
    if old:
        assert old in text
        text = text.replace(old, new)
    f = tmp_path / "shots.yaml"
    f.write_text(text)
    return f


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    pytest.importorskip("playwright.sync_api")
    d = tmp_path_factory.mktemp("built")
    film = fm.Film(FILM)
    page = fm.build(film, d / "page", quiet=True)
    whole = _pngs(page, d / "whole")
    return film, page, whole


def _decoded(mp4) -> list[str]:
    """Pixel hash of every decoded frame (rgb24)."""
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(mp4), "-f", "framemd5", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, text=True, check=True)
    return [ln.rsplit(",", 1)[1].strip() for ln in r.stdout.splitlines() if ln and not ln.startswith("#")]


def _local():
    """This machine as a host. On Linux it is not the reference machine for text, so the pixel tests (which compare
    this machine with itself) mark it as one."""
    h = plugins.load("hosts", "mac")
    h.platform = "darwin"
    return h


LINUX = sys.platform != "darwin"


def _renders(log: Path) -> list[str]:
    return log.read_text().split("\n")[:-1] if log.is_file() else []


# ---------- range render ----------
def test_a_frame_range_equals_the_same_frames_of_a_whole_render(built, tmp_path):
    film, page, whole = built
    assert len(whole) == 16
    part = _pngs(page, tmp_path / "part", "--frames", "5:11")
    assert part == whole[5:11]
    secs = _pngs(page, tmp_path / "secs", "--from", "1.25", "--to", "2.75")   # frames round(5) .. round(11)
    assert secs == whole[5:11]


def test_the_shot_plan_covers_every_frame_once_on_the_edit_cut_times(built):
    film, page, whole = built
    pl = shots.plan(fm, film, "hand", FPS, page=page)
    assert [(s["camera"], s["f0"], s["f1"]) for s in pl["shots"]] == [("wide", 0, 6), ("side", 6, 12), ("top", 12, 16)]
    assert pl["frames"] == len(whole)
    assert shots.first_frame(1.4, 4) == 6 and shots.first_frame(1.5, 4) == 6 and shots.first_frame(0.1, 24) == 3


# ---------- shot render, cache, change one camera ----------
def test_a_shot_render_equals_those_frames_and_a_cache_hit_renders_nothing(built, tmp_path, monkeypatch):
    film, page, whole = built
    log = tmp_path / "renders.log"
    monkeypatch.setenv("FILM_RENDER_LOG", str(log))
    pl = shots.plan(fm, film, "hand", FPS, page=page)
    host, enc = _local(), _PngKeep()
    s2 = shots.pick(pl, "2")
    done = shots.run(pl, tmp_path / "cache", [host], enc, only=[s2], log=lambda m: None)
    assert len(_renders(log)) == 1
    assert [_px(p) for p in sorted(Path(done[s2["id"]]["clip"]).glob("f*.png"))] == whole[6:12]
    again = shots.run(pl, tmp_path / "cache", [host], enc, only=[s2], log=lambda m: None)
    assert again[s2["id"]]["cached"] and len(_renders(log)) == 1          # the cache hit drew no frame


def test_changing_one_cameras_settings_re_renders_only_its_shot(built, tmp_path, monkeypatch):
    film, page, whole = built
    log = tmp_path / "renders.log"
    monkeypatch.setenv("FILM_RENDER_LOG", str(log))
    host, enc, cache = _local(), _PngKeep(), tmp_path / "cache"
    pl = shots.plan(fm, film, "hand", FPS, page=page)
    shots.run(pl, cache, [host], enc, log=lambda m: None)
    assert len(_renders(log)) == 3
    f2 = fm.Film(_copy_film(tmp_path, "top: {preset: master, yaw: 200}", "top: {preset: master, yaw: 250}"))
    page2 = fm.build(f2, tmp_path / "page2", quiet=True)
    pl2 = shots.plan(fm, f2, "hand", FPS, page=page2)
    assert [a["fingerprint"] == b["fingerprint"] for a, b in zip(pl["shots"], pl2["shots"])] == [True, True, False]
    done = shots.run(pl2, cache, [host], enc, log=lambda m: None)
    assert _renders(log)[3:] == ["hand 12:16"]                           # only the third shot, nothing else
    new3 = [_px(p) for p in sorted(Path(done[pl2["shots"][2]["id"]]["clip"]).glob("f*.png"))]
    assert new3 == _pngs(page2, tmp_path / "w2", "--frames", "12:16") != whole[12:16]


@needs_ffmpeg
def test_the_joined_film_equals_a_whole_render_frame_for_frame(built, tmp_path):
    film, page, whole = built
    out = tmp_path / "whole.mp4"
    subprocess.run([sys.executable, str(ROOT / "bin" / "render"), str(page), "--clip", "hand", "--fps", str(FPS), "--crf", "0",
                    "--out", str(out)], check=True, capture_output=True)
    res = shots.main_render(fm, film, "hand", tmp_path / "joined.mp4", FPS, 0, cache=tmp_path / "cache", hosts="mac",
                            preview=LINUX, log=lambda m: None)
    assert res["how"] == "copy" and res["frames"] == 16
    assert _decoded(tmp_path / "joined.mp4") == _decoded(out)            # crf 0: lossless, so pixels compare exactly
    clip = shots.main_render(fm, film, "hand", tmp_path / "s3.mp4", FPS, 0, shot="3", cache=tmp_path / "cache", hosts="mac",
                             preview=LINUX, log=lambda m: None)
    assert clip["done"]["03-top"]["cached"] and _decoded(tmp_path / "s3.mp4") == _decoded(out)[12:16]


# ---------- plugins ----------
class _PngKeep:
    """A frame encoder for tests: the 'clip' is the PNG folder itself (no ffmpeg, pixels kept exactly)."""
    name, ext = "pngkeep", ".d"

    def params(self):
        return {"keep": "png"}

    def encode(self, png_dir, fps, out):
        shutil.copytree(png_dir, out)


HOST_FILE = '''
from render.base import LocalHost
class Counting(LocalHost):
    platform = "darwin"   # counts as the reference machine, so every shot may go to it
    def render(self, page, clip, f0, f1, fps, size, dest):
        open(__file__ + ".calls", "a").write(f"{f0}:{f1}\\n")
        super().render(page, clip, f0, f1, fps, size, dest)
def plugin(opts):
    return Counting(workers=1)
'''
ENC_FILE = '''
import shutil, zipfile
from pathlib import Path
from render.base import FrameEncoder
class Zip(FrameEncoder):
    ext = ".zip"
    def params(self): return {"zip": 1}
    def encode(self, png_dir, fps, out):
        with zipfile.ZipFile(out, "w") as z:
            for p in sorted(Path(png_dir).glob("f*.png")): z.write(p, p.name)
def plugin(opts):
    return Zip()
'''


def test_a_new_host_or_encoder_file_is_picked_up_with_no_core_edit(built, tmp_path, monkeypatch):
    import zipfile
    film, page, whole = built
    (tmp_path / "plug" / "hosts").mkdir(parents=True)
    (tmp_path / "plug" / "encoders").mkdir()
    (tmp_path / "plug" / "hosts" / "counting.py").write_text(HOST_FILE)
    (tmp_path / "plug" / "encoders" / "pngzip.py").write_text(ENC_FILE)
    monkeypatch.setenv("FILM_RENDER_PLUGINS", str(tmp_path / "plug"))
    assert {"mac", "dgxspark", "massedcomputemain", "counting"} <= set(plugins.find("hosts"))
    assert {"x264", "concat", "pngzip"} <= set(plugins.find("encoders"))
    res = shots.main_render(fm, film, "hand", tmp_path / "s1.zip", FPS, 16, shot="1", cache=tmp_path / "cache",
                            hosts="counting", encoder_name="pngzip", log=lambda m: None)
    assert (tmp_path / "plug" / "hosts" / "counting.py.calls").read_text() == "0:6\n"
    with zipfile.ZipFile(tmp_path / "s1.zip") as z:
        assert len(z.namelist()) == 6
        z.extractall(tmp_path / "unz")
    assert [_px(p) for p in sorted((tmp_path / "unz").glob("f*.png"))] == whole[0:6]
    assert res["done"]["01-wide"]["host"] == "counting"
    with pytest.raises(ValueError, match="no hosts 'nope'|no host 'nope'"):
        plugins.load("hosts", "nope")


# ---------- spreading over hosts (no browser: fake hosts) ----------
from render.base import Host  # noqa: E402


class _FakeHost(Host):            # final_text() is the real rule (render/base.py), only render() is faked
    def __init__(self, name, platform, fail=False):
        self.name, self.platform, self.workers, self.fail, self.got = name, platform, 1, fail, []

    def available(self):
        return None

    def render(self, page, clip, f0, f1, fps, size, dest):
        if self.fail:
            raise RuntimeError("host down")
        self.got.append((f0, f1))
        Path(dest).mkdir(parents=True)
        for i in range(f1 - f0):
            (Path(dest) / f"f{i:05d}.png").write_bytes(b"x")


def _fake_plan(texts):
    sh, f = [], 0
    for i, t in enumerate(texts):
        sh.append({"index": i + 1, "id": f"{i + 1:02d}-c", "camera": "c", "f0": f, "f1": f + 3, "frames": 3,
                   "fingerprint": f"fp{i}", "text": t, "start": f / 4, "end": (f + 3) / 4})
        f += 3
    return {"film": "x", "edit": "cut", "fps": 4, "size": "8x8", "frames": f, "page": "p.html", "shots": sh}


def test_linux_hosts_draw_shots_with_text_as_final_and_no_mac_is_added(tmp_path, monkeypatch):
    """Since the bundled fonts, text on Linux is within the pixel tolerance of the Mac (test_package.py
    test_text_frames_match_the_mac_reference): a final render sends Linux every shot, text too, and never adds the Mac."""
    monkeypatch.delenv("FILM_TEXT_ON_MAC", raising=False)
    real_load = plugins.load
    monkeypatch.setattr(plugins, "load", lambda kind, name, *a: pytest.fail("the Mac was added") if (kind, name) == ("hosts", "mac")
                        else real_load(kind, name, *a))
    pl = _fake_plan([True, False, True, False, True])
    lin, logs = _FakeHost("lin", "linux"), []
    done = shots.run(pl, tmp_path / "c", [lin], _PngKeep(), log=logs.append)
    assert len(done) == 5 and all(d["host"] == "lin" for d in done.values())
    assert sorted(f0 // 3 for f0, _ in lin.got) == [0, 1, 2, 3, 4]               # the shots with text too
    assert not any("host mac" in m for m in logs)
    assert not any("PREVIEW" in m for m in shots.limits(pl, done))
    assert shots.cached_clip(tmp_path / "c", pl["shots"][0], ".d", preview=False) is not None   # a Linux clip with text is final
    monkeypatch.setenv("FILM_TEXT_ON_MAC", "1")                                   # the flag brings the old rule back
    assert shots.cached_clip(tmp_path / "c", pl["shots"][0], ".d", preview=False) is None
    assert not lin.final_text() and _FakeHost("m", "darwin").final_text()


def test_linux_hosts_get_only_shots_without_text_unless_preview(tmp_path, monkeypatch):
    monkeypatch.setenv("FILM_TEXT_ON_MAC", "1")       # the old rule, kept behind a flag
    pl = _fake_plan([True, False, True, False, False])
    mac, lin = _FakeHost("mac", "darwin"), _FakeHost("lin", "linux")
    done = shots.run(pl, tmp_path / "c", [mac, lin], _PngKeep(), log=lambda m: None)
    assert len(done) == 5
    assert all(not pl["shots"][f0 // 3]["text"] for f0, _ in lin.got)          # never a shot with text on Linux
    assert {f0 // 3 for f0, _ in mac.got} >= {0, 2}
    lim = shots.limits(pl, done)
    assert not any("PREVIEW" in m for m in lim)
    pl2 = _fake_plan([True])
    pl2["shots"][0]["fingerprint"] = "other"
    lin2 = _FakeHost("lin", "linux")
    d2 = shots.run(pl2, tmp_path / "c", [lin2], _PngKeep(), preview=True, log=lambda m: None)
    assert lin2.got == [(0, 3)] and any("PREVIEW" in m for m in shots.limits(pl2, d2))
    assert shots.cached_clip(tmp_path / "c", pl2["shots"][0], ".d", preview=False) is None   # a preview never counts as final


def test_a_shot_no_host_may_draw_is_reported_not_dropped(tmp_path, monkeypatch):
    monkeypatch.setenv("FILM_TEXT_ON_MAC", "1")
    pl = _fake_plan([True, False])
    with pytest.raises(RuntimeError, match="01-c.*text"):
        shots.run(pl, tmp_path / "c", [_FakeHost("lin", "linux")], _PngKeep(), log=lambda m: None, add_reference=False)


def test_a_failed_remote_shot_is_rendered_by_another_host(tmp_path):
    pl = _fake_plan([False, False, False])
    mac, dead = _FakeHost("mac", "darwin"), _FakeHost("dead", "linux", fail=True)
    done = shots.run(pl, tmp_path / "c", [dead, mac], _PngKeep(), log=lambda m: None)
    assert len(done) == 3 and all(d["host"] == "mac" for d in done.values())


def test_a_shot_with_text_that_fails_on_one_linux_host_goes_to_another(tmp_path, monkeypatch):
    monkeypatch.delenv("FILM_TEXT_ON_MAC", raising=False)
    pl = _fake_plan([True, True])
    dead, lin = _FakeHost("dead", "linux", fail=True), _FakeHost("lin", "linux")
    lin.workers = 0                               # one thread each; dead's thread starts first
    done = shots.run(pl, tmp_path / "c", [dead, lin], _PngKeep(), log=lambda m: None, add_reference=False)
    assert len(done) == 2 and all(d["host"] == "lin" for d in done.values())


def test_json_plan_names_every_field(built, capsys):
    film, page, whole = built
    pl = shots.plan(fm, film, "hand", FPS, page=page)
    s = json.loads(json.dumps(pl))["shots"][0]
    assert set(s) >= {"index", "id", "camera", "start", "end", "f0", "f1", "frames", "fingerprint"}


def test_an_unchanged_film_reuses_its_page_and_a_changed_one_is_checked_again(tmp_path, monkeypatch):
    calls = []
    real = fm.build

    def counting(film, out, quiet=False):
        calls.append(film.path)
        return real(film, out, quiet)

    monkeypatch.setattr(fm, "build", counting)
    f = _copy_film(tmp_path)
    monkeypatch.setattr(fm, "work_dir", lambda film: tmp_path / "work")
    a = shots.built_page(fm, fm.Film(f))
    b = shots.built_page(fm, fm.Film(f))
    assert a == b and len(calls) == 1                                   # the second time: no check, no build
    f.write_text(f.read_text().replace("yaw: 200", "yaw: 210"))
    shots.built_page(fm, fm.Film(f))
    assert len(calls) == 2
