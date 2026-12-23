"""TK7: does the bare package behave like a package made by ReproZip 1.3.2?

For every task of the cheap cases at the reference version, ReproZip traces the task in the same container and packs it.
(1) Its file list is compared with the bare package's.  (2) Its unpacked archive replaces the package's trees and runs every
other task (one-to-one design); outcomes are compared with the bare package's.
usage: reprozip_check.py CASE...
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
from kit import HDD, RES, _rel, differing, outputs_of, sandbox
from run import Exp

RZ = os.environ.get("REPROZIP_VENV", "/data/tools/venvs/reprozip")


def trace(x, t):
    """Run task ``t`` under reprozip and return (unpacked root, packed file list)."""
    C = x.C
    w = HDD / "rz" / x.case / t
    if not (w / "done").exists():
        shutil.rmtree(w, ignore_errors=True)
        (w / "out").mkdir(parents=True)
        strace, sandbox.STRACE = sandbox.STRACE, []
        orig = sandbox.container

        def container(mounts, name, env, image=sandbox.IMAGE, gpu="", cwd=sandbox.STATE):
            c = orig([*mounts, (RZ, RZ, "ro")], name, {**env, "REPROZIP_USAGE_STATS": "off"}, image, gpu, cwd)
            return [*c, "sh", "-c", f'{RZ}/bin/python -m reprozip.main trace --dont-identify-packages '
                    f'--dont-find-inputs-outputs -d {sandbox.OUT}/t "$@" && {RZ}/bin/python '
                    f'-m reprozip.main pack -d {sandbox.OUT}/t {sandbox.OUT}/p.rpz', "rz"]
        sandbox.container = container
        try:
            r = C.run_task("ref", t, 0, C.state_tree("ref", None, "full"), C.env_root, C.data_mounts("ref"), {},
                           w / "out", trace=False)
        finally:
            sandbox.STRACE, sandbox.container = strace, orig
        assert (w / "out/p.rpz").exists(), r
        subprocess.run(["tar", "xf", w / "out/p.rpz", "-C", w / "out"], check=True)
        (w / "u").mkdir()
        subprocess.run(["tar", "xzf", w / "out/DATA.tar.gz", "-C", w / "u", "--no-same-owner"], check=True)
        (w / "done").write_text("")
    cfg = yaml.safe_load((w / "out/t/config.yml").read_text())
    return w / "u" / "DATA", {str(f) for f in cfg["other_files"] or []}


def main(case):
    x = Exp(case, 1)
    C, rows = x.C, []
    ts = [t for t in x.ref_tasks() if not C.state("ref").spec.task(t).needs]
    entS = {f for f, e in x.ent("ref").items() if e[0] == "f"}
    entE = {f for f, e in C.env_entries.items() if e[0] == "f"}
    for s in ts:
        root, files = trace(x, s)
        a = x.apply(x.package("ref", [s]), "ref", "ref", "bare")
        ours = {("s", f) for f in entS - a["dropped"]} | {("e", f) for f in a["env"][0] & entE}
        rz = {("s", f) for f in _rel(files, sandbox.STATE) & entS} | {("e", f) for f in _rel(files, C.env_root) & entE}
        rows.append({"kind": "files", "case": case, "package": s, "ours": len(ours), "reprozip": len(rz),
                     "only_reprozip": sorted(map(str, rz - ours))[:20], "n_only_reprozip": len(rz - ours),
                     "n_only_ours": len(ours - rz), "only_ours_not_bytecode":
                     sorted(str(f) for f in ours - rz if not f[1].endswith(".pyc"))[:20]})
        for t in ts:
            full, again = x.execute("ref", t), x.execute("ref", t, rep=1)
            out = HDD / "rz" / case / f"{s}--{t}"
            dm = {a: str(root) + a if (Path(str(root) + a)).exists() else str(out / "none") for a in C.data_mounts("ref")}
            (out / "none").mkdir(parents=True, exist_ok=True)
            # links inside the environment that point outside the pack (interpreter) are kept by ReproZip
            r = C.run_task("ref", t, 0, str(root) + sandbox.STATE, str(root) + C.env_root, dm, {}, out)
            b = x.execute("ref", t, mode="bare", **a)
            un = differing(full["outputs"], again["outputs"])
            d = differing(full["outputs"], outputs_of(r["outputs"], out)) - un if r["status"] == "ok" else set()
            db = differing(full["outputs"], b["outputs"]) - un if b["status"] == "ok" else set()
            rows.append({"kind": "run", "case": case, "package": s, "task": t, "reprozip": r["status"],
                         "reprozip_differ": len(d), "bare": b["status"], "bare_differ": len(db),
                         "error": (r["error"] or "")[-300:] if r["status"] != b["status"] else None})
    p = RES / "reprozip" / f"{case}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    f = [r for r in rows if r["kind"] == "files"]
    g = [r for r in rows if r["kind"] == "run"]
    print(case, "file lists", [(r["ours"], r["reprozip"], r["n_only_ours"], r["n_only_reprozip"]) for r in f][:6],
          "runs", len(g), "same outcome", sum((r["reprozip"], r["reprozip_differ"]) == (r["bare"], r["bare_differ"]) for r in g))


for c in sys.argv[1:]:
    main(c)
