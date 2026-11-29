"""Find and load render plugins: render/<kind>/*.py, then each folder in FILM_RENDER_PLUGINS (os.pathsep-separated,
each holding hosts/ and/or encoders/; a later file of the same name wins). A plugin file defines plugin(opts) -> object.
Files starting with _ are helpers, not plugins."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
KINDS = ("hosts", "encoders")


def dirs() -> list[Path]:
    extra = [Path(p) for p in os.environ.get("FILM_RENDER_PLUGINS", "").split(os.pathsep) if p]
    return [ROOT / "render"] + extra


def find(kind: str) -> dict[str, Path]:
    assert kind in KINDS, kind
    out: dict[str, Path] = {}
    for d in dirs():
        for f in sorted((d / kind).glob("*.py")):
            if not f.name.startswith("_"):
                out[f.stem] = f
    return out


def load(kind: str, name: str, opts: dict | None = None):
    files = find(kind)
    if name not in files:
        raise ValueError(f"no {kind[:-1]} '{name}' (found: {', '.join(sorted(files)) or 'none'}; add render/{kind}/{name}.py)")
    spec = importlib.util.spec_from_file_location(f"render_plugin_{kind}_{name}", files[name])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "plugin"):
        raise ValueError(f"{files[name]}: a {kind[:-1]} file defines plugin(opts)")
    obj = mod.plugin(dict(opts or {}))
    obj.name = name
    obj.file = str(files[name])
    return obj


def config() -> dict:
    f = ROOT / "render" / "render.yaml"
    return yaml.safe_load(f.read_text()) or {} if f.is_file() else {}


def host_list(spec) -> list:
    """'mac,worker:3' or a list -> host plugins (':N' sets that host's parallel workers)."""
    items = spec.split(",") if isinstance(spec, str) else list(spec or config().get("hosts") or ["mac"])
    out = []
    for it in items:
        name, _, w = str(it).strip().partition(":")
        out.append(load("hosts", name, {"workers": int(w)} if w else {}))
    return out
