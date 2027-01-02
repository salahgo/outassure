"""Random tests of the command `stable` against the truth.  (D170)  Needs the R image.

usage: fuzz_stable.py [--cases 6000] [--r-cases 600] [--seed 170] [--code DIR] [--save LABEL=FILE]      --code: another version of the package (a directory that holds src/)

A case draws three libraries whose entry `oo` is missing, an empty, incomplete or damaged directory, a file, or a link that leads somewhere or nowhere; links to libraries and to the package from outside;
and a script of one to four random lookups with random spellings of the paths, some of which change files or links first.  The command judges the script.  Then `oo` (in one case of nine called `translations`) is installed in a random
library and the script runs again from the same start.  A case fails if the verdict was "stable" and the script then prints something else.  Scripts are written in Python, which starts fast and
uses the same system calls, and in R.  Lookups of size, link count and time of a library are not drawn: they are the documented limit."""
import argparse
import collections
import json
import os
import random
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DESC = "Package: {0}\nVersion: 1.0\nTitle: T\nDescription: D.\nLicense: MIT\nAuthor: A\nMaintainer: A <a@b.c>\n"


def called(seed):
    """The name of the package that is absent.  R itself looks for `translations` when it starts."""
    return "translations" if seed % 9 == 0 else "oo"


def world(w, rnd, store, oo="oo"):
    """The same files for the same random state."""
    shutil.rmtree(w, ignore_errors=True)
    for d in ("l1", "l2", "l3", "p/sub", "x/full", "x/empty"):
        (w / d).mkdir(parents=True)
    for n in ("pp", "qq"):
        shutil.copytree(f"{store}/{n}", w / rnd.choice(("l1", "l2", "l3")) / n)
    for i in (1, 2, 3):
        e, k = w / f"l{i}/{oo}", rnd.choice(("none",) * 7 + ("empty", "description", "meta", "damaged", "unbuilt", "file", "link away", "link next", "link empty", "link self"))
        if k in ("empty", "description", "meta", "damaged", "unbuilt"):
            e.mkdir()
            if k in ("description", "unbuilt"):
                (e / "DESCRIPTION").write_text(DESC.format(oo))
            if k in ("meta", "damaged", "unbuilt"):
                (e / "Meta").mkdir()
            if k in ("damaged", "unbuilt"):
                (e / "Meta/package.rds").write_bytes(b"")
            if k == "damaged":
                (e / "DESCRIPTION").write_text("")
        elif k == "file":
            e.write_text("")
        elif k.startswith("link"):
            e.symlink_to({"link away": "/nowhere/oo", "link next": f"../l{i % 3 + 1}/{oo}", "link empty": "../x/empty", "link self": oo}[k])
    lib = lambda: f"l{rnd.randint(1, 3)}"  # noqa: E731
    for n, t in {"alias": lib(), "alias2": "alias", "p/lib": f"../{lib()}", "p/pkg": f"../{lib()}/{oo}", "p/desc": f"../{lib()}/{oo}/DESCRIPTION", "p/far": f"{w}/{lib()}/{oo}/Meta/package.rds", "p/via": f"../{lib()}/{oo}/..", "p/chain": "pkg", "p/up": "..", "x/full/back": f"../../{lib()}"}.items():
        (w / n).symlink_to(t)


def install(w, rnd, store, oo="oo"):
    d = w / f"l{rnd.randint(1, 3)}" / oo
    if d.is_symlink() or d.is_file():
        d.unlink()
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(f"{store}/{oo}", d)


def spelled(w, rnd):
    """A path that may lead to the package, seen from the directory p."""
    root = rnd.choice([f"{w}/l1", f"{w}/l2", f"{w}/l3", "../l1", "../l2", "../l3", f"{w}/alias", "../alias2", "lib", "via", "up/l1", "up/l2/../l3", "../x/full/back", f"{w}/p/sub/../lib", "./lib/.", f"/proc/self/root{w}/l1", f"{w}//l2/"])
    tail = rnd.choice(["oo"] * 6 + ["oo/DESCRIPTION"] * 3 + ["oo/Meta/package.rds", "oo/..", "oo/../pp", "pp/../oo", "./oo", "oo/", "oo/.", "oo/Meta/../DESCRIPTION", "pp", "pp/DESCRIPTION", "qq/none", "zz/../oo"])
    return rnd.choice([f"{root}/{tail}"] * 5 + ["pkg", "desc", "far", "chain", "pkg/DESCRIPTION", "chain/..", "pkg/../pp", "sub/../pkg"])


