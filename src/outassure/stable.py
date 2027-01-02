"""Does an R script look up packages that are not installed?

usage: python -m outassure.stable SCRIPT.R [--rscript Rscript] [--json] [--repeat]       needs Linux and strace; the script runs in your own R, in its own directory.

The run is traced.  After it, every path that the script used is followed through links and `..`, with what the run changed.  If it passes an entry of a library that is not an installed package, this is an
*open question*, unless another library holds the package and was used.
  stable        the trace shows no open question.  In the model of theorem `stable_output` no additional package can then change the output.
  not stable    no certificate.  The output need not change: a script can ask and ignore the answer.  The packages are listed in the order of the first lookup.  Install the first one and run
                again; repeating this leads to the smallest extension of your libraries in which the script looks up no absent package (theorem `grow_least`).
  undecided     the trace does not settle it: a library was listed or changed, packages were looked up in directories that are not among the libraries, a package was looked up only where it is not
                installed although another library holds it, a place is unclear (paths through /proc, links that were removed or replaced), or two runs differ (--repeat).
This is a tested prototype, not a proof.  The theorem holds for the model; that a run follows it is assumed:
  - the script is deterministic (--repeat compares standard output, exit status, verdict and the packages looked up of two runs; it can refute this, not establish it);
  - an additional package is one that no library holds yet, and installing it only adds its directory to an existing library;
  - no package is damaged in another way than lacking a readable DESCRIPTION or Meta/package.rds;
  - the script does not learn about packages by other means: the network, other programs that already run, or the size, link count or time of a library (R itself reads these when it starts, so the
    trace cannot tell).
Exit status: 0 stable, 1 not stable, 2 undecided, 3 no trace.
"""
from __future__ import annotations

import argparse
import bz2
import gzip
import json
import lzma
import os
import re
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from .record import _CALL, _LINE, _RET, STRACE_OUT, _unescape

NAME = re.compile(r"^[A-Za-z][A-Za-z0-9.]*[A-Za-z0-9]$")  # what can be the name of a package
PROC = re.compile(r"^/proc/[^/]+(/task/[^/]+)?$")
R_BINARY = re.compile(r"/exec/R$")  # its start looks once per library for LIB/translations/DESCRIPTION, the language files of R
PROBE = re.compile(r"^(.*)/([A-Za-z][A-Za-z0-9.]*)/(DESCRIPTION|Meta/package\.rds)$")  # what R tests to find an installed package
ARG = re.compile(r'"((?:[^"\\]|\\.)*)"|(?:AT_FDCWD|(?<![\w"])\d+)<((?:[^>\\]|\\.)*)>')
TWO = {"rename", "renameat", "renameat2", "link", "linkat"}
LINK = {"symlink", "symlinkat"}
CREATE = {"mkdir", "mkdirat", "mknod", "mknodat", "creat"}
REMOVE = {"unlink", "unlinkat", "rmdir"}
OPEN = {"open", "openat", "openat2", "creat"}
REMAP = {"mount", "umount", "umount2", "chroot", "pivot_root", "move_mount"}


def libraries(rscript: str, cwd: str | Path = ".") -> list[str]:
    """Libraries of a session that starts in this directory (a profile there can change them)."""
    p = subprocess.run([rscript, "-e", 'cat("\\n", paste0("LIB:", normalizePath(.libPaths()), "\\n"), sep = "")'], capture_output=True, text=True, check=True, cwd=cwd)
    return [x[4:] for x in p.stdout.splitlines() if x.startswith("LIB:/")]


def whole(d: str, n: str) -> bool:
    """Is this directory an installed package of this name?  Checks the two files that R reads to decide it."""
    try:
        text = Path(d, "DESCRIPTION").read_text(errors="replace")
        with open(f"{d}/Meta/package.rds", "rb") as f:
            b = f.read()
        b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else bz2.decompress(b) if b[:3] == b"BZh" else lzma.decompress(b) if b[:6] == b"\xfd7zXZ\0" else b
    except (OSError, EOFError, ValueError, zlib.error, lzma.LZMAError):
        return False
    return bool(re.search(rf"^Package: *{re.escape(n)} *$", text, re.M) and re.search(r"^Version: *\d", text, re.M) and re.search(r"^Built: *\S", text, re.M)) and n.encode() in b


