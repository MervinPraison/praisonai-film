"""Check final public archives and print their SHA-256 digests. Run against a build directory."""
from pathlib import Path, PurePosixPath
import hashlib
import re
import sys
import tarfile
import zipfile


def review(files, prefix):
    runtime = prefix + "aifilm/resources/"
    assert all(any(path.endswith(ending) for path in files) for ending in (
        "aifilm/starter.yaml", "fonts/OFL-NunitoSans.txt",
        "fonts/OFL-Inter.txt", "fonts/OFL-JetBrainsMono.txt", "src/load.yaml",
        "styles/realistic/kinds/human.js", "styles/realistic/kinds/dog.js",
        "styles/realistic/kinds/cat.js", "styles/realistic/kinds/bird.js",
        "styles/realistic/kinds/robot.js", "schema/film.schema.json",
    ))
    assert len([p for p in files if p.startswith(runtime + "styles/") and p.endswith("/style.yaml")]) >= 6
    forbidden = {".git", ".env", "__pycache__", ".DS_Store", "out", "tests", "tools", "hosts"}
    sensitive = re.compile(rb"/Users/[\w.-]+/|/home/[\w.-]+/|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
                           rb"\b(?:dgxspark|massedcomputemain)\b|(?:gh[pousr]_|pypi-AgEI)[A-Za-z0-9_-]{20,}|[\w.+-]+@(?:gmail|hotmail|outlook)\.com", re.I)
    for path, data in files.items():
        item = PurePosixPath(path)
        assert not item.is_absolute() and ".." not in item.parts and not forbidden.intersection(item.parts), path
        assert item.suffix.lower() not in {".mp4", ".sqlite", ".db", ".pyc", ".pem", ".key"}, path
        assert not sensitive.search(data), f"Review sensitive content in {path}"
    terms = next(v.decode() for k, v in files.items() if k == "LICENSE" or k.endswith(".dist-info/licenses/LICENSE"))
    assert "personal," in terms and "paid commercial licence" in terms
    return {p[len(runtime):]: data for p, data in files.items() if p.startswith(runtime)}


def main(directory):
    wheel, = directory.glob("aifilm-*.whl")
    sdist, = directory.glob("aifilm-*.tar.gz")
    with zipfile.ZipFile(wheel) as archive:
        files = {p: archive.read(p) for p in archive.namelist() if not p.endswith("/")}
        assert all(p.startswith("aifilm/") or ".dist-info/" in p for p in files)
        metadata = next(v for p, v in files.items() if p.endswith(".dist-info/METADATA"))
        assert b"License-Expression: LicenseRef-PraisonAI-Film" in metadata
        runtime = review(files, "")
    with tarfile.open(sdist) as archive:
        files = {}
        for member in archive:
            if member.isdir():
                continue
            assert member.isfile() and not PurePosixPath(member.name).is_absolute()
            files[member.name.split("/", 1)[1]] = archive.extractfile(member).read()
        assert review(files, "src/") == runtime
    for path in (wheel, sdist):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name, path.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