def python(w, rnd):
    L = ["import os, glob, subprocess", f"os.chdir({str(w / 'p')!r})", "def t(f):\n    try: print(f())\n    except Exception as e: print(type(e).__name__, getattr(e, 'errno', ''))"]
    for k in range(rnd.randint(1, 4)):
        p = spelled(w, rnd)
        d, n = os.path.split(p)
        L.append(rnd.choice([f"t(lambda: os.path.exists({p!r}))", f"t(lambda: os.path.isdir({p!r}))", f"t(lambda: os.path.lexists({p!r}))", f"t(lambda: os.path.isfile({p!r}))", f"t(lambda: os.access({p!r}, os.R_OK))", f"t(lambda: len(open({p!r}).read()))",
                             f"t(lambda: os.stat({p!r}).st_mode & 0o170000)", f"t(lambda: sorted(os.listdir({p!r})))", f"t(lambda: sorted(glob.glob({p!r} + '*')))", f"t(lambda: os.readlink({p!r}))", f"t(lambda: subprocess.run(['test', '-e', {p!r}]).returncode)",
                             f"t(lambda: subprocess.run('cd {d or '.'} && test -e ./{n}', shell=True, stderr=subprocess.DEVNULL).returncode)", f"t(lambda: [os.path.exists(os.path.join(l, 'oo', 'DESCRIPTION')) for l in ('../l1', '../l2', '../l3')])",
                             f"t(lambda: next((i for i, l in enumerate(('../l1', '../l2', '../l3')) if os.path.exists(l + '/oo/DESCRIPTION')), None))", f"os.chdir({d or '.'!r}) if os.path.isdir({d or '.'!r}) else None\nt(lambda: os.path.exists({n or '.'!r}))\nos.chdir({str(w / 'p')!r})",
                             f"d = os.open({d or '.'!r}, os.O_PATH) if os.path.isdir({d or '.'!r}) else None\nt(lambda: d and os.stat({n or '.'!r}, dir_fd=d).st_mode & 0o170000)", f"os.symlink({p!r}, 'new{k}')\nt(lambda: os.path.exists('new{k}'))\nos.unlink('new{k}')",
                             f"os.symlink({d or '.'!r}, 'dir{k}')\nos.rename('dir{k}', 'sub/dir{k}') if {k} % 2 else None\nt(lambda: os.path.exists(('sub/' if {k} % 2 else '') + 'dir{k}/{n}'))\nos.unlink(('sub/' if {k} % 2 else '') + 'dir{k}')",
                             f"t(lambda: os.path.exists('pkg'))\nos.unlink('pkg')\nopen('pkg', 'w').close()", f"t(lambda: os.path.exists('pkg'))\nopen('plain{k}', 'w').close()\nos.replace('plain{k}', 'pkg')", f"t(lambda: os.path.exists('chain/DESCRIPTION'))\nos.symlink('/nowhere', 'nl{k}')\nos.replace('nl{k}', 'chain')", f"t(lambda: os.path.isdir('lib/oo'))\nos.symlink('sub', 'nd{k}')\nos.replace('nd{k}', 'lib')\nt(lambda: os.path.isdir('lib/oo'))",
                             f"os.rename('pkg', 'sub/pkg2') if os.path.lexists('pkg') else None\nt(lambda: os.path.exists('sub/pkg2'))", f"t(lambda: os.mkdir({p!r}))", f"t(lambda: open({p!r}, 'x').close())",
                             f"os.mkdir('tmp{k}')\nos.symlink(os.path.abspath({d or '.'!r}), 'tmp{k}/a')\nt(lambda: os.path.exists('tmp{k}/a/{n}'))\nsubprocess.run(['rm', '-r', 'tmp{k}'])", f"os.makedirs('a{k}/b')\nos.symlink(os.path.realpath({d or '.'!r}) + '/{n}', 'a{k}/b/c')\nos.rename('a{k}', 'sub/a{k}')\nt(lambda: os.path.exists('sub/a{k}/b/c'))\nsubprocess.run(['rm', '-r', 'sub/a{k}'])",
                             f"os.link('pkg', 'hard{k}', follow_symlinks=False) if os.path.islink('pkg') else None\nt(lambda: os.path.exists('hard{k}'))\nos.unlink('hard{k}') if os.path.lexists('hard{k}') else None",
                             f"t(lambda: os.path.realpath({p!r}, strict=True) != '')", f"t(lambda: sum(len(f) for _, _, f in os.walk({d or '.'!r})))"]))
    return "\n".join(L) + "\n"


