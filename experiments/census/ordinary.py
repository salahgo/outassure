"""What do ordinary checks see of the changes that the census found?  (D173, M1)  -> results/census/ordinary_{examples,tests}.jsonl

usage: ordinary.py examples|tests|removed [--jobs 14]
examples   the whole help page, as `R CMD check` runs it (with \\donttest), three times in the complete library and once without the optional package and everything that requires it:
           exit status, new lines on standard error, stable printed lines that differ.  Units: strict findings, findings that the second program refuted, units without a difference.
tests      the scripts in tests/ of the source package, in both libraries, with NOT_CRAN unset (as on CRAN) and set (as developers run them): exit status, failures, skipped and passed tests.
           Packages with a strict finding.  Sources come from the same snapshot.
Only one optional package is removed, CRAN removes all at once.  So this is a proxy for such a check with regard to one package.  Needs the work directory of the census.  Resumable."""
import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import tarfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import analyse as a
import absent as B  # noqa: E402
from final import strict  # noqa: E402

W, cran, L = B.W, B.cran, threading.Lock()
key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731


def docker(lib, out, cmd, env=(), limit=600):
    """(exit status, standard output, standard error, seconds)"""
    name = "tk-ord-" + hashlib.sha256(f"{out}{time.time()}".encode()).hexdigest()[:14]
    c = ["docker", "run", "--rm", "--name", name, "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-u", cran.user(), "--memory", "12g", "--cpus", "2", "--tmpfs", "/tmp:exec,size=4g"]
    for k, v in {"HOME": "/tmp", "R_LIBS": "/tk/lib", "FULL": "/tk/all", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NO_COLOR": "1", "COLUMNS": "80", "_R_CHECK_LIMIT_CORES_": "TRUE", **dict(env)}.items():
        c += ["-e", f"{k}={v}"]
    c += ["-v", f"{W}/lib:/tk/all:ro", "-v", f"{lib}:/tk/lib:ro", "-v", f"{out}:/w", "-w", "/w", cran.IMG, "sh", "-c", cmd]
    t = time.time()
    try:
        p = subprocess.run(c, capture_output=True, timeout=limit)
        return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace"), round(time.time() - t, 1)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        return "timeout", "", "", round(time.time() - t, 1)


def examples():
    F = json.loads((a.RES / "final.json").read_text())
    U = {key(x): ("strict", x["topic"]) for x in F if strict(x)}
    U |= {key(x): ("refuted", x["topic"]) for x in F if x["purpose"] == "result" and x["persists"] and x["final"] == "refuted"}
    for c in map(json.loads, open(a.RES / "raw/cells.jsonl")):
        if c["group"] == "same":
            U.setdefault((c["package"], c["functions"][0], c["optional"]), ("same", c["topic"]))
    T = {}
    for (p, f, o), (g, t) in U.items():
        T.setdefault((p, t, o), []).append([f, g])
    return [{"package": p, "topic": t, "optional": o, "units": u} for (p, t, o), u in sorted(T.items())]


def one_example(c):
    d = W / "ordinary/examples" / hashlib.sha256(json.dumps([c["package"], c["topic"], c["optional"]]).encode()).hexdigest()[:16]
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    (d / "x.R").write_text(f"""library({c['package']}); options(device.ask.default = FALSE, width = 80, browser = "false", timeout = 5); grDevices::pdf(NULL); set.seed(1)
source("ex.R", echo = TRUE, max.deparse.length = Inf, keep.source = TRUE)
""")
    mk = f"""Rscript --vanilla -e 'db <- tools::Rd_db("{c['package']}", lib.loc = "/tk/all"); tools::Rd2ex(db[["{c['topic']}.Rd"]], "ex.R", commentDonttest = FALSE)' >/dev/null 2>&1; """
    R = [docker(W / "lib", d, mk + "Rscript --vanilla x.R") for _ in range(3)] + [docker(B.view(c["optional"]), d, "Rscript --vanilla x.R")]
    with gzip.open(d / "runs.json.gz", "wt") as g:
        json.dump(R, g)
    full, less = R[:3], R[3]
    out = {**c, "status": [r[0] for r in R], "seconds": [r[3] for r in R]}
    lines = [r[1].split("\n") for r in full]
    if all(r[0] == 0 for r in full) and less[0] == 0:
        x = less[1].split("\n")
        if len({len(v) for v in lines}) > 1:
            out["printed"] = None  # complete runs differ in length
        elif len(x) != len(lines[0]):
            out["printed"] = -1
        else:
            out["printed"] = sum(x[i] != lines[0][i] for i in range(len(x)) if len({v[i] for v in lines}) == 1)
    seen = {v for r in full for v in r[2].split("\n")}
    new = [v for v in less[2].split("\n") if v.strip() and v not in seen]
    out["new_messages"], out["named"] = new[:6], sum(bool(re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(c["optional"]), v)) for v in new)
    return out


