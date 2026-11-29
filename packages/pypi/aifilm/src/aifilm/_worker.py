"""Run the checkout-compatible engine in its own process and Python module namespace."""
import argparse
import runpy
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aifilm.cli import add_render_parser


def render(fm, args):
    from render import plugins
    import film_chromium

    film = fm.Film(args.film, style_override=args.style)
    manifest = fm.prepare_audio_for_film(film, cli_audio=getattr(args, "audio", None), no_audio=getattr(args, "no_audio", False))
    if args.final:
        report = fm.gate.run(fm, film.path, edit=args.edit, style=args.style, stamp=False)
        if not report["ok"]:
            raise fm.FilmError(f"Final render stopped at {report['stopped']}")
    fps = 24 if args.final else 12
    rendered_seconds = [None]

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
        rendered_seconds[0] = float(seconds)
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
    _, problems, _, steps = fm.check_film(film, cat=registry, measure=args.final, on_valid_page=encode)
    if problems:
        raise fm.FilmError("\n".join(problems))
    if manifest:
        try:
            fm.audio_mod.mux_audio(Path(args.out), Path(args.out), manifest, steps, total_duration=rendered_seconds[0])
        except fm.audio_mod.AudioError as exc:
            raise fm.FilmError(f"audio: {exc}") from None


def main():
    root = Path(sys.argv[1])
    engine = runpy.run_path(str(root / "bin/film"))
    fm = engine["_Here"]()
    parser = argparse.ArgumentParser(prog="aifilm")
    sub = parser.add_subparsers(dest="command", required=True)
    fm.style_cli.add_parser(sub, creator=True)
    fm.audio_mod.cli.add_parser(sub)
    add_render_parser(sub)
    args = parser.parse_args(sys.argv[2:])
    from playwright.sync_api import Error
    try:
        if args.command == "style":
            return fm.style_cli.cmd(fm, args)
        if args.command == "audio":
            return fm.audio_mod.cli.cmd(args)
        render(fm, args)
        return 0
    except Error as exc:
        print(f"Chromium: {str(exc).splitlines()[0]}. Run aifilm doctor.", file=sys.stderr)
        return 1
    except (fm.FilmError, fm.audio_mod.AudioError, OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        fm.close_browser()


if __name__ == "__main__":
    sys.exit(main())