def installed(libs: list[str]) -> dict[str, set[str]]:
    """Library -> packages that are installed in it.  A directory alone is not a package."""
    return {d: {n for n in (os.listdir(d) if os.path.isdir(d) else ()) if whole(f"{d}/{n}", n)} for d in libs}


def events(lines, cwd: str):
    """(name of the call, unnormalised absolute paths or None where the base is unknown, arguments, succeeded, path behind the returned descriptor, process)"""
    pending: dict[str, str] = {}
    at: dict[str, str] = {}
    moved = False  # did any process change its directory?
    for raw in lines:
        m = _LINE.match(raw.rstrip("\n"))
        if not m:
            continue
        pid, rest = m.groups()
        if rest.endswith("<unfinished ...>"):
            pending[pid] = rest[: -len("<unfinished ...>")].rstrip()
            continue
        if rest.startswith("<... "):
            if pid not in pending:
                continue
            rest = pending.pop(pid) + rest.split(" resumed>", 1)[-1]
        c = _CALL.match(rest)
        if not c:
            continue
        name, args = c.groups()
        r = list(_RET.finditer(args))
        if not r or r[-1][1] == "?":
            continue
        ok, body = r[-1][3] is None, args[: r[-1].start()]
        real = _unescape(r[-1][2]) if r[-1][2] else None
        if name in ("write", "writev"):
            continue
        if name == "connect":
            yield name, [], body, ok, None, pid
            continue
        if name == "fchdir":
            a = ARG.search(body)
            if ok and a and a[2]:
                at[pid], moved = _unescape(a[2]), True
            continue
        texts, base = [], None
        for a in ARG.finditer(body):
            if a[2] is not None:
                base = _unescape(a[2])
                if a[0].startswith("AT_FDCWD"):
                    at[pid] = base
                continue
            texts.append((_unescape(a[1]), base))
            base = None
            if len(texts) == (2 if name in TWO | LINK else 1):
                break
        if name in LINK and len(texts) == 2:
            text, texts = texts[0][0], texts[1:]
        else:
            text = body
        paths = []
        for s, b in texts:
            if s == "":
                continue  # the call concerns an open descriptor
            if not s.startswith("/"):
                b = b or at.get(pid) or (None if moved else cwd)
                s = f"{b}/{s}" if b and b.startswith("/") else None
            paths.append(s)
        yield name, paths, text, ok, real, pid
        if name == "chdir" and ok and paths:
            at.pop(pid, None)
            moved = True
            if paths[0]:
                at[pid] = os.path.realpath(paths[0])


