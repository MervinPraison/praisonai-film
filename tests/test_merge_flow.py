"""tools/flows/merge.yaml + tools/merge_step.py (lane ops, 22 Nov 2026): lane branches merged into main one after
another, each checked, main pushed only when all passed. A fake repo with two bare remotes and fake check commands;
no host, no browser. docs/gaps.md OP2."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STEP = f"{sys.executable} {ROOT / 'tools' / 'merge_step.py'}"
MUT = "- name: A1 first\n  k: a\n"
GAPS = "# gaps\n\n### A. lane a\n\n| id | what |\n|---|---|\n| A1 | one |\n"


def sh(cwd, *cmd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, (cmd, r.stdout, r.stderr)
    return r.stdout.strip()


def commit(repo, files: dict, msg: str):
    for f, t in files.items():
        p = Path(repo, f)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-qm", msg)


@pytest.fixture
def repo(tmp_path):
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    os.environ.update(env)
    for r in ("origin.git", "gitlab.git"):
        sh(tmp_path, "git", "init", "-q", "--bare", "-b", "main", r)
    rp = tmp_path / "repo"
    sh(tmp_path, "git", "init", "-q", "-b", "main", "repo")
    commit(rp, {"src/a.js": "a = 1\n", "tools/mutations/x.yaml": MUT, "docs/gaps.md": GAPS}, "base")
    for r in ("origin", "gitlab"):
        sh(rp, "git", "remote", "add", r, str(tmp_path / f"{r}.git"))
        sh(rp, "git", "push", "-q", r, "main")
    return rp


def branch(repo, name, files, base="main"):
    sh(repo, "git", "checkout", "-q", "-b", name, base)
    commit(repo, files, name)
    sh(repo, "git", "checkout", "-q", "main")


def run_flow(repo, branches, **vars_):
    v = {"wt": str(repo.parent / "mergewt"), "step": STEP, "mutate_cmd": "true", "stage1_cmd": "true", **vars_}
    args = [sys.executable, "-m", "praisonai_motion.flow", str(ROOT / "tools" / "flows" / "merge.yaml"), *branches,
            "--root", str(repo)] + [x for k, val in v.items() for x in ("--var", f"{k}={val}")]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    r = subprocess.run(args, cwd=repo, capture_output=True, text=True, env=env, timeout=120)
    return r.returncode, r.stdout + r.stderr


def remote_main(repo, r):
    return sh(repo, "git", "rev-parse", f"{r}/main") if sh(repo, "git", "fetch", "-q", r) == "" else None


def summary(out):
    return {l.split(": ", 1)[0]: l.split(": ", 1)[1] for l in out.splitlines()
            if l.split(": ", 1)[0] in ("b1", "b2", "b3", "main")}


def test_a_conflicting_branch_is_aborted_and_main_is_not_pushed(repo):
    """b1 appends to the union files (both sides changed them: kept both) and passes; b2 changes the same code line as
    b1: its merge is aborted and reported, b3 after it is not tried, and main is pushed nowhere."""
    branch(repo, "b1", {"src/a.js": "a = 2\n", "tools/mutations/x.yaml": MUT + "- name: B1 b1\n  k: b\n",
                        "docs/gaps.md": GAPS + "| B1 | from b1 |\n"})
    commit(repo, {"tools/mutations/x.yaml": MUT + "- name: M1 main\n  k: m\n", "docs/gaps.md": GAPS + "| M1 | main |\n"}, "main moves")
    sh(repo, "git", "push", "-q", "origin", "main")
    sh(repo, "git", "push", "-q", "gitlab", "main")
    before = remote_main(repo, "origin")
    branch(repo, "b2", {"src/a.js": "a = 3\n"}, base="main~1")
    branch(repo, "b3", {"src/c.js": "c\n"})
    rc, out = run_flow(repo, ["b1", "b2", "b3"])
    s = summary(out)
    assert rc == 1, out
    assert s["b1"].startswith("merged at") and "union docs/gaps.md, tools/mutations/x.yaml" in s["b1"] and "stage1 ok" in s["b1"], out
    assert s["b2"].startswith("NOT MERGED: conflict in src/a.js") and "aborted" in s["b2"], out
    assert s["b3"].startswith("not tried"), out
    assert s["main"].startswith("not pushed"), out
    assert remote_main(repo, "origin") == before and remote_main(repo, "gitlab") == before
    wt = repo.parent / "mergewt"
    assert sh(wt, "git", "status", "--porcelain", "--untracked-files=no") == "", "the aborted merge left changes"
    merged = (wt / "tools/mutations/x.yaml").read_text()
    assert "B1 b1" in merged and "M1 main" in merged and "<<<<" not in merged


def test_every_branch_passing_pushes_main_to_both_remotes(repo):
    branch(repo, "b1", {"src/b.js": "b\n"})
    branch(repo, "b2", {"src/c.js": "c\n"})
    rc, out = run_flow(repo, ["b1", "b2"])
    s = summary(out)
    assert rc == 0 and s["b1"].startswith("merged at") and s["b2"].startswith("merged at"), out
    sha = s["main"].split()[1]
    assert s["main"].startswith("pushed")
    for r in ("origin", "gitlab"):
        got = remote_main(repo, r)
        assert got.startswith(sha) and sh(repo, "git", "show", f"{r}/main:src/c.js") == "c", (r, out)


def test_a_failing_check_stops_the_next_branch_and_the_push(repo):
    branch(repo, "b1", {"src/b.js": "b\n"})
    branch(repo, "b2", {"src/c.js": "c\n"})
    before = remote_main(repo, "origin")
    rc, out = run_flow(repo, ["b1", "b2"], stage1_cmd="echo 2 failed; exit 1")
    s = summary(out)
    assert rc == 1 and "stage1 FAILED: exit 1: 2 failed" in s["b1"] and s["b2"].startswith("not tried"), out
    assert remote_main(repo, "origin") == before


def test_a_union_that_uses_a_mutation_id_twice_is_refused(repo):
    """Both sides add a mutation with id Z1: the union would hold it twice, so the merge is aborted."""
    branch(repo, "b1", {"tools/mutations/x.yaml": MUT + "- name: Z1 from b1\n  k: b\n"})
    commit(repo, {"tools/mutations/x.yaml": MUT + "- name: Z1 from main\n  k: m\n"}, "main Z1")
    sh(repo, "git", "push", "-q", "origin", "main")
    rc, out = run_flow(repo, ["b1"])
    s = summary(out)
    assert rc == 1 and "union refused" in s["b1"] and "id used twice: Z1" in s["b1"], out


def test_duplicate_checks():
    sys.path.insert(0, str(ROOT / "tools"))
    import merge_step as m
    assert m.dup_gaps(GAPS + "| A1 | again |\n") == ["row id A1 twice in ### A. lane a"]
    assert m.dup_gaps(GAPS + "\n### B. b\n\n| id | what |\n|---|---|\n| A1 | other section |\n") == []
    assert m.dup_mutations(MUT + "- name: A1 again\n  k: x\n") == ["id used twice: A1"]


def test_a_gaps_table_that_already_repeats_a_row_name_is_not_refused(repo):
    """22 Nov: cal2 was refused because a docs/gaps.md table names a film in several rows on both sides already.
    Only a duplicate that the union itself makes is refused."""
    table = GAPS + "\n### P. run\n\n| film | what |\n|---|---|\n| demo-cams | a |\n| demo-cams | b |\n"
    commit(repo, {"docs/gaps.md": table}, "main table")
    sh(repo, "git", "push", "-q", "origin", "main")
    branch(repo, "b1", {"docs/gaps.md": table + "\n### C. b1\n\n| id | what |\n|---|---|\n| C1 | new |\n"})
    commit(repo, {"docs/gaps.md": table + "\n### D. main\n\n| id | what |\n|---|---|\n| D1 | new |\n"}, "main D")
    sh(repo, "git", "push", "-q", "origin", "main")
    rc, out = run_flow(repo, ["b1"])
    s = summary(out)
    assert rc == 0 and "merged" in s["b1"], out
