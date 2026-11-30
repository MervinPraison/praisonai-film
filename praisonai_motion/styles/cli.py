"""CLI subcommands for `bin/film style`: list, new [--package], validate, preview."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from .loader import (
    ENTRY_POINT_GROUP,
    SUPPORTED_API_VERSION,
    StylePackError,
    discover_styles,
    inline_all_styles_bundle,
    load_pack,
    resolve_style,
    resolve_style_chain,
)

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")

_STYLE_YAML_TMPL = """name: {name}
api_version: {api_version}
version: 0.1.0
author: {author}
doc: {doc}
{extends_line}entry: style.js
css: style.css
"""

_STYLE_JS_TMPL = """/* Style Pack: {name}
   Implements the 6-slot praisonai-motion style contract (docs/styles.md):
     material (shade, matOf), draw (fill, face, ink, hullInk, shadow),
     surface (filterId, defs, ink, shadow, css, background),
     frame (state, svg, after, canvas, canvasMode),
     chrome (css, bubble, caption),
     gate (skin_warmth, face_contrast_min, bubble_tail, night_room_light).
   Raw core.js primitives are available directly (style.js is never wrapped) and on PM.draw.core. */
(function(){{
  PM.define('style', {name!r}, {{
    doc: {doc!r},
    api_version: {api_version},
    {extends_js}params: {{ line_weight: 0.85 }},
    types: {{ line_weight: 'number' }},
    material: {{
      shade(n, m, inner, sctx){{
        return inner ? toneI(n, m) : tone(n, m);
      }},
    }},
    draw: {{
      ink(d, w, col, meta, sctx){{
        if (col) return `<path d="${{d}}" fill="none" stroke="${{col}}" stroke-width="${{w}}" stroke-linejoin="round" stroke-linecap="round"/>`;
        const lw = sctx.params.line_weight != null ? sctx.params.line_weight : 0.85;
        if (lw <= 0) return '';
        return `<path d="${{d}}" fill="none" stroke="${{sctx.style.inkColor}}" stroke-width="${{(w * lw).toFixed(3)}}" stroke-linejoin="round" stroke-linecap="round"/>`;
      }},
    }},
    surface: {{
      filterId: null,
      ink: '#1e2430',
      shadow: '#2b3856',
    }},
    gate: {{
      skin_warmth: 'default',
      face_contrast_min: 1.1,
      bubble_tail: 'default',
      night_room_light: 'default',
    }},
  }});
}})();
"""

_STYLE_CSS_TMPL = """/* Custom CSS for style pack '{name}' (inlined into film HTML; never use !important on html/body background) */
html, body {{
  background: #f5f3ee;
}}
"""

_README_TMPL = """# {name} — praisonai-motion Style Pack

Use directly by path:

```bash
bin/film check films/tea-time.yaml --style ./{name}
bin/film gate films/tea-time.yaml --style ./{name}
bin/film style validate ./{name}
bin/film style preview ./{name}
```

Or copy into `~/.praisonai-motion/styles/{name}/` (or `$PRAISONAI_MOTION_STYLES`) and reference by name:

```yaml
style: {name}
```
"""

_PYPROJECT_TMPL = """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "praisonai-motion-style-{dist_name}"
version = "0.1.0"
description = {doc}
requires-python = ">=3.10"

[project.entry-points."{group}"]
{name} = "{pkg_name}:style_path"

