"""Automated YAML schema, docs, and aifilm CLI parity tests."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "packages" / "pypi" / "aifilm" / "src")}
INTERNAL_DOCS = {"styles.md", "architecture.md", "packaging.md", "film-reference.md", "films.md"}


def _aifilm(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "aifilm.cli", *args],
        env=ENV,
        capture_output=True,
        text=True,
    )


def test_every_schema_top_key_is_documented_in_film_yaml_guide():
    schema = json.loads((ROOT / "schema" / "film.schema.json").read_text())
    top_keys = sorted(schema["properties"].keys())
    guide = (ROOT / "docs" / "features" / "film-yaml.md").read_text()
    missing = [k for k in top_keys if f"`{k}`" not in guide]
    assert not missing, f"Top-level YAML keys missing from docs/features/film-yaml.md: {missing}"


def test_public_docs_have_no_bin_film_workarounds():
    offenders = []
    for md in sorted((ROOT / "docs").rglob("*.md")):
        if md.name in INTERNAL_DOCS:
            continue
        txt = md.read_text()
        if "bin/film" in txt:
            offenders.append(str(md.relative_to(ROOT)))
    assert not offenders, f"Public creator docs should use `aifilm`, not `bin/film`: {offenders}"


def test_aifilm_check_catches_invalid_audio_paths_and_urls(tmp_path):
    bad = tmp_path / "bad_audio.yaml"
    bad.write_text(
        """title: Bad Audio
set: garden
audio:
  provider: openai-compatible
  base_url: ftp://bad-scheme.example
  music: ./missing-music.mp3
cast:
  mira: {from: mira, at: mark.A}
action:
  - {who: mira, do: say, text: "Hello", audio: ./missing-line.wav}
"""
    )
    proc = _aifilm("check", str(bad))
    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "http://" in combined or "https://" in combined
    assert "missing-music.mp3" in combined
    assert "missing-line.wav" in combined


def test_aifilm_cli_parity_commands(tmp_path):
    # 1. aifilm list --json
    r_list = _aifilm("list", "--json")
    assert r_list.returncode == 0, r_list.stderr
    data = json.loads(r_list.stdout)
    assert len(data["styles"]) >= 6
    assert "garden" in data["library"]["sets"]

    # 2. aifilm new + aifilm check + aifilm expand + aifilm style switcher
    proj = tmp_path / "hello"
    r_new = _aifilm("new", str(proj))
    assert r_new.returncode == 0, r_new.stderr
    film_yaml = proj / "film.yaml"
    assert film_yaml.is_file()

    r_check = _aifilm("check", str(film_yaml))
    assert r_check.returncode == 0, r_check.stderr
    assert ": ok" in r_check.stdout

    r_exp = _aifilm("expand", str(film_yaml))
    assert r_exp.returncode == 0, r_exp.stderr
    assert "props:" in r_exp.stdout

    sw_html = tmp_path / "switcher.html"
    r_sw = _aifilm("style", "switcher", str(film_yaml), "--out", str(sw_html))
    assert r_sw.returncode == 0, r_sw.stderr
    assert sw_html.is_file() and "__setStyle" in sw_html.read_text()

    # 3. aifilm from-script
    fountain = tmp_path / "story.fountain"
    fountain.write_text("Title: Quick Script\n\nINT. CAFE - DAY\n\nMIRA\n(happy)\nHello there!\n")
    out_yaml = tmp_path / "story.yaml"
    r_fs = _aifilm("from-script", str(fountain), "--out", str(out_yaml))
    assert r_fs.returncode == 0, r_fs.stderr
    assert out_yaml.is_file() and "set: cafe" in out_yaml.read_text()


def test_crowd_respects_actors_placed_on_stage_marks(tmp_path):
    crowd_yaml = tmp_path / "crowd.yaml"
    crowd_yaml.write_text(
        """title: Crowd Mark Safety
card: false
set: garden
crowd:
  count: 4
  seed: 3
  gap: 55
  do: wander
cast:
  mira: {from: mira, at: mark.A}
action:
  - {who: mira, do: wave, at: 0, dur: 1.5}
cameras:
  cam: {preset: master}
edits:
  cut: [[0, cam]]
"""
    )
    proc = _aifilm("check", str(crowd_yaml))
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_all_full_film_yaml_blocks_in_public_docs_pass_check(tmp_path):
    blocks = []
    for md in sorted((ROOT / "docs").rglob("*.md")):
        if md.name in INTERNAL_DOCS:
            continue
        for m in re.finditer(r"```yaml\n(.*?)```", md.read_text(), re.S):
            blk = m.group(1)
            if "cast:" in blk and "action:" in blk:
                blocks.append((str(md.relative_to(ROOT)), blk))
    assert blocks, "Expected full film.yaml examples in public docs"
    for i, (src, blk) in enumerate(blocks):
        f = tmp_path / f"doc_{i}.yaml"
        f.write_text(blk)
        proc = _aifilm("check", str(f))
        assert proc.returncode == 0, f"{src} failed aifilm check:\n{proc.stdout}\n{proc.stderr}"
