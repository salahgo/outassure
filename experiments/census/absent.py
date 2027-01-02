"""Second pipeline (D165): findings of the census repeated in libraries from which the optional package is really absent, judged by all.equal() of base R.  -> workdir census/absent/ARM/CELL/*.rds, judged.tsv, judged2.tsv

usage: absent.py --arm main CELLS.jsonl [--jobs 16]      a cell: {"package", "topic", "optional", "steps": [i, ...], "functions": ["pkg::fn", ...]}
The library of a cell holds symbolic links to all packages except the optional one and those that require it.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import census as C  # noqa: E402

W, cran = C.W, C.cran
L = threading.Lock()


def hard():
    """package -> required packages, read from the descriptions with separate code"""
    f = W / "meta" / "hard.json"
    if not f.exists():
        import re
        out = {}
        for d in (W / "lib").iterdir():
            if (d / "DESCRIPTION").exists():
                t = re.sub(r"\n[ \t]+", " ", (d / "DESCRIPTION").read_text(errors="replace"))
                out[d.name] = sorted({re.sub(r"[\s(].*", "", x.strip()) for k in ("Depends", "Imports", "LinkingTo") for m in [re.search(rf"^{k}:(.*)$", t, re.M)] if m for x in m[1].split(",")} - {"", "R"})
        f.write_text(json.dumps(out))
    return json.loads(f.read_text())


H = hard()
REV: dict = {}
for p_, q_ in H.items():
    for x_ in q_:
        REV.setdefault(x_, set()).add(p_)


def gone(o):
    out, todo = set(), [o]
    while todo:
        p = todo.pop()
        if p not in out:
            out.add(p)
            todo += REV.get(p, ())
    return out


def view(o):
    """Directory of links to everything that can be installed without o."""
    v = W / "views" / o
    with L:
        if not v.exists():
            t = v.with_name("." + o)
            shutil.rmtree(t, ignore_errors=True)
            t.mkdir(parents=True)
            g = gone(o)
            for p in H:
                if p not in g:
                    os.symlink(f"/tk/all/{p}", t / p)
            t.rename(v)
    return v


def cell(c, arm):
    k = hashlib.sha256(json.dumps([c["package"], c["topic"], c["optional"], c["steps"], c["functions"]]).encode()).hexdigest()[:16]
    d = W / "absent" / arm / k
    if (d / "done").exists():
        return
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    (d / "cell.json").write_text(json.dumps(c))
    v = view(c["optional"])
    name = "tk-abs-" + k
    a = " ".join(f"'{x}'" for x in (c["package"], c["topic"], ",".join(map(str, c["steps"])), "|".join(c["functions"])))
    sh = "; ".join(f"R_LIBS={lib} timeout -k 5 150 Rscript --vanilla /tk/census/absent.R {a} /tk/out/{n}.rds > /tk/out/{n}.log 2>&1" for n, lib in (("full1", "/tk/all"), ("full2", "/tk/all"), ("absent", "/tk/view")))
    cmd = ["docker", "run", "--rm", "--name", name, "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-u", cran.user(), "--memory", "8g", "--memory-swap", "8g", "--cpus", "1", "--tmpfs", "/tmp:exec,size=2g"]
    for x, y in {"HOME": "/tmp", "FULL": "/tk/all", "LANG": "en_US.UTF-8", "TZ": "UTC", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NO_COLOR": "1", "COLUMNS": "80"}.items():
        cmd += ["-e", f"{x}={y}"]
    cmd += ["-v", f"{W}/lib:/tk/all:ro", "-v", f"{v}:/tk/view:ro", "-v", f"{C.HERE}:/tk/census:ro", "-v", f"{d}:/tk/out", cran.IMG, "sh", "-c", sh]
    try:
        subprocess.run(cmd, capture_output=True, timeout=600)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
    (d / "done").write_text("")


def judge(arm):
    for f in ("judge.R", "judge2.R"):
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", cran.user(), "--memory", "24g", "-e", "R_LIBS=/tk/all", "-v", f"{W}/lib:/tk/all:ro", "-v", f"{C.HERE}:/tk/census:ro", "-v", f"{W}/absent/{arm}:/tk/out", cran.IMG, "Rscript", "--vanilla", f"/tk/census/{f}", "/tk/out"], check=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("cells")
    a.add_argument("--arm", required=True)
    a.add_argument("--jobs", type=int, default=16)
    a = a.parse_args()
    cells = [json.loads(x) for x in open(a.cells)]
    print("cells", len(cells), flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(lambda c: cell(c, a.arm), cells))
    judge(a.arm)
    print("DONE", flush=True)