[tool.setuptools.package-data]
{pkg_name} = ["pack/*", "pack/**/*"]
"""

_PKG_INIT_TMPL = '''"""External praisonai-motion Style Pack plugin: {name}."""
from pathlib import Path


def style_path() -> Path:
    """Entry point registered under `{group}` returning the pack directory."""
    return Path(__file__).resolve().parent / "pack"
'''


def add_parser(sub, *, creator=False):
    s = sub.add_parser("style", help="discover, scaffold, validate, and preview modular Visual Style Packs")
    s.set_defaults(creator=creator)
    ss = s.add_subparsers(dest="style_cmd", required=True)

    p_list = ss.add_parser("list", help="list all discovered Style Packs across local/user/entry_point/built-in tiers")
    p_list.add_argument("--json", action="store_true", help="output as JSON")

    p_new = ss.add_parser("new", help="scaffold a new Style Pack folder (or installable Python package with --package)")
    p_new.add_argument("name", help="style name (lowercase letters, digits, _ or -)")
    p_new.add_argument("--extends", help="optional parent style to inherit from (e.g. clean_vector)")
    p_new.add_argument("--doc", default="", help="one-line description")
    p_new.add_argument("--author", default="" if creator else os.environ.get("USER", ""), help="author name")
    p_new.add_argument("--package", action="store_true", help="scaffold an installable Python package with entry_points")
    p_new.add_argument("--out", type=Path, help="target parent directory (default: ./styles or cwd)")

    p_val = ss.add_parser("validate", help="validate a Style Pack manifest, inheritance chain, and G0-G3 gate compliance")
    p_val.add_argument("target", help="style name or local pack folder path")
    p_val.add_argument("--film", type=Path, help="film YAML to validate against (default: films/tea-time.yaml)")
    p_val.add_argument("--edit", default="cut", help="edit name to gate (default: cut)")
    p_val.add_argument("--json", action="store_true", help="print full gate report as JSON")

    p_sw = ss.add_parser("switcher", help="build a live interactive HTML page with all styles loaded for instant switching")
    p_sw.add_argument("film", nargs="?", type=Path, help="film YAML (default: films/tea-time.yaml)")
    p_sw.add_argument("--styles", help="comma-separated style names/paths (default: all discovered styles)")
    p_sw.add_argument("--edit", default="cut", help="initial edit or cam:NAME (default: cut)")
    p_sw.add_argument("--t", type=float, default=4.0, help="initial time in seconds (default: 4.0)")
    p_sw.add_argument("--out", type=Path, help="output HTML file path")

    if creator:
        return

    p_prev = ss.add_parser("preview", help="render 1920x1080 preview stills for a Style Pack")
    p_prev.add_argument("target", help="style name or local pack folder path")
    p_prev.add_argument("--film", type=Path, help="film YAML to preview (default: films/tea-time.yaml)")
    p_prev.add_argument("--edit", default="cut", help="edit or cam:NAME (default: cut)")
    p_prev.add_argument("--times", default="4.0,13.5,16.0", help="comma-separated times in seconds")
    p_prev.add_argument("--out", type=Path, help="output folder for preview stills")
    return s


def _cmd_list(fm, a) -> int:
    packs = discover_styles(repo_root=fm.ROOT)
    rows = [
        {
            "name": pk.name,
            "source": pk.source,
            "version": pk.version,
            "api_version": pk.api_version,
            "extends": pk.extends,
            "doc": pk.doc,
            "path": str(pk.root),
        }
        for pk in sorted(packs.values(), key=lambda x: x.name)
    ]
    if a.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print("no style packs found")
        return 0
    print(f"visual style packs ({len(rows)})")
    for r in rows:
        ext = f" [extends {r['extends']}]" if r["extends"] else ""
        print(f"  {r['name']:<22} ({r['source']:<11} v{r['version']}){ext}  {r['doc']}")
    return 0


def _cmd_new(fm, a) -> int:
    name = a.name.strip()
    if not _NAME_RE.match(name):
        raise fm.FilmError(f"style name must match ^[a-z0-9][a-z0-9_-]*$ (got {name!r})")
    doc = a.doc.strip() or f"Custom visual style '{name}'"
    extends_line = f"extends: {a.extends}\n" if a.extends else ""
    extends_js = f"extends: {a.extends!r},\n    " if a.extends else ""

    if a.package:
        dist_name = name.replace("_", "-")
        pkg_name = "pm_style_" + name.replace("-", "_")
        base = (a.out or Path.cwd()) / f"praisonai-motion-style-{dist_name}"
        if base.exists():
            raise fm.FilmError(f"{base} already exists")
        pack_dir = base / pkg_name / "pack"
        pack_dir.mkdir(parents=True, exist_ok=False)
        (base / "pyproject.toml").write_text(
            _PYPROJECT_TMPL.format(
                dist_name=dist_name,
                doc=json.dumps(doc),
                group=ENTRY_POINT_GROUP,
                name=name,
                pkg_name=pkg_name,
            )
        )
        (base / pkg_name / "__init__.py").write_text(
            _PKG_INIT_TMPL.format(name=name, group=ENTRY_POINT_GROUP)
        )
        target_display = base
    else:
        base = (a.out or (Path.cwd() / "styles")) / name
        if base.exists():
            raise fm.FilmError(f"{base} already exists")
        pack_dir = base
        pack_dir.mkdir(parents=True, exist_ok=False)
        target_display = pack_dir

    (pack_dir / "style.yaml").write_text(
        _STYLE_YAML_TMPL.format(
            name=name,
            api_version=SUPPORTED_API_VERSION,
            author=json.dumps(a.author or "author"),
            doc=json.dumps(doc),
            extends_line=extends_line,
        )
    )
    (pack_dir / "style.js").write_text(
        _STYLE_JS_TMPL.format(
            name=name,
            doc=doc,
            api_version=SUPPORTED_API_VERSION,
            extends_js=extends_js,
        )
    )
    (pack_dir / "style.css").write_text(_STYLE_CSS_TMPL.format(name=name))
    readme = _README_TMPL.format(name=name)
    if getattr(a, "creator", False):
        readme = (f"# {name} style pack\n\nFrom a Film project, render with "
                  f"`aifilm render film.yaml --style {name} --out styled.mp4` after installing "
                  f"the pack. For a local pack pass the path to this folder as `--style`.\n")
    (pack_dir / "README.md").write_text(readme)

    def _rel(p):
        try:
            return os.path.relpath(p, Path.cwd())
        except ValueError:
            return str(p)

    rel = _rel(target_display)
    command = "aifilm" if getattr(a, "creator", False) else "bin/film"
    if a.package:
        print(f"created installable style plugin package: {rel}")
        print(f"  install locally: pip install -e {rel}")
        print(f"  validate pack:   {command} style validate {_rel(pack_dir)}")
    else:
        print(f"created style pack: {rel}")
        print(f"  validate: {command} style validate {rel}")
        if not getattr(a, "creator", False):
            print(f"  preview:  bin/film style preview {rel}")
    return 0


def _cmd_validate(fm, a) -> int:
    try:
        pk = resolve_style(a.target, base_dir=Path.cwd(), repo_root=fm.ROOT)
        if pk is None:
            raise StylePackError(f"style pack not found: {a.target}")
        chain = resolve_style_chain(a.target, base_dir=Path.cwd(), repo_root=fm.ROOT)
    except StylePackError as e:
        print(f"style validate FAILED: {e}", file=sys.stderr)
        return 1

    film_path = a.film or (fm.ROOT / "films" / "tea-time.yaml")
    if not film_path.is_file():
        raise fm.FilmError(f"validation film not found: {film_path}")
    rep = fm.gate.run(
        fm,
        film_path,
        edit=a.edit,
        stamp=False,
        out=(lambda *x: None) if a.json else print,
        style=str(pk.root) if pk.source == "local" else pk.name,
    )
    if a.json:
        print(json.dumps({"pack": pk.name, "chain": [p.name for p in chain], "gate": rep}, indent=2))
    elif rep["ok"]:
        print(f"style '{pk.name}': VALID (api_version={pk.api_version}, chain={' -> '.join(p.name for p in chain)})")
    return 0 if rep["ok"] else 1


def _cmd_preview(fm, a) -> int:
    try:
        pk = resolve_style(a.target, base_dir=Path.cwd(), repo_root=fm.ROOT)
    except StylePackError as e:
        raise fm.FilmError(str(e)) from None
    if pk is None:
        raise fm.FilmError(f"style pack not found: {a.target}")
    film_path = a.film or (fm.ROOT / "films" / "tea-time.yaml")
    if not film_path.is_file():
        raise fm.FilmError(f"preview film not found: {film_path}")
    out_dir = a.out or (fm.ROOT / "out" / "style-previews" / pk.name)
    style_arg = str(pk.root) if pk.source == "local" else pk.name
    film = fm.Film(film_path, style_override=style_arg)
    fm.cmd_stills(film, a.edit, a.times, out_dir)
    return 0


_SWITCHER_HUD = """
<style id="pm-switcher-hud-css">
  #pm-sw-hud { position:fixed; top:14px; right:14px; z-index:9999; display:flex; flex-wrap:wrap; align-items:center; gap:6px;
    background:rgba(15,19,28,.90); backdrop-filter:blur(10px); border:1px solid rgba(255,255,255,.16); border-radius:12px;
    padding:8px 12px; font:600 12px/1.2 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; color:#e2e8f0; box-shadow:0 8px 24px rgba(0,0,0,.35); max-width:calc(100vw - 28px); }
  #pm-sw-hud .lbl { font-size:10px; text-transform:uppercase; letter-spacing:.08em; color:#94a3b8; margin-right:4px; }
  #pm-sw-hud button { appearance:none; border:1px solid rgba(255,255,255,.18); background:rgba(255,255,255,.06); color:#f1f5f9;
    padding:5px 10px; border-radius:999px; cursor:pointer; font:600 12px/1.1 inherit; transition:all .12s; }
  #pm-sw-hud button:hover { background:rgba(96,165,250,.22); border-color:#60a5fa; }
  #pm-sw-hud button.active { background:#fbbf24; color:#0f172a; border-color:#fbbf24; }
  #pm-sw-hud input[type=range] { width:140px; accent-color:#fbbf24; }
  #pm-sw-hud select { background:#1e293b; color:#f1f5f9; border:1px solid rgba(255,255,255,.18); border-radius:6px; padding:3px 6px; font:600 11px inherit; }
  #pm-sw-t { font-family:ui-monospace,Menlo,monospace; min-width:44px; text-align:right; color:#93c5fd; }
