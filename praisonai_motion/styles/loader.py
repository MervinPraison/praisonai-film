"""Style Pack loader: discovers `style.yaml` bundles across 4 precedence tiers and inlines them cleanly into film HTML.

Precedence (highest wins on name collision):
  1. Explicit local directory path (e.g. `./my-style`, `/abs/path/to/style`)
  2. User style directories (`$PRAISONAI_MOTION_STYLES` colon-separated + `~/.praisonai-motion/styles/`)
  3. Installed Python packages (`importlib.metadata.entry_points(group="praisonai_motion.styles")`)
  4. Built-in repo styles (`<ROOT>/styles/<name>/style.yaml`)
"""
from __future__ import annotations

import base64
import hashlib
import importlib.metadata
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SUPPORTED_API_VERSION = 1
ENTRY_POINT_GROUP = "praisonai_motion.styles"
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_FONT_MIMES = {
    ".woff2": ("font/woff2", "woff2"),
    ".woff": ("font/woff", "woff"),
    ".ttf": ("font/ttf", "truetype"),
    ".otf": ("font/otf", "opentype"),
}


class StylePackError(Exception):
    """Invalid, missing, or incompatible Style Pack."""


@dataclass
class StylePack:
    name: str
    root: Path
    source: str
    manifest: dict
    api_version: int = SUPPORTED_API_VERSION
    extends: str | None = None
    doc: str = ""
    version: str = "0.1.0"
    author: str = ""
    js_files: list[Path] = field(default_factory=list)
    kind_files: list[Path] = field(default_factory=list)
    part_files: list[Path] = field(default_factory=list)
    css_files: list[Path] = field(default_factory=list)
    font_specs: list[dict] = field(default_factory=list)
    palette_files: list[Path] = field(default_factory=list)

    def all_files(self) -> list[Path]:
        """Every file in this pack that affects rendered output (sorted, deduplicated)."""
        out = [self.root / "style.yaml"]
        out += self.js_files + self.kind_files + self.part_files + self.css_files + self.palette_files
        out += [f["path"] for f in self.font_specs]
        seen: dict[Path, None] = {}
        for p in out:
            rp = p.resolve()
            if rp.is_file():
                seen[rp] = None
        return sorted(seen)


def _safe_child(pack_root: Path, rel: str | Path, label: str) -> Path:
    root = pack_root.resolve()
    target = (root / rel).resolve()
    if not target.is_relative_to(root):
        raise StylePackError(f"{pack_root}: {label} '{rel}' escapes style pack folder")
    return target


def _as_list(val) -> list:
    if val is None:
        return []
    return list(val) if isinstance(val, list) else [val]