def r_code(w, rnd):
    L = [f"setwd({json.dumps(str(w / 'p'))})", "t <- function(e) tryCatch(print(suppressWarnings(e)), error = function(e) cat('error\\n'))"]
    for k in range(rnd.randint(1, 4)):
        p = spelled(w, rnd)
        d = os.path.dirname(p) or "."
        q, e = json.dumps(p), json.dumps(d)
        L.append(rnd.choice(["t(requireNamespace('oo', quietly = TRUE))", "t(suppressMessages(require('oo', quietly = TRUE, character.only = TRUE)))", "t(length(find.package('oo', quiet = TRUE)))", "t(nzchar(system.file(package = 'oo')))", "t(nzchar(system.file('DESCRIPTION', package = 'oo')))",
                             "t(as.character(packageVersion('oo')))", "t(is.list(packageDescription('oo')))", f"t(length(find.package('oo', lib.loc = {e}, quiet = TRUE)))", f"t(requireNamespace('oo', lib.loc = {e}, quietly = TRUE))", "t(length(find.package('oo', lib.loc = .libPaths()[2], quiet = TRUE)))",
                             f"t(file.exists({q}))", f"t(dir.exists({q}))", f"t(file.info({q})$isdir)", f"t(unname(file.access({q}, 4)))", f"t(length(list.files({q})))", f"t(length(Sys.glob(paste0({q}, '*'))))", f"t(length(readLines({q})))", f"t(nzchar(Sys.readlink({q})))", "t('oo' %in% rownames(installed.packages()))",
                             "t('oo' %in% .packages(all.available = TRUE))", "t(requireNamespace('pp', quietly = TRUE))", f"invisible(file.symlink({q}, 'new{k}')); t(file.exists('new{k}')); invisible(file.remove('new{k}'))", f"invisible(file.symlink(normalizePath({e}), file.path(tempdir(), 'd{k}'))); t(file.exists(file.path(tempdir(), 'd{k}', basename({q}))))", f"invisible(file.copy('script.R', tempdir())); t(length(list.files(tempdir())) > 0)", f"t(dir.exists('pkg')); invisible(file.copy('script.R', 'plain{k}')); invisible(file.rename('plain{k}', 'pkg'))", f"t(unlist(parallel::mclapply(1:2, function(i) length(find.package('oo', quiet = TRUE)))))", f"t(system('Rscript -e \"cat(requireNamespace(\\\\\\\"oo\\\\\\\", quietly = TRUE))\"', intern = TRUE))", f".libPaths(c({e}, .libPaths())); t(requireNamespace('oo', quietly = TRUE))", f"t(system('test -e {p}'))",
                             "t(any(file.exists(file.path(.libPaths(), 'oo'))))", "t(tryCatch(oo::k(), error = function(e) 0))"]))
    return "\n".join(L) + "\n"


def case(x):
    kind, seed, store, base = x
    from outassure import stable
    w = Path(base) / f"{kind}{seed}"
    world(w, random.Random(f"w{seed}"), store, called(seed))
    oo = called(seed)
    code = re.sub(r"\boo\b", oo, {"python": python, "R": r_code}[kind](w, random.Random(f"s{seed}")))
    name = {"python": "python3", "R": "Rscript"}[kind]
    (w / "p/script.R").write_text(code)
    libs = [f"{w}/l{i}" for i in (1, 2, 3)]
    env = {**os.environ, "R_LIBS": ":".join(libs)}
    run = lambda: (lambda p: (p.stdout, p.returncode))(subprocess.run([name, "script.R"], cwd=w / "p", env=env, capture_output=True, timeout=120))  # noqa: E731
    os.environ["R_LIBS"] = env["R_LIBS"]  # one case per process
    b = stable.check(w / "p/script.R", name, libs if kind == "python" else None)
    world(w, random.Random(f"w{seed}"), store, called(seed))
    (w / "p/script.R").write_text(code)
    again = run()
    world(w, random.Random(f"w{seed}"), store, called(seed))
    (w / "p/script.R").write_text(code)
    install(w, random.Random(f"i{seed}"), store, oo)
    a = run()
    shutil.rmtree(w, ignore_errors=True)
    out = {"kind": kind, "seed": seed, "verdict": b["verdict"], "same": a == again, "traced_same": (b["stdout"].encode(), b["status"]) == again}
    if b["verdict"] == "stable" and a != again:
        out |= {"code": code, "before": again[0].decode(errors="replace"), "after": a[0].decode(errors="replace")}
    return out