</style>
<script>
(function(){
  const styles = __STYLES_JSON__;
  const initClip = __INIT_CLIP__;
  const initT = __INIT_T__;
  const initStyle = __INIT_STYLE__;
  window.__STYLE_CSS_MAP = __CSS_MAP_JSON__;
  function mountHud(){
    if (!window.__setStyle || !window.__clips) return setTimeout(mountHud, 60);
    const hud = document.createElement('div'); hud.id = 'pm-sw-hud';
    const lbl = document.createElement('span'); lbl.className = 'lbl'; lbl.textContent = 'Style'; hud.appendChild(lbl);
    const btns = {};
    let curStyle = initStyle;
    let curClip = window.__clips[initClip] != null ? initClip : Object.keys(window.__clips)[0];
    const dur = window.__clips[curClip] || 10;
    for (const name of styles){
      const b = document.createElement('button'); b.textContent = name;
      b.onclick = () => { curStyle = window.__setStyle(name); for (const [k, el] of Object.entries(btns)) el.classList.toggle('active', k === curStyle); };
      btns[name] = b; hud.appendChild(b);
    }
    const sel = document.createElement('select');
    for (const c of Object.keys(window.__clips)){ const o = document.createElement('option'); o.value = c; o.textContent = c; if (c === curClip) o.selected = true; sel.appendChild(o); }
    const rng = document.createElement('input'); rng.type = 'range'; rng.min = 0; rng.max = dur.toFixed(2); rng.step = 0.05; rng.value = Math.min(dur, Math.max(0, initT));
    const tout = document.createElement('span'); tout.id = 'pm-sw-t';
    const go = () => { const t = parseFloat(rng.value); tout.textContent = t.toFixed(2) + 's'; window.__seek(curClip, t); };
    sel.onchange = () => { curClip = sel.value; rng.max = (window.__clips[curClip] || dur).toFixed(2); go(); };
    rng.oninput = go;
    hud.appendChild(sel); hud.appendChild(rng); hud.appendChild(tout);
    document.body.appendChild(hud);
    curStyle = window.__setStyle(curStyle);
    for (const [k, el] of Object.entries(btns)) el.classList.toggle('active', k === curStyle);
    go();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountHud); else mountHud();
})();
</script>
"""


def _cmd_switcher(fm, a) -> int:
    film_path = a.film or (fm.ROOT / "films" / "tea-time.yaml")
    if not film_path.is_file():
        raise fm.FilmError(f"switcher film not found: {film_path}")
    discovered = discover_styles(repo_root=fm.ROOT)
    if a.styles:
        refs = [s.strip() for s in a.styles.split(",") if s.strip()]
    else:
        refs = sorted(discovered.keys())
    chains: dict[str, list] = {}
    ordered_names: list[str] = []
    for ref in refs:
        try:
            chain = resolve_style_chain(ref, base_dir=Path.cwd(), repo_root=fm.ROOT)
        except StylePackError as e:
            raise fm.FilmError(f"--styles '{ref}': {e}") from None
        if not chain:
            raise fm.FilmError(f"--styles '{ref}': style pack not found")
        leaf = chain[-1].name
        chains[leaf] = chain
        if leaf not in ordered_names:
            ordered_names.append(leaf)
    css_map, style_scripts, palettes = inline_all_styles_bundle(chains)
    film = fm.Film(film_path)
    init_style = film.data.get("style")
    if isinstance(init_style, dict):
        init_style = init_style.get("preset") or "studio_ink"
    if not isinstance(init_style, str) or init_style not in ordered_names:
        init_style = "realistic" if "realistic" in ordered_names else ordered_names[0]
    spec, probs, _, _ = fm.check_film(film, measure=False)
    if probs:
        raise fm.FilmError("film check failed:\n" + "\n".join(probs[:5]))
    lib = dict(film.library)
    if palettes:
        lib["palettes"] = dict(lib.get("palettes") or {}, **palettes)
    lib.pop("_style_pack_css", None)
    files = list(fm.plugin_files(film.plugins))
    seen = {p.resolve() for p in files}
    for s in style_scripts:
        if s.resolve() not in seen:
            files.append(s)
            seen.add(s.resolve())
    html = fm.page_html(f"{film.name} — Live Style Switcher", files, lib, spec, True)
    j = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    hud = (
        _SWITCHER_HUD
        .replace("__STYLES_JSON__", j(ordered_names))
        .replace("__INIT_CLIP__", j(a.edit))
        .replace("__INIT_T__", f"{float(a.t):.3f}")
        .replace("__INIT_STYLE__", j(init_style))
        .replace("__CSS_MAP_JSON__", j(css_map))
    )
    html = html.replace("</body>", hud + "\n</body>")
    default_out = (Path.cwd() / f"{film.name}-switcher.html") if getattr(a, "creator", False) else (fm.ROOT / "out" / "style-switcher" / f"{film.name}-switcher.html")
    out_path = a.out or default_out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(f"wrote live style switcher ({len(ordered_names)} styles: {', '.join(ordered_names)}): {out_path}")
    return 0


def cmd(fm, a) -> int:
    if a.style_cmd == "list":
        return _cmd_list(fm, a)
    if a.style_cmd == "new":
        return _cmd_new(fm, a)
    if a.style_cmd == "validate":
        return _cmd_validate(fm, a)
    if a.style_cmd == "preview":
        return _cmd_preview(fm, a)
    if a.style_cmd == "switcher":
        return _cmd_switcher(fm, a)
    raise fm.FilmError(f"unknown style subcommand: {a.style_cmd}")
