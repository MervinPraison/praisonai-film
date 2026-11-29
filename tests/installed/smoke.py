"""Run with the installed candidate's Python, from any directory. Requires pip, FFmpeg and Chromium."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time


CLI = str(Path(sys.executable).parent / "aifilm")


def run(*args, ok=True):
    result = subprocess.run(args, capture_output=True, text=True, timeout=240)
    assert (result.returncode == 0) == ok, (args, result.stdout[-1600:], result.stderr[-1600:])
    return result.stdout + result.stderr


def probe(movie):
    data = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,nb_frames,codec_name", "-of", "json", movie))
    stream, = data["streams"]
    return stream["codec_name"], stream["width"], stream["height"], int(stream["nb_frames"])


def first_frame(movie):
    return run("ffmpeg", "-v", "error", "-i", movie, "-frames:v", "1", "-f", "md5", "-")


@contextmanager
def read_only_assets():
    from aifilm.project import PACKAGE
    assets = PACKAGE / "resources"
    assert assets.is_dir(), "Run this test against an installed archive"
    modes = {p: p.stat().st_mode for p in [assets, *assets.rglob("*")]}
    try:
        for p, mode in modes.items():
            p.chmod(mode & ~0o222)
        yield
        assert set(assets.rglob("*")) == set(modes) - {assets}
    finally:
        for p, mode in modes.items():
            p.chmod(mode)


def smoke():
    start = time.monotonic()
    run(CLI, "doctor")
    run(CLI, "new", "hello")
    run(CLI, "new", "hello", ok=False)
    folder = Path("relocated project")
    Path("hello").rename(folder)
    yaml = folder / "film.yaml"
    starter = yaml.read_text()
    assert "./film.schema.json" in starter and "file:///" not in starter
    builtins = {r["name"] for r in json.loads(run(CLI, "style", "list", "--json")) if r["source"] == "builtin"}
    assert {"blueprint_ink", "clean_vector", "realistic", "riso_print", "storybook_watercolor", "studio_ink"} <= builtins
    base = [CLI, "render", str(yaml)]
    run(*base, "--out", "first.mp4")
    assert probe("first.mp4") == ("h264", 640, 360, 24)
    print(f"First preview ready after {time.monotonic() - start:.1f}s (including doctor and style list)", flush=True)
    run(*base, "--out", "first.mp4", ok=False)
    yaml.write_text(starter.replace("Hello from Film", "Second take"))
    run(*base, "--out", "revision.mp4")
    assert first_frame("first.mp4") != first_frame("revision.mp4")
    saved = hashlib.sha256(Path("revision.mp4").read_bytes()).digest()
    run(*base, "--edit", "missing-edit", "--out", "revision.mp4", "--overwrite", ok=False)
    assert hashlib.sha256(Path("revision.mp4").read_bytes()).digest() == saved
    yaml.write_text("title: Broken map\ncast: [wrong]\n")
    message = run(*base, "--out", "revision.mp4", "--overwrite", ok=False)
    assert "film.yaml:2: cast must be a mapping" in message and "Traceback" not in message
    assert hashlib.sha256(Path("revision.mp4").read_bytes()).digest() == saved
    yaml.write_text(starter)

    run(CLI, "style", "new", "guest_ink", "--package", "--doc", 'Palette: "Blue"')
    pack = Path("praisonai-motion-style-guest-ink")
    run(sys.executable, "-m", "pip", "install", "--disable-pip-version-check", str(pack.resolve()))
    shutil.rmtree(pack)
    assert any(r["name"] == "guest_ink" and r["source"] == "entry_point"
               for r in json.loads(run(CLI, "style", "list", "--json")))
    run(CLI, "style", "validate", "guest_ink", "--film", str(yaml))
    run(*base, "--style", "guest_ink", "--out", "guest.mp4")
    assert first_frame("first.mp4") != first_frame("guest.mp4")

    run(CLI, "style", "new", "bad_version", "--out", str(folder))
    manifest = folder / "bad_version/style.yaml"
    manifest.write_text(manifest.read_text().replace("api_version: 1", "api_version: 999"))
    assert "unsupported api_version" in run(*base, "--style", "./bad_version", "--out", "bad.mp4", ok=False)
    assert not Path("bad.mp4").exists()
    with subprocess.Popen([*base, "--out", "revision.mp4", "--overwrite"], start_new_session=True,
                          stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL) as job:
        for _ in range(100):
            if list(Path.cwd().glob(".aifilm-*")):
                break
            time.sleep(0.05)
        os.killpg(job.pid, signal.SIGINT)
        assert job.wait(timeout=20) != 0
    assert hashlib.sha256(Path("revision.mp4").read_bytes()).digest() == saved

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(run, *base, "--out", "final.mp4", "--final"),
                pool.submit(run, *base, "--out", "revision.mp4", "--overwrite")]
        for job in jobs:
            job.result()
    assert probe("final.mp4") == ("h264", 1920, 1080, 48)
    assert first_frame("revision.mp4") == first_frame("first.mp4")
    print("Installed creator, revision, extension, concurrency, retry and final-render checks passed", flush=True)


if __name__ == "__main__":
    before = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="film-user-") as tmp:
        try:
            os.chdir(tmp)
            os.environ["FILM_CACHE_DIR"] = str(Path(tmp) / "cache")
            with read_only_assets():
                smoke()
        finally:
            os.chdir(before)
