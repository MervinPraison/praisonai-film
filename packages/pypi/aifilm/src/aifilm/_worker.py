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
        report = fm.gate.run(
            fm,
            film.path,
            edit=args.edit,
            style=args.style,
            stamp=False,
            step_durations=manifest["step_durations"] if manifest else None,
        )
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
    import json
    import os

    root = Path(sys.argv[1])
    engine = runpy.run_path(str(root / "bin/film"))
    fm = engine["_Here"]()
    parser = argparse.ArgumentParser(prog="aifilm")
    sub = parser.add_subparsers(dest="command", required=True)
    fm.style_cli.add_parser(sub, creator=True)
    fm.audio_mod.cli.add_parser(sub)
    add_render_parser(sub)
    p_check = sub.add_parser("check", help="validate film.yaml without rendering")
    p_check.add_argument("film", type=Path)
    p_check.add_argument("--style")
    p_check.add_argument("--explain-edit", action="store_true")
    p_list = sub.add_parser("list", help="list all built-in sets, props, characters, actions, cameras, and styles")
    p_list.add_argument("--json", action="store_true")
    p_expand = sub.add_parser("expand", help="expand a film and its generated set to plain YAML")
    p_expand.add_argument("film", type=Path)
    p_fs = sub.add_parser("from-script", help="convert a Fountain (.fountain) screenplay to film.yaml")
    p_fs.add_argument("script", type=Path)
    p_fs.add_argument("--out", type=Path)

    args = parser.parse_args(sys.argv[2:])
    from playwright.sync_api import Error
    try:
        if args.command == "style":
            return fm.style_cli.cmd(fm, args)
        if args.command == "audio":
            return fm.audio_mod.cli.cmd(args)
        if args.command == "list":
            cat, lib, packs = fm.catalog(), fm.load_library(), fm.discover_styles(repo_root=fm.ROOT)
            if args.json:
                print(json.dumps({"plugins": cat, "library": lib, "styles": {k: {"source": v.source, "version": v.version, "doc": v.doc, "extends": v.extends} for k, v in packs.items()}}, indent=1, default=str))
                return 0
            for t, items in cat.items():
                print(f"{fm.TYPES.get(t, t + 's')} ({len(items)})")
                for it in items:
                    print(f"  {it['name']:<16} {it['doc']}")
            if packs:
                print(f"style packs ({len(packs)})")
                for n, pk in sorted(packs.items()):
                    print(f"  {n:<22} ({pk.source}) {pk.doc}")
            for line in fm._worlds().list_lines(film_plugins=None):
                print(line)
            for kind, items in lib.items():
                print(f"library/{kind} ({len(items)})")
                for n, v in items.items():
                    print(f"  {n:<16} {(v or {}).get('doc', '')}")
            return 0
        if args.command == "from-script":
            text = fm._worlds().from_script(args.script.read_text(), fm.load_library(), args.script.stem)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(text, encoding="utf-8")
                try:
                    shown = os.path.relpath(args.out, Path.cwd())
                except ValueError:
                    shown = str(args.out)
                print(f"wrote {shown}: run `aifilm check {args.out}` then fix any TODO")
            else:
                print(text, end="")
            return 0
        if args.command == "check":
            film = fm.Film(args.film, style_override=args.style)
            _, probs, ex, steps = fm.check_film(film, explain=args.explain_edit)
            if probs:
                raise fm.FilmError("\n".join(probs) + f"\n{len(probs)} problem{'s' * (len(probs) != 1)}")
            own = list(film.data.get("cameras") or {})
            print(f"{film.rel}: ok ({film.duration:.1f} s, {len(steps)} steps; cameras {', '.join(own) or 'none'}"
                  f" (+{len(film.cams) - len(own)} made for the automatic edit); edits {', '.join(film.edits)})")
            if args.explain_edit:
                fm.print_explain(ex)
            return 0
        if args.command == "expand":
            film = fm.Film(args.film)
            text, probs = fm._worlds().expanded_yaml(film)
            for m in probs:
                print(m, file=sys.stderr)
            print(text, end="")
            return 1 if probs else 0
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
