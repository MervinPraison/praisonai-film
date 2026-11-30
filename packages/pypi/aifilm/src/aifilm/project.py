"""User-owned projects and isolated calls into the shared Film renderer."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


PACKAGE = Path(__file__).resolve().parent


class FilmError(RuntimeError):
    """A creator operation failed in the isolated renderer."""


def resources() -> Path:
    installed = PACKAGE / "resources"
    if installed.is_dir():
        return installed
    checkout = PACKAGE.parents[4]
    if (checkout / "src/load.yaml").is_file():
        return checkout
    raise FileNotFoundError("Film runtime is missing. Reinstall a complete aifilm wheel.")


def new_project(directory: str | Path) -> Path:
    """Create a portable starter in a new directory, preserving existing projects."""
    directory = Path(directory)
    schema = resources() / "schema/film.schema.json"
    directory.mkdir(parents=True, exist_ok=False)
    try:
        shutil.copyfile(schema, directory / "film.schema.json")
        shutil.copyfile(PACKAGE / "starter.yaml", directory / "film.yaml")
    except OSError:
        for name in ("film.schema.json", "film.yaml"):
            (directory / name).unlink(missing_ok=True)
        directory.rmdir()
        raise
    return directory / "film.yaml"


def worker(*args: str) -> None:
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    base = Path(env.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    env.setdefault("FILM_CACHE_DIR", str(base / "aifilm"))
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-X", "utf8", str(PACKAGE / "_worker.py"), str(resources()), *args],
        env=env,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        raise FilmError(result.stderr.strip() or f"Film worker exited with status {result.returncode}")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)


def check(film: str | Path, *, style: str | None = None) -> None:
    """Validate film.yaml syntax, staging, cameras, and audio paths without rendering."""
    film_path = Path(film).resolve(strict=True)
    options = ["--style", style] if style else []
    worker("check", str(film_path), *options)


def from_script(script: str | Path, output: str | Path | None = None) -> Path | None:
    """Convert a Fountain (.fountain) screenplay to film.yaml."""
    script_path = Path(script).resolve(strict=True)
    if output is not None:
        out_path = Path(output)
        worker("from-script", str(script_path), "--out", str(out_path))
        return out_path
    worker("from-script", str(script_path))
    return None


def render(film: str | Path, output: str | Path, *, style: str | None = None,
           edit: str = "cut", audio: str | bool | None = None, no_audio: bool = False,
           final: bool = False, overwrite: bool = False) -> Path:
    """Render a validated preview or quality-gated final. Publish the output atomically."""
    film, output = Path(film).resolve(strict=True), Path(output)
    if output.suffix.lower() != ".mp4":
        raise ValueError("Choose an output file ending in .mp4")
    if output.exists() and not overwrite:
        raise FileExistsError(f"{output} already exists. Choose another path or use --overwrite.")
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("FFmpeg is missing. Run aifilm doctor for setup instructions.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".aifilm-", dir=output.parent) as tmp:
        candidate = Path(tmp) / "render.mp4"
        options = ["--style", style] if style else []
        if no_audio:
            options.append("--no-audio")
        elif audio is True:
            options.append("--audio")
        elif isinstance(audio, str) and audio.strip():
            options += ["--audio", audio.strip()]
        if final:
            options.append("--final")
        worker("render", str(film), "--out", str(candidate), "--edit", edit, *options)
        if overwrite:
            os.replace(candidate, output)
        else:
            try:
                os.link(candidate, output)  # atomic create, even when another render finishes first
            except FileExistsError:
                raise
            except OSError:
                if output.exists():
                    raise FileExistsError(f"{output} already exists. Choose another path or use --overwrite.") from None
                os.replace(candidate, output)
    return output