def inside(a):
    from concurrent.futures import ProcessPoolExecutor
    store = "/tmp/store"
    for n in ("oo", "translations", "pp", "qq"):
        d = Path(f"/tmp/src/{n}/R")
        d.mkdir(parents=True)
        (d.parent / "DESCRIPTION").write_text(DESC.format(n))
        (d.parent / "NAMESPACE").write_text("export(k)\n")
        (d / "k.R").write_text("k <- function() 1\n")
    Path(store).mkdir()
    subprocess.run(["R", "CMD", "INSTALL", "--no-test-load", "-l", store, "/tmp/src/oo", "/tmp/src/translations", "/tmp/src/pp", "/tmp/src/qq"], check=True, capture_output=True)
    X = [(k, a.seed * 10**6 + i, store, "/tmp/w") for k, n in (("python", a.cases), ("R", a.r_cases)) for i in range(n)]
    with ProcessPoolExecutor(a.jobs) as ex:
        for r in ex.map(case, X, chunksize=4):
            print(json.dumps(r), flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--cases", type=int, default=6000)
    a.add_argument("--r-cases", type=int, default=600)
    a.add_argument("--seed", type=int, default=170)
    a.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 1))
    a.add_argument("--save")
    a.add_argument("--code")
    a.add_argument("--inside", action="store_true")
    a.add_argument("--show", type=int, default=4)
    a = a.parse_args()
    if a.inside:
        return inside(a)
    import census as C
    src = C.HERE
    while not (src / "src").is_dir():
        src = src.parent
    cmd = ["docker", "run", "--rm", "--network", "none", "-u", C.cran.user(), "--tmpfs", "/tmp:exec,size=4g", "-e", "HOME=/tmp", "-e", "PYTHONPATH=/code/src", "-v", f"{Path(a.code).resolve() if a.code else src}:/code:ro", "-v", f"{Path(__file__).resolve()}:/fuzz.py:ro", C.cran.IMG,
           "python3", "/fuzz.py", "--inside", "--cases", str(a.cases), "--r-cases", str(a.r_cases), "--seed", str(a.seed), "--jobs", str(a.jobs)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    R = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
    if p.returncode or len(R) != a.cases + a.r_cases:
        sys.exit(f"incomplete: {len(R)} cases\n{p.stderr[-2000:]}")
    bad = [r for r in R if "code" in r]
    for k in ("python", "R"):
        S = [r for r in R if r["kind"] == k]
        c = collections.Counter((r["verdict"], "same" if r["same"] else "other") for r in S)
        print(f"{k}: {len(S)} scripts;", "; ".join(f"{v}, {s} output after the installation: {n}" for (v, s), n in sorted(c.items())), f"; false certificates: {sum(r['kind'] == k for r in bad)}; run under the tracer differs: {sum(not r['traced_same'] for r in S)}")
    if a.save:  # LABEL=FILE
        label, f = a.save.split("=", 1)
        D = json.loads(Path(f).read_text()) if Path(f).exists() else {}
        D[label] = {"seed": a.seed, **{k: {"cases": len(S), "changed": sum(not r["same"] for r in S), "changed and certified": sum(r["verdict"] == "stable" and not r["same"] for r in S), "certified": sum(r["verdict"] == "stable" for r in S), "undecided": sum(r["verdict"] == "undecided" for r in S)}
                                    for k in ("python", "R") for S in [[r for r in R if r["kind"] == k]]}}
        Path(f).write_text(json.dumps(D, indent=1))
    for r in bad[: a.show]:
        print("FALSE", r["kind"], r["seed"], "\n" + r["code"], "before:", r["before"], "after:", r["after"])
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