class Walk:
    """Follows paths in the file system as it is after the run, with what the run changed on the way.

    `go(path)` gives the entries of libraries that the path passes, the places where it can end, and whether something on the way is unclear."""

    def __init__(self, libs: list[str]):
        self.cache: dict[str, tuple] = {}
        self.ids: dict[str, str | None] = {}
        self.libs = {}
        for d in reversed(libs):
            try:
                s = os.stat(d)
                self.libs[s.st_dev, s.st_ino] = d
            except OSError:
                pass
        self.links: dict[str, set[str]] = {}   # links that the script made: place -> targets
        self.went: dict[str, set[str]] = {}    # moved away: old place -> new path
        self.made: set[str] = set()            # files and directories that the script made
        self.passed: set[str] | None = None    # collects the places on the way
        self.remapped = False                  # did the run mount something or change its root?
        self.gone: set[str] = set()            # removed or overwritten, and not known to have been a plain file or directory of the script

    def library(self, d: str) -> str | None:
        if d not in self.ids:
            try:
                s = os.stat(d)
                self.ids[d] = self.libs.get((s.st_dev, s.st_ino))
            except OSError:
                self.ids[d] = None
        return self.ids[d]

    def kind(self, p: str) -> tuple:
        if p not in self.cache:
            try:
                self.cache[p] = ("link", os.readlink(p)) if os.path.islink(p) else ("there", None) if os.path.lexists(p) else ("missing", None)
            except OSError:
                self.cache[p] = ("missing", None)
        return self.cache[p]

    def go(self, path: str) -> tuple[list[tuple[str, str]], list[str], bool]:
        visits, ends, unclear = [], [], False
        todo = [("/", [c for c in reversed(path.split("/"))], 0)]
        steps = 0
        while todo:
            cur, rest, links = todo.pop()
            while True:
                steps += 1
                if steps > 5000 or links > 40:
                    return visits, ends, steps > 5000 or unclear
                if not rest:
                    ends.append(cur)
                    break
                c = rest.pop()
                if c in ("", "."):
                    continue
                if c == "..":
                    cur = os.path.dirname(cur)
                    continue
                if c in ("cwd", "root", "fd") and PROC.match(cur):
                    unclear |= bool(rest)  # means another place for another process
                    ends.append(f"{cur}/{c}")
                    break
                lib = self.library(cur)
                if lib:
                    visits.append((lib, c))
                new = f"{cur.rstrip('/')}/{c}"
                if self.passed is not None:
                    self.passed.add(new)
                kind, target = self.kind(new)
                for t in sorted(self.links.get(new, set()) - {target}):  # what the place was at another time
                    todo.append(("/" if t.startswith("/") else cur, [*rest, *reversed(t.split("/"))], links + 1))
                unclear |= new in self.gone  # something else may have been here
                if kind == "link":
                    cur, rest, links = "/" if target.startswith("/") else cur, [*rest, *reversed(target.split("/"))], links + 1
                    continue
                if kind == "missing" and new in self.made:  # a directory that the run made and removed, such as the temporary one of R
                    cur = new
                    continue
                if kind == "missing":
                    for p in sorted(self.went.get(new, ())):
                        todo.append(("/", [*rest, *reversed(p.split("/"))], links + 1))
                    ends.append("/".join([new, *reversed(rest)]))
                    break
                cur = new
        return visits, ends, unclear

    def places(self, path: str) -> list[str]:
        """Where the entry itself lies, without following it."""
        d, n = os.path.split(path.rstrip("/"))
        return [f"{x.rstrip('/')}/{n}" for x in self.go(d or "/")[1]]


def changes(w: Walk, calls: list) -> None:
    """What the run did to links, files and directories.  Collected before any lookup is judged, since a link can be removed or moved after it was used."""
    used: set[str] = set()  # places that the paths of the calls so far have passed
    for name, paths, text, ok, real, _ in calls:
        if ok and name in REMAP:
            w.remapped = True
        if None in paths or not paths:
            continue
        here = w.places(paths[-1])
        before = used.intersection(here)
        w.passed = used  # the next lines add what this call passes
        for p in paths:
            w.go(p)
        w.passed = None
        if not ok:
            continue
        if name in LINK:
            for e in here:
                w.links.setdefault(e, set()).add(text)
        elif name in CREATE or name in OPEN and "O_CREAT" in text:
            w.made |= {e for e in here if name not in OPEN or real is None or os.path.normpath(real) == e}
        elif name.startswith("rename"):
            w.gone |= {e for e in here if e in before and e not in w.made and e not in w.links}  # what was here before is lost
            if "RENAME_EXCHANGE" in text:
                w.gone |= {*here, *w.places(paths[0])}
            for e in w.places(paths[0]):
                w.went.setdefault(e, set()).add(paths[1])
                for x in here:  # a link that existed before; its target was relative to the old place
                    if w.kind(x)[0] == "link":
                        w.links.setdefault(e, set()).add(w.kind(x)[1])
                for t in list(w.links.get(e, ())):
                    for x in here:
                        w.links.setdefault(x, set()).add(t if t.startswith("/") else f"{os.path.dirname(e)}/{t}")
                if e in w.made:
                    w.made |= set(here)
        elif name in REMOVE:
            w.gone |= {e for e in here if e not in w.made and e not in w.links}


