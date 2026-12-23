"""Materialise research states for case studies.

A case study lives in ``experiments/projects/<case>/`` with

    case.yaml            upstream repository, pinned reference commit, licence, paper DOI
    template/spec.yaml   tasks + claims (harness written by us; upstream code untouched)
    template/harness/       adapter functions that call the upstream code
    mutations.yaml       controlled modifications for E2/E3 (optional)
    forks/<name>/        fork patches + delta contracts (optional)

A state directory ``work/states/<case>/<state>/`` contains ``upstream/`` (``git archive``
of a commit, or a copied directory), ``harness/``, ``spec.yaml`` and symlinks to data.
States are immutable once created: re-materialising with the same name is a no-op unless
``force`` is given.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "experiments" / "projects"
UPSTREAM = ROOT / "benchmarks" / "upstream"
WORK = ROOT / "work" / "states"


def case_meta(case: str) -> dict:
    return yaml.safe_load((CASES / case / "case.yaml").read_text())


def materialize(case: str, name: str, commit: str | None = None, src_dir: str | Path | None = None,
                edits: list[dict] | None = None, spec_edits: list[dict] | None = None,
                data_copy: bool = False, data_edits: list[dict] | None = None, force: bool = False,
                template: str = "template", overrides: dict[str, str] | None = None) -> Path:
    """Create state ``name`` of ``case``.

    edits:      [{file, old, new, count}] textual edits applied to upstream/ (relative paths)
    spec_edits: same for spec.yaml / harness files (paths relative to the state dir)
    data_edits: [{file, op, ...}] applied to a private copy of the data (implies data_copy)
    """
    meta = case_meta(case)
    dst = WORK / case / name
    if dst.exists() and not force:
        return dst
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    up = dst / "upstream"
    if src_dir is not None:
        shutil.copytree(src_dir, up, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    else:
        repo = UPSTREAM / meta["upstream_dir"]
        commit = str(commit or meta["reference_commit"])
        up.mkdir()
        tar = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit], capture_output=True,
                             check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(up)], input=tar, check=True)
    tpl = CASES / case / template
    for item in tpl.iterdir():
        if item.is_dir():
            shutil.copytree(item, dst / item.name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(item, dst / item.name)
    for d in meta.get("data", []):
        src = (ROOT / d["path"]).resolve()
        link = dst / d["name"]
        if data_copy or data_edits:
            shutil.copytree(src, link)
        else:
            link.symlink_to(src, target_is_directory=True)
    for rel, text in (overrides or {}).items():
        (up / rel).write_text(text)
    for e in edits or []:
        _edit(up / e["file"], e)
    for e in spec_edits or []:
        _edit(dst / e["file"], e)
    for e in data_edits or []:
        apply_data_edit(dst, e)
    (dst / ".state.json").write_text(json.dumps({"case": case, "name": name, "commit": commit,
                                                 "src_dir": str(src_dir) if src_dir else None,
                                                 "edits": edits, "spec_edits": spec_edits,
                                                 "data_edits": data_edits,
                                                 "overrides": {k: hashlib.sha256(v.encode()).hexdigest()[:16]
                                                               for k, v in (overrides or {}).items()}},
                                                indent=1, default=str))
    return dst


def _edit(path: Path, e: dict):
    txt = path.read_text()
    if "regex" in e:
        new, n = re.subn(e["regex"], e["new"], txt, count=e.get("count", 0))
    else:
        n = txt.count(e["old"])
        new = txt.replace(e["old"], e["new"], e.get("count", -1))
    if n == 0:
        raise ValueError(f"edit target not found in {path}: {e.get('old', e.get('regex'))!r}")
    path.write_text(new)


def apply_data_edit(state_dir: Path, e: dict):
    p = state_dir / e["file"]
    if p.is_symlink():
        raise ValueError("data edits need a private copy")
    lines = p.read_text(errors="replace").splitlines(keepends=True)
    op = e["op"]
    if op == "drop_lines":  # drop every k-th line
        k = e.get("every", 10)
        lines = [l for i, l in enumerate(lines) if i % k != k - 1]
    elif op == "shuffle":
        import random

        random.Random(e.get("seed", 0)).shuffle(lines)
    elif op == "replace":
        lines = [l.replace(e["old"], e["new"]) for l in lines]
    elif op == "append":
        lines.append(e["line"] + "\n")
    else:
        raise ValueError(op)
    p.write_text("".join(lines))


def state_digest(path: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(str(p.relative_to(path)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def git_commits(case: str, paths: list[str], since: str | None = None) -> list[tuple[str, str, str]]:
    meta = case_meta(case)
    repo = UPSTREAM / meta["upstream_dir"]
    args = ["git", "-C", str(repo), "log", "--reverse", "--format=%H|%ad|%s", "--date=short"]
    if since:
        args.append(f"{since}..HEAD")
    out = subprocess.run(args + ["--"] + paths, capture_output=True, text=True, check=True).stdout
    return [tuple(l.split("|", 2)) for l in out.strip().splitlines()]


def run_env() -> dict:
    env = dict(os.environ)
    env.setdefault("PYTHONHASHSEED", "0")
    return env
