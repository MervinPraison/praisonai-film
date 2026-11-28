"""Run the checkout-compatible engine in its own process and Python module namespace."""
import argparse
import runpy
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from aifilm.cli import add_render_parser


def render(fm, args):
    from render import plugins
    import film_chromium

    film = fm.Film(args.film, style_override=args.style)
    if args.final:
        report = fm.gate.run(fm, film.path, edit=args.edit, style=args.style, stamp=False)
        if not report["ok"]:
            raise fm.FilmError(f"Final render stopped at {report['stopped']}")
    fps = 24 if args.final else 12

    def encode(page, spec, edits, cameras):
        if args.edit not in edits and not (args.edit.startswith("cam:") and args.edit[4:] in cameras):
            raise fm.FilmError(f"Unknown edit {args.edit!r}. Available edits: {', '.join(edits)}")
        width, height = fm.SIZES.get(str(spec.get("size", "16x9")), fm.SIZES["16x9"])
        if not args.final:
            width, height = width // 3, height // 3
        page.pg.set_viewport_size({"width": width, "height": height})
        if page.pg.evaluate(film_chromium.FONTS_FAILED_JS):
            raise fm.FilmError("Bundled fonts could not load")
        seconds = page.pg.evaluate("name => window.__seek(name, 0)", args.edit)
        count = round(seconds * fps)
        if count < 1:
            raise fm.FilmError("The edit has no frames")
        with TemporaryDirectory() as frames:
            film_chromium.capture_frames(page.pg, args.edit, fps, 0, count, frames)
            problems = page.pg.evaluate("() => document.documentElement.dataset.errors || ''")
            if problems or page.errors:
                raise fm.FilmError(f"Frame render failed: {problems or page.errors}")
            plugins.load("encoders", "x264").encode(frames, fps, args.out)

    registry = fm.catalog(film.plugins, reuse_builtin=True)
    _, problems, _, _ = fm.check_film(film, cat=registry, measure=args.final, on_valid_page=encode)
    if problems:
        raise fm.FilmError("\n".join(problems))


def main():
    root = Path(sys.argv[1])
    engine = runpy.run_path(str(root / "bin/film"))
    fm = engine["_Here"]()
    parser = argparse.ArgumentParser(prog="aifilm")
    sub = parser.add_subparsers(dest="command", required=True)
    fm.style_cli.add_parser(sub, creator=True)
    add_render_parser(sub)
    args = parser.parse_args(sys.argv[2:])
    from playwright.sync_api import Error
    try:
        if args.command == "style":
            return fm.style_cli.cmd(fm, args)
        render(fm, args)
        return 0
    except Error as exc:
        print(f"Chromium: {str(exc).splitlines()[0]}. Run aifilm doctor.", file=sys.stderr)
        return 1
    except (fm.FilmError, OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        fm.close_browser()


if __name__ == "__main__":
    sys.exit(main())
