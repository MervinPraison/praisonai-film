"""PraisonAI Film's local creator API."""
from importlib.metadata import PackageNotFoundError, version

from .project import FilmError, check, from_script, new_project, render

try:
    __version__ = version("aifilm")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = ["FilmError", "__version__", "check", "from_script", "new_project", "render"]
