"""Modular Visual Style Pack discovery, validation, inheritance, and self-contained HTML asset inlining."""
from . import cli
from .loader import (
    ENTRY_POINT_GROUP,
    SUPPORTED_API_VERSION,
    StylePack,
    StylePackError,
    discover_styles,
    inline_all_styles_bundle,
    inline_pack_assets,
    load_pack,
    pack_hash,
    resolve_style,
    resolve_style_chain,
    style_ref_from_spec,
)

__all__ = [
    "ENTRY_POINT_GROUP",
    "SUPPORTED_API_VERSION",
    "StylePack",
    "StylePackError",
    "discover_styles",
    "inline_all_styles_bundle",
    "inline_pack_assets",
    "load_pack",
    "pack_hash",
    "resolve_style",
    "resolve_style_chain",
    "style_ref_from_spec",
]
