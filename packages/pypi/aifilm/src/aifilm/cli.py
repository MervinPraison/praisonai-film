"""Command line for local creators."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from . import __version__, new_project, render
from .project import worker


def doctor():
    from playwright.sync_api import Error, sync_playwright
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        encoders = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True)
        if "libx264 " not in encoders.stdout:
            ffmpeg = None
    print("FFmpeg:", ffmpeg or "install FFmpeg with libx264 (macOS: brew install ffmpeg; Ubuntu: sudo apt install ffmpeg libatomic1)")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            print("Chromium:", browser.version)
            browser.close()
    except Error:
        print("Chromium could not launch. Run python -m playwright install --only-shell chromium "
              "(Ubuntu: python -m playwright install --with-deps --only-shell chromium).", file=sys.stderr)
        return 1
    return 0 if ffmpeg else 1


def add_render_parser(sub):
    movie = sub.add_parser("render", help="render a local MP4 preview or gated full-size final")
    movie.add_argument("film", type=Path)
    movie.add_argument("--out", type=Path, required=True)
    movie.add_argument("--edit", default="cut")
    movie.add_argument("--style")
    movie.add_argument("--final", action="store_true")
    movie.add_argument("--overwrite", action="store_true")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aifilm", description="Create and revise a local animated film.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="check FFmpeg and launch the installed Chromium")
    new = sub.add_parser("new", help="create an editable film in a new directory")
    new.add_argument("directory", type=Path)
    add_render_parser(sub)
    sub.add_parser("style", help="list, scaffold or validate visual style packs")
    args_list = list(sys.argv[1:] if argv is None else argv)
    try:
        if args_list[:1] == ["style"]:
            worker("style", *args_list[1:])
            return 0
        args = parser.parse_args(args_list)
        if args.command == "doctor":
            return doctor()
        if args.command == "new":
            print(new_project(args.directory))
        else:
            print(render(args.film, args.out, edit=args.edit, style=args.style,
                         final=args.final, overwrite=args.overwrite))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"aifilm: {exc}\n")
    return 0