def removed():
    """Lines on standard error that all complete runs print and the reduced run does not, from the stored streams (D175)."""
    out = []
    for c in map(json.loads, open(a.RES / "ordinary_examples.jsonl")):
        d = W / "ordinary/examples" / hashlib.sha256(json.dumps([c["package"], c["topic"], c["optional"]]).encode()).hexdigest()[:16]
        R = json.load(gzip.open(d / "runs.json.gz", "rt"))
        e = [set(r[2].split("\n")) for r in R]
        out.append({k: c[k] for k in ("package", "topic", "optional", "units")} | {"removed": sorted(x for x in set.intersection(*e[:3]) - e[3] if x.strip())[:6], "printed_varies": len({r[1] for r in R[:3]}) > 1, "like_a_complete_run": R[3][1:3] in [r[1:3] for r in R[:3]]})
    (a.RES / "ordinary_removed.jsonl").write_text("".join(json.dumps(x) + "\n" for x in out))


def tests():
    F = [x for x in json.loads((a.RES / "final.json").read_text()) if strict(x)]
    return [{"package": p, "optional": o, "first_party": sorted({x["first_party"] for x in F if (x["package"], x["optional"]) == (p, o)})} for p, o in sorted({(x["package"], x["optional"]) for x in F})]


def source(p, v):
    """Directory of the source package from the snapshot."""
    d = W / "sources" / p
    if not d.exists():
        f = d.with_suffix(".tar.gz")
        f.parent.mkdir(exist_ok=True)
        for k in range(8):
            try:
                f.write_bytes(urllib.request.urlopen(f"{cran.REPO.replace('/__linux__/jammy', '').replace('/__linux__/noble', '')}/src/contrib/{p}_{v}.tar.gz", timeout=120).read())
                t = d.with_name("." + p)
                shutil.rmtree(t, ignore_errors=True)
                with tarfile.open(f) as z:
                    z.extractall(t, filter="data")
                (t / p).rename(d)
                break
            except Exception as e:
                err = repr(e)[:120]
                time.sleep(5 * (k + 1))
        else:
            raise OSError(err)
    return d


IX = cran.index()
SUM = re.compile(r"\[ FAIL (\d+) \| WARN (\d+) \| SKIP (\d+) \| PASS (\d+) \]")


def one_test(c):
    s = source(c["package"], IX[c["package"]]["version"])
    top = sorted(f.name for f in (s / "tests").glob("*.[Rr]")) if (s / "tests").is_dir() else []
    out = {**c, "version": IX[c["package"]]["version"], "files": top, "reference_output": sorted(str(f.relative_to(s)) for f in (s / "tests").rglob("*.Rout.save")) if top or (s / "tests").is_dir() else [], "runs": []}
    for mode in ("cran", "developer") if top else ():
        for lib, view in (("complete", W / "lib"), ("complete again", W / "lib"), ("reduced", B.view(c["optional"]))):
            d = W / "ordinary/tests" / c["package"] / c["optional"] / f"{mode} {lib}".replace(" ", "_")
            shutil.rmtree(d, ignore_errors=True)
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(s / "tests", d / "tests")
            r = {"mode": mode, "library": lib, "files": {}}
            for f in top:
                st, o, e, sec = docker(view, d, f"cd tests && Rscript --vanilla '{f}'", [("NOT_CRAN", "true")] if mode == "developer" else [], 900)
                m = SUM.findall(o + e)
                r["files"][f] = {"status": st, "seconds": sec, "testthat": [int(x) for x in m[-1]] if m else None, "tail": (o + e)[-1500:] if st not in (0,) else ""}
                with gzip.open(d / f"{f}.out.gz", "wt") as g:
                    g.write(o + "\n==stderr==\n" + e)
            shutil.rmtree(d / "tests", ignore_errors=True)
            out["runs"].append(r)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what")
    ap.add_argument("--jobs", type=int, default=14)
    ap = ap.parse_args()
    if ap.what == "removed":
        raise SystemExit(removed())
    todo, f = {"examples": (examples, one_example), "tests": (tests, one_test)}[ap.what]
    todo, out = todo(), a.RES / f"ordinary_{ap.what}.jsonl"
    ident = lambda c: (c["package"], c.get("topic"), c["optional"])  # noqa: E731
    done = {ident(json.loads(x)) for x in open(out)} if out.exists() else set()
    todo = [c for c in todo if ident(c) not in done]
    print("to do", len(todo), flush=True)
    n = [0]

    def g(c):
        try:
            r = f(c)
            with L, open(out, "a") as h:
                h.write(json.dumps(r) + "\n")
        except Exception as e:
            print("EXC", ident(c), repr(e)[:300], flush=True)
        with L:
            n[0] += 1
            if n[0] % 20 == 0:
                print(n[0], flush=True)
    with ThreadPoolExecutor(ap.jobs) as ex:
        list(ex.map(g, todo))
    print("DONE", flush=True)
