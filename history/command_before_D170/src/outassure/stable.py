"""Does the output of this R script depend on packages that are not installed?

usage: python -m outassure.stable SCRIPT.R [--rscript Rscript] [--json] [--repeat]       needs Linux and strace; the script runs in your own R, in its own directory.

The run is traced.  A package that R looks up in one of its libraries and that none of them holds is an *open question*.
  stable        no open question: on the assumptions below, no additional package can change the output (theorem `stable_output`).
  not stable    the output is not certified.  It need not change: a script can ask and ignore the answer.  The packages are listed in the order of the first lookup.  Output printed before
                the first lookup is not affected.  Install the first one and run again; repeating this gives the smallest extension of your libraries in which the script looks up no
                absent package (theorem `grow_least`).
  undecided     the trace does not settle it: a library was listed, packages were looked up in directories that are not among the libraries, a package was looked up only in libraries that
                do not hold it although another one does, a path goes through /proc, or two runs differ (--repeat).
Assumptions: the script is deterministic; an additional package is one that no library holds yet, and installing it only adds its directory to an existing library; the script does not look for
packages by other means, such as the network or the size, link count or modification time of a library (R itself reads these when it starts, so the trace cannot tell).  --repeat runs the script twice and compares standard output, exit status, verdict and the packages looked up.
It can refute the first assumption, not establish it.
Exit status: 0 stable, 1 not stable, 2 undecided, 3 no trace.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .record import STRACE_OUT, parse

BASE = frozenset("base compiler datasets graphics grDevices grid methods parallel splines stats stats4 tcltk tools utils translations".split())
PROBE = re.compile(r"^(.*)/([A-Za-z][A-Za-z0-9.]*)/(DESCRIPTION|Meta/package\.rds)$")  # what R tests to find an installed package
PROC = re.compile(r"^/proc/[^/]+/(cwd|root|fd)/")  # means another place for another process


def libraries(rscript: str, cwd: str | Path = ".") -> list[str]:
    """Libraries of a session that starts in this directory (a profile there can change them)."""
    p = subprocess.run([rscript, "-e", 'cat("\\n", paste0("LIB:", normalizePath(.libPaths()), "\\n"), sep = "")'], capture_output=True, text=True, check=True, cwd=cwd)
    return [x[4:] for x in p.stdout.splitlines() if x.startswith("LIB:/")]


class Places:
    """Which library a path lies in.  A directory is known by device and inode, so that links, mounts and relative paths do not hide a library."""

    def __init__(self, libs: list[str]):
        self.seen: dict[str, tuple | None] = {}
        self.libs = {i: d for d in reversed(libs) for i in [self.id(d)] if i}

    def id(self, d: str) -> tuple | None:
        if d not in self.seen:
            try:
                s = os.stat(d)
                self.seen[d] = (s.st_dev, s.st_ino)
            except OSError:
                self.seen[d] = None
        return self.seen[d]

    def library(self, d: str) -> str | None:
        return self.libs.get(self.id(d)) if self.id(d) else None

    def find(self, p: str) -> tuple[str, str] | None:
        """(library, name of the entry) if the path lies below a library."""
        while p.startswith("/") and p.strip("/"):
            d, n = os.path.split(p)
            if self.library(d):
                return self.library(d), n
            p = d
        return None


def judge(lines, cwd: str, libs: list[str], have: dict[str, set[str]]) -> dict:
    """Verdict from the lines of a trace.  ``have``: library -> names in it before the run."""
    missing: list[str] = []
    tr = parse(lines, cwd, missing=missing)
    at, everywhere = Places(libs), set().union(*have.values()) if have else set()
    lost = list(dict.fromkeys(x for p in missing for x in [at.find(p)] if x and x[1] not in BASE))  # failed lookups below a library: (library, name), in order
    asked = list(dict.fromkeys(n for _, n in lost if n not in everywhere))
    paths = tr.reads | tr.stats | tr.dirs | set(missing)
    touched = {x for p in paths for x in [at.find(tr.original(p) if tr.links else p)] if x}
    partly = list(dict.fromkeys(n for _, n in lost if n in everywhere and not any((d, n) in touched for d, h in have.items() if n in h)))
    up = {cwd} | {str(p) for p in Path(cwd).parents}  # the DESCRIPTION file of a project around the script is not a library
    other = sorted({m[1] for p in paths for m in [PROBE.match(p)] if m and not at.find(p) and not (m[3] == "DESCRIPTION" and f"{m[1]}/{m[2]}" in up)})
    # a directory can be opened without O_DIRECTORY, as tar does
    listed = list(dict.fromkeys(x for d in sorted(tr.dirs | tr.reads) for x in [at.library(tr.original(d) if tr.links else d)] if x))
    unclear = sorted({p for p in paths if PROC.match(p)})[:5]
    v = "no trace" if tr.calls <= 0 else "undecided" if listed or other or partly or unclear else "not stable" if asked else "stable"
    return {"verdict": v, "asked": asked, "listed": listed, "other_directories": other, "looked_up_in_part": partly, "unclear": unclear, "network": bool(tr.network)}


def check(script: str | Path, rscript: str = "Rscript", libs: list[str] | None = None) -> dict:
    """Run the script once under the tracer."""
    script = Path(script).resolve()
    libs = libs or libraries(rscript, script.parent)
    have = {d: set(os.listdir(d)) if os.path.isdir(d) else set() for d in libs}
    with tempfile.TemporaryDirectory() as td:
        t = f"{td}/trace"
        p = subprocess.run([*STRACE_OUT, "-o", t, "stdbuf", "-oL", rscript, script.name], cwd=script.parent, capture_output=True)
        if not os.path.exists(t):
            return {"verdict": "no trace", "error": p.stderr.decode(errors="replace")[-500:], "status": p.returncode}
        with open(t, errors="surrogateescape") as f:
            r = judge(f, str(script.parent), libs, have)
    return {**r, "status": p.returncode, "libraries": libs, "stdout": p.stdout.decode(errors="replace")}


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("script")
    a.add_argument("--rscript", default="Rscript")
    a.add_argument("--json", action="store_true")
    a.add_argument("--repeat", action="store_true", help="run twice; if standard output, exit status, verdict or the packages looked up differ, the verdict is undecided")
    a = a.parse_args()
    r = check(a.script, a.rscript)
    if a.repeat and r["verdict"] != "no trace":
        s = check(a.script, a.rscript, r["libraries"])
        r["runs_agree"] = all(r.get(k) == s.get(k) for k in ("stdout", "status", "verdict", "asked"))
        if not r["runs_agree"]:
            r["verdict"] = "undecided"
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        why = [*(f"it lists the library {d}" for d in r.get("listed", [])), *(f"it looks for packages in {d}, which is not one of the libraries" for d in r.get("other_directories", [])),
               *(f"it looks for {n} only in libraries that do not hold it" for n in r.get("looked_up_in_part", [])), *(f"the place of {p} is unclear" for p in r.get("unclear", [])), *(["two runs differ"] if r.get("runs_agree") is False else [])]
        print({"stable": "stable: no package was looked up that is not installed", "not stable": "not stable: looked up but not installed: " + ", ".join(r.get("asked", [])),
               "undecided": "undecided: " + "; ".join(why) + (". Looked up but not installed: " + ", ".join(r["asked"]) if r.get("asked") else ""), "no trace": "no trace: " + r.get("error", "")}[r["verdict"]])
        if r["status"]:
            print(f"the script ended with status {r['status']}; the verdict concerns the run up to this point")
        if r.get("network"):
            print("the script used the network; the verdict does not cover what it received")
    return {"stable": 0, "not stable": 1, "undecided": 2, "no trace": 3}[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