def load_pack(pack_dir: Path, source: str = "local") -> StylePack:
    """Load and validate a single style pack folder containing `style.yaml`."""
    root = Path(pack_dir).expanduser().resolve()
    manifest_path = root / "style.yaml"
    if not manifest_path.is_file():
        raise StylePackError(f"{root}: missing style.yaml")
    try:
        data = yaml.safe_load(manifest_path.read_text()) or {}
    except yaml.YAMLError as e:
        raise StylePackError(f"{manifest_path}: invalid YAML: {e}") from None
    if not isinstance(data, dict):
        raise StylePackError(f"{manifest_path}: style.yaml must be a YAML mapping")

    name = str(data.get("name") or "").strip()
    if not name or not _NAME_RE.match(name):
        raise StylePackError(f"{manifest_path}: 'name' must match ^[a-z0-9][a-z0-9_-]*$ (got {name!r})")

    api_v = data.get("api_version")
    if api_v != SUPPORTED_API_VERSION:
        raise StylePackError(
            f"{manifest_path}: unsupported api_version {api_v!r} (engine supports api_version: {SUPPORTED_API_VERSION})"
        )

    extends = data.get("extends")
    if extends is not None:
        extends = str(extends).strip() or None

    # Entry + extra scripts
    js_files: list[Path] = []
    seen_js: set[Path] = set()
    entry = data.get("entry")
    if entry is not None:
        p = _safe_child(root, entry, "entry")
        if not p.is_file():
            raise StylePackError(f"{manifest_path}: entry script not found: {entry}")
        js_files.append(p)
        seen_js.add(p)
    elif (root / "style.js").is_file():
        p = (root / "style.js").resolve()
        js_files.append(p)
        seen_js.add(p)

    for rel in _as_list(data.get("scripts")):
        p = _safe_child(root, rel, "scripts")
        if not p.is_file():
            raise StylePackError(f"{manifest_path}: script not found: {rel}")
        if p not in seen_js:
            js_files.append(p)
            seen_js.add(p)

    # CSS files
    css_files: list[Path] = []
    if "css" in data and data["css"] is not None:
        for rel in _as_list(data["css"]):
            p = _safe_child(root, rel, "css")
            if not p.is_file():
                raise StylePackError(f"{manifest_path}: css file not found: {rel}")
            css_files.append(p)
    elif (root / "style.css").is_file():
        css_files.append((root / "style.css").resolve())

    # Font files (explicit in manifest + auto-discovered in fonts/)
    font_specs: list[dict] = []
    seen_fonts: set[Path] = set()
    for item in _as_list(data.get("fonts")):
        if isinstance(item, str):
            p = _safe_child(root, item, "fonts")
            spec = {"path": p, "family": p.stem, "weight": "normal", "style": "normal"}
        elif isinstance(item, dict) and item.get("file"):
            p = _safe_child(root, item["file"], "fonts")
            spec = {
                "path": p,
                "family": str(item.get("family") or p.stem),
                "weight": str(item.get("weight") or "normal"),
                "style": str(item.get("style") or "normal"),
            }
        else:
            raise StylePackError(f"{manifest_path}: invalid font entry {item!r}")
        if not p.is_file():
            raise StylePackError(f"{manifest_path}: font file not found: {p.relative_to(root)}")
        if p.suffix.lower() not in _FONT_MIMES:
            raise StylePackError(f"{manifest_path}: unsupported font format {p.suffix!r} ({p.name})")
        if p not in seen_fonts:
            font_specs.append(spec)
            seen_fonts.add(p)
    fonts_dir = root / "fonts"
    if fonts_dir.is_dir():
        for p in sorted(fonts_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in _FONT_MIMES and p.resolve() not in seen_fonts:
                font_specs.append({"path": p.resolve(), "family": p.stem, "weight": "normal", "style": "normal"})
                seen_fonts.add(p.resolve())

    # Palettes (auto-discovered in palettes/*.yaml)
    palette_files: list[Path] = []
    pal_dir = root / "palettes"
    if pal_dir.is_dir():
        palette_files = sorted(p.resolve() for p in pal_dir.glob("*.yaml") if p.is_file())

    # Custom parts (auto-discovered in parts/**/*.js)
    part_files: list[Path] = []
    parts_dir = root / "parts"
    if parts_dir.is_dir():
        part_files = sorted(p.resolve() for p in parts_dir.rglob("*.js") if p.is_file())

    # Style-scoped kind renderers (auto-discovered in kinds/**/*.js)
    kind_files: list[Path] = []
    kinds_dir = root / "kinds"
    if kinds_dir.is_dir():
        kind_files = sorted(p.resolve() for p in kinds_dir.rglob("*.js") if p.is_file())

    return StylePack(
        name=name,
        root=root,
        source=source,
        manifest=data,
        api_version=api_v,
        extends=extends,
        doc=str(data.get("doc") or "").strip(),
        version=str(data.get("version") or "0.1.0"),
        author=str(data.get("author") or ""),
        js_files=js_files,
        kind_files=kind_files,
        part_files=part_files,
        css_files=css_files,
        font_specs=font_specs,
        palette_files=palette_files,
    )


def _iter_pack_dirs(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    out = []
    for child in sorted(folder.iterdir()):
        if child.is_dir() and (child / "style.yaml").is_file():
            out.append(child)
    return out


def _user_style_dirs() -> list[Path]:
    dirs: list[Path] = []
    env = os.environ.get("PRAISONAI_MOTION_STYLES", "").strip()
    if env:
        for chunk in env.split(os.pathsep):
            if chunk.strip():
                dirs.append(Path(chunk.strip()).expanduser())
    dirs.append(Path.home() / ".praisonai-motion" / "styles")
    return dirs


def _entry_point_packs() -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    try:
        eps = importlib.metadata.entry_points(group=ENTRY_POINT_GROUP)
    except Exception:
        return out
    for ep in eps:
        try:
            obj = ep.load()
            target = obj() if callable(obj) else obj
            p = Path(target).expanduser().resolve()
            if (p / "style.yaml").is_file():
                out.append((ep.name, p))
        except Exception as exc:
            print(f"warning: style entry_point '{ep.name}' failed to load: {exc}", file=sys.stderr)
    return out


def discover_styles(repo_root: Path | None = None, include_errors: bool = False) -> dict[str, StylePack]:
    """Discover all available Style Packs across tiers 2-4 (user dir, entry_points, built-in).
    Higher-precedence tiers win on name collision."""
    root = Path(repo_root).resolve() if repo_root else Path(__file__).resolve().parents[2]
    found: dict[str, StylePack] = {}

    def _add(pack_dir: Path, source: str):
        try:
            pk = load_pack(pack_dir, source=source)
        except StylePackError:
            if include_errors:
                raise
            return
        found[pk.name] = pk

    # Lowest precedence first so higher tiers overwrite on collision
    # Tier 4: built-in styles/<name>/
    for d in _iter_pack_dirs(root / "styles"):
        _add(d, "builtin")

    # Tier 3: Python entry_points
    for _ep_name, d in _entry_point_packs():
        _add(d, "entry_point")

    # Tier 2: User style dirs ($PRAISONAI_MOTION_STYLES + ~/.praisonai-motion/styles/)
    # Earlier entries in $PRAISONAI_MOTION_STYLES have higher precedence than later ones / ~/.praisonai-motion/styles
    for base in reversed(_user_style_dirs()):
        for d in _iter_pack_dirs(base):
            _add(d, "user")

    return found


def _looks_like_path(ref: str) -> bool:
    return ("/" in ref or "\\" in ref or ref.startswith(".") or ref.startswith("~"))


def style_ref_from_spec(style_spec) -> str | None:
    if style_spec is None or style_spec is False:
        return None
    if isinstance(style_spec, str):
        return style_spec.strip() or None
    if isinstance(style_spec, dict):
        preset = style_spec.get("preset")
        return str(preset).strip() if isinstance(preset, str) and preset.strip() else None
    return None


def resolve_style(ref: str, base_dir: Path | None = None, repo_root: Path | None = None) -> StylePack | None:
    """Resolve a style reference (explicit local path OR pack name) to a StylePack, or None if not a pack."""
    if not ref or not isinstance(ref, str):
        return None
    ref = ref.strip()

    # Tier 1: Explicit local path
    candidates: list[Path] = []
    if _looks_like_path(ref):
        raw = Path(ref).expanduser()
        if raw.is_absolute():
            candidates.append(raw)
        else:
            if base_dir:
                candidates.append(Path(base_dir) / raw)
            candidates.append(Path.cwd() / raw)
        for c in candidates:
            if c.is_dir():
                return load_pack(c, source="local")
        raise StylePackError(f"style path not found: {ref}")

    # Also allow an existing sibling directory by bare name if it has style.yaml directly inside base_dir
    if base_dir:
        cand = (Path(base_dir) / ref)
        if cand.is_dir() and (cand / "style.yaml").is_file():
            return load_pack(cand, source="local")

    # Tiers 2-4
    packs = discover_styles(repo_root=repo_root)
    return packs.get(ref)


def resolve_style_chain(
    ref: str | None,
    base_dir: Path | None = None,
    repo_root: Path | None = None,
) -> list[StylePack]:
    """Resolve a style and its `extends:` pack ancestry in parent-first load order.
    Raises StylePackError on inheritance cycles, bad manifests, or missing local paths."""
    if not ref:
        return []
    first = resolve_style(ref, base_dir=base_dir, repo_root=repo_root)
    if first is None:
        return []

    chain: list[StylePack] = []
    seen: set[str] = set()
    cur: StylePack | None = first
    while cur is not None:
        if cur.name in seen:
            raise StylePackError(f"style '{first.name}': inheritance cycle through '{cur.name}'")
        seen.add(cur.name)
        chain.insert(0, cur)
        if not cur.extends or cur.extends == "studio_ink":
            break
        nxt = resolve_style(cur.extends, base_dir=cur.root.parent, repo_root=repo_root)
        if nxt is None:
            # Parent might be a JS-registered style (e.g. from plugins:); let JS resolve it
            break
        cur = nxt
    return chain


def inline_pack_assets(packs: list[StylePack]) -> tuple[str, list[Path], dict[str, dict]]:
    """Build self-contained HTML assets for a resolved StylePack chain.

    Returns:
      - css_text: combined `@font-face` (base64 data URIs) + pack CSS rules (inlined into `<style id="pm-pack-css">`)
      - scripts: ordered list of JS Paths (pack `js_files` + `part_files`)
      - palettes: merged palette YAML dicts (keyed by stem) to merge into `library["palettes"]`
    """
    css_chunks: list[str] = []
    scripts: list[Path] = []
    palettes: dict[str, dict] = {}
    seen_scripts: set[Path] = set()

    for pk in packs:
        for fs in pk.font_specs:
            p: Path = fs["path"]
            mime, fmt = _FONT_MIMES[p.suffix.lower()]
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            css_chunks.append(
                f"@font-face {{\n"
                f"  font-family: {fs['family']!r};\n"
                f"  src: url('data:{mime};base64,{b64}') format('{fmt}');\n"
                f"  font-weight: {fs['weight']};\n"
                f"  font-style: {fs['style']};\n"
                f"  font-display: block;\n"
                f"}}"
            )
        for cf in pk.css_files:
            css_chunks.append(f"/* style pack: {pk.name} ({cf.name}) */\n" + cf.read_text())
        for pf in pk.palette_files:
            data = yaml.safe_load(pf.read_text()) or {}
            if isinstance(data, dict):
                palettes[pf.stem] = data
        for js in pk.js_files + pk.kind_files + pk.part_files:
            if js not in seen_scripts:
                scripts.append(js)
                seen_scripts.add(js)

    return "\n".join(css_chunks), scripts, palettes


def inline_all_styles_bundle(
    style_chains: dict[str, list[StylePack]],
) -> tuple[dict[str, str], list[Path], dict[str, dict]]:
    """Bundle multiple Style Pack chains into one page for instant runtime style switching (`window.__setStyle`).

    Returns:
      - css_map: style_name -> combined CSS text (`@font-face` + pack CSS along its inheritance chain)
      - scripts: deduplicated ordered JS Paths across all packs (parents before children)
      - palettes: merged palette dicts across all packs
    """
    css_map: dict[str, str] = {}
    scripts: list[Path] = []
    palettes: dict[str, dict] = {}
    seen_scripts: set[Path] = set()
    for name, chain in style_chains.items():
        css_text, sc, pals = inline_pack_assets(chain)
        css_map[name] = css_text
        palettes.update(pals)
        for js in sc:
            if js not in seen_scripts:
                scripts.append(js)
                seen_scripts.add(js)
    return css_map, scripts, palettes


def pack_hash(packs: list[StylePack]) -> str:
    """Deterministic sha256 over every file in a StylePack chain (for gate stamps & caches)."""
    if not packs:
        return ""
    h = hashlib.sha256()
    for pk in packs:
        h.update(pk.name.encode() + b"\0")
        for f in pk.all_files():
            rel = f.relative_to(pk.root).as_posix()
            h.update(rel.encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()