def judge(lines, cwd: str, libs: list[str], have: dict[str, set[str]]) -> dict:
    """Verdict from the lines of a trace.  ``have``: library -> packages installed in it before the run."""
    w, n_calls = Walk(libs), 0
    everywhere = set().union(*have.values()) if have else set()
    store = {os.path.realpath(f"{d}/{n}") for d, h in have.items() for n in h if os.path.islink(f"{d}/{n}")}  # a library can hold links to a cache; files below an installed package are no library
    up = {os.path.normpath(cwd)} | {str(p) for p in Path(os.path.normpath(cwd)).parents}  # the DESCRIPTION file of a project around the script is not a package
    asked, other, listed, changed, unclear, partly, used, network = [], [], [], [], [], [], set(), False
    inside = lambda p: any(p == s or p.startswith(s + "/") for s in store if s.rsplit("/", 1)[1] in p)  # noqa: E731
    add = lambda v, x: None if x in v else v.append(x)  # noqa: E731
    calls = list(events(lines, cwd))
    changes(w, calls)
    fresh: dict[str, set[str]] = {}  # process that has just started R -> libraries whose translations it has looked for
    for name, paths, text, ok, real, pid in calls:
        n_calls += 1
        if name in ("execve", "execveat") and ok:
            fresh.pop(pid, None)
            if paths and paths[0] and R_BINARY.search(paths[0]):
                fresh[pid] = set()
        if name == "connect":
            network |= ok or "sa_family=AF_INET" in text
            continue
        new_entry = name in CREATE | LINK | TWO or name in OPEN and "O_CREAT" in text
        for p in paths:
            if p is None:
                if not ok:
                    add(unclear, f"a relative path of {name}()")
                continue
            visits, ends, dark = w.go(p)
            if dark and name not in REMOVE:
                add(unclear, p)
            for lib, n in visits:
                if not NAME.match(n):
                    continue
                if n == "translations" and "base" in have.get(lib, ()):
                    continue  # the language files themselves, in the library of R
                if n == "translations" and pid in fresh and lib not in fresh[pid] and os.path.normpath(p).endswith("/translations/DESCRIPTION"):
                    fresh[pid].add(lib)
                    continue
                if n in have.get(lib, ()):
                    if ok:
                        used.add(n)
                elif n in everywhere:
                    add(partly, n)
                else:
                    add(asked, n)
            m = PROBE.match(os.path.normpath(p))
            if m and not any(n == m[2] or n in have.get(lib, ()) for lib, n in visits) and not (m[3] == "DESCRIPTION" and f"{m[1]}/{m[2]}" in up) and not inside(os.path.realpath(f"{m[1]}/{m[2]}")):
                add(other, m[1])
            if ok and name in OPEN and "O_PATH" not in text:
                for d in {real or "", *ends}:
                    if d and w.library(d):
                        add(listed, w.library(d))
            if ok and (new_entry or name in REMOVE):
                for e in {*w.places(p), *([real] if real and name in OPEN else [])}:
                    if w.library(os.path.dirname(e)) and not (name in OPEN and e.rsplit("/", 1)[1] in everywhere):
                        add(changed, w.library(os.path.dirname(e)))
    partly = [n for n in partly if n not in used]
    if w.remapped:
        add(unclear, "every path after a change of mounts or of the root")
    v = "no trace" if not n_calls else "undecided" if listed or changed or other or partly or unclear else "not stable" if asked else "stable"
    return {"verdict": v, "asked": asked, "listed": listed, "changed": changed, "other_directories": other, "looked_up_in_part": partly, "unclear": unclear[:5], "network": network}


def check(script: str | Path, rscript: str = "Rscript", libs: list[str] | None = None) -> dict:
    """Run the script once under the tracer."""
    script = Path(script).resolve()
    libs = libs or libraries(rscript, script.parent)
    have = installed(libs)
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
        say = {"listed": "it lists the library {}", "changed": "it changes the library {}", "other_directories": "it looks for packages in {}, which is not one of the libraries",
               "looked_up_in_part": "it looks for {} only in libraries that do not hold it", "unclear": "the place of {} is unclear"}
        why = [t.format(x) for k, t in say.items() for x in r.get(k, [])] + (["two runs differ"] if r.get("runs_agree") is False else [])
        print({"stable": "stable: the trace shows no lookup of a package that is not installed", "not stable": "not stable: looked up but not installed: " + ", ".join(r.get("asked", [])),
               "undecided": "undecided: " + "; ".join(why) + (". Looked up but not installed: " + ", ".join(r["asked"]) if r.get("asked") else ""), "no trace": "no trace: " + r.get("error", "")}[r["verdict"]])
        if r["status"]:
            print(f"the script ended with status {r['status']}; the verdict concerns the run up to this point")
        if r.get("network"):
            print("the script used the network or another running program; the verdict does not cover what it received")
    return {"stable": 0, "not stable": 1, "undecided": 2, "no trace": 3}[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
