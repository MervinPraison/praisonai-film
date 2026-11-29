"""Stage the same reviewed runtime in wheels and source archives."""
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class RuntimeHook(BuildHookInterface):
    def initialize(self, version, build_data):
        project = Path(self.root)
        staged = project / "src/aifilm/resources"
        if staged.is_dir():
            return  # rebuilding the self-contained sdist
        source = project.parents[2]
        prefix = "src/aifilm/resources" if self.target_name == "sdist" else "aifilm/resources"
        patterns = (
            "schema/film.schema.json", "src/**/*.js", "src/**/*.yaml", "src/**/*.py",
            "styles/**/*.js", "styles/**/*.css", "styles/*/style.yaml", "library/*/*.yaml", "fonts/*.woff2", "fonts/OFL-*.txt",
            "fonts/README.md", "bin/film", "bin/*.py", "render/__init__.py", "render/base.py",
            "render/plugins.py", "render/encoders/x264.py", "praisonai_motion/__init__.py",
            "praisonai_motion/styles/*.py", "praisonai_motion/audio/*.py", "films/tea-time.yaml",
        )
        if not (source / "src/load.yaml").is_file():
            raise RuntimeError("Build from the Film checkout or its complete source distribution")
        if (project / "LICENSE").read_bytes() != (source / "LICENSE").read_bytes():
            raise RuntimeError("Refresh the public package licence from the engine LICENSE")
        for pattern in patterns:
            for path in source.glob(pattern):
                if path.is_file():
                    build_data["force_include"][str(path)] = f"{prefix}/{path.relative_to(source).as_posix()}"
