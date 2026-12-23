"""TK5: generated adaptive programs against an independent evaluator (protocol D140).

A base program is a random list of operations over a small file tree.  It is traced in the container, packaged, and then
edited (operations, files, or both).  The edited program runs complete, in the shadow package and in the bare package;
the expected result comes from ``expected`` below, which never touches the file system.

usage: generated.py N SEED OUT [--jobs 8]
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from kit import HDD, _rel, package, sandbox

M = 9973
OPS = ("read", "exists", "count", "sizes", "tryread", "getsize", "child", "optimport", "chase", "newest", "link")
SRC = {
    "read": "acc = (acc * 31 + int(open('{f}').read())) % M",
    "exists": "acc = (acc * 31 + (7 if os.path.exists('{f}') else 3)) % M",
    "count": "acc = (acc * 31 + len(os.listdir('{d}'))) % M",
    "sizes": "acc = (acc * 31 + sum(os.path.getsize(p) for p in glob.glob('{d}/*'))) % M",
    "tryread": "try:\n        acc = (acc * 31 + int(open('{f}').read())) % M\n    except OSError:\n        acc = (acc * 31 + 1) % M",
    "getsize": "acc = (acc * 31 + (os.path.getsize('{f}') if os.path.isfile('{f}') else 5)) % M",
    "child": "r = subprocess.run(['cat', '{f}'], capture_output=True, text=True).stdout\n    acc = (acc * 31 + int(r or 2)) % M",
    "optimport": "try:\n        acc = (acc * 31 + importlib.import_module('{m}').K) % M\n    except ImportError:\n        acc = (acc * 31 + 4) % M",
    "chase": "L = sorted(glob.glob('{d}/*'))\n    acc = (acc * 31 + (int(open(L[acc % len(L)]).read()) if L else 6)) % M",
    "link": "p = tempfile.mkdtemp() + '/x'\n    os.symlink(os.path.abspath('{d}'), p)\n    try:\n        acc = (acc * 31 + int(open(p + '/' + '{f}'.split('/')[1]).read())) % M\n    except OSError:\n        acc = (acc * 31 + 8) % M",
    "newest": "L = sorted(glob.glob('{d}/*'), key=lambda p: (os.path.getsize(p), p))\n    acc = (acc * 31 + (int(open(L[-1]).read()) if L else 6)) % M",
}


def content(v: int, pad: int) -> str:
    return str(v) + "\n" * pad


def rand_op(rng):
    d = f"d{rng.randrange(3)}"
    return {"op": rng.choice(OPS), "d": d, "f": f"{d}/f{rng.randrange(6)}", "m": f"opt{rng.randrange(4)}"}


def base(rng):
    files = {f"d{d}/f{i}": [rng.randrange(1000), rng.randrange(1, 6)] for d in range(3) for i in range(6)
             if rng.random() < 0.7}
    mods = {f"opt{i}": rng.randrange(1000) for i in range(4) if rng.random() < 0.6}
    return {"files": files, "mods": mods, "ops": [rand_op(rng) for _ in range(rng.randrange(2, 5))]}


def edit(rng, s):
    s = json.loads(json.dumps(s))
    touched = set()
    for _ in range(rng.randrange(1, 3)):
        k = rng.random()
        if k < 0.6:
            i = rng.randrange(len(s["ops"]) + 1)
            s["ops"][i:i + rng.randrange(2)] = [rand_op(rng)]
        elif k < 0.8:  # write a file (new or existing)
            f = f"d{rng.randrange(3)}/f{rng.randrange(6)}"
            s["files"][f] = [rng.randrange(1000), rng.randrange(1, 6)]
            touched.add(f)
        elif s["files"]:  # delete a file
            f = rng.choice(sorted(s["files"]))
            del s["files"][f]
            touched.discard(f)
    return s, touched


def expected(s) -> int:
    acc, F = 1, s["files"]
    size = {f: len(str(v)) + p for f, (v, p) in F.items()}
    for o in s["ops"]:
        k, f = o["op"], o["f"]
        inside = sorted(x for x in F if x.startswith(o["d"] + "/"))
        if k in ("read",):
            if f not in F:
                return -1
            x = F[f][0]
        elif k == "exists":
            x = 7 if f in F else 3
        elif k == "count":
            x = len(inside)
        elif k == "sizes":
            x = sum(size[i] for i in inside)
        elif k == "tryread":
            x = F[f][0] if f in F else 1
        elif k == "getsize":
            x = size.get(f, 5)
        elif k == "child":
            x = F[f][0] if f in F else 2
        elif k == "link":
            x = F[f][0] if f in F else 8
        elif k == "optimport":
            x = s["mods"].get(o["m"], 4)
        elif k == "chase":
            x = F[inside[acc % len(inside)]][0] if inside else 6
        else:
            x = F[max(inside, key=lambda p: (size[p], p))][0] if inside else 6
        acc = (acc * 31 + x) % M
    return acc


def reads_of(s) -> set:
    """Files whose content the complete run requests, by the same independent semantics."""
    F, out, t = s["files"], set(), json.loads(json.dumps(s))
    for i, o in enumerate(s["ops"]):
        t["ops"] = s["ops"][:i]
        acc = expected(t)
        inside = sorted(x for x in F if x.startswith(o["d"] + "/"))
        size = {f: len(str(v)) + p for f, (v, p) in F.items()}
        if o["op"] in ("read", "tryread", "child", "link"):
            if o["f"] in F:
                out.add(o["f"])
            elif o["op"] == "read":
                break
        elif o["op"] == "optimport" and o["m"] in s["mods"]:
            out.add(o["m"] + ".py")
        elif o["op"] == "chase" and inside:
            out.add(inside[acc % len(inside)])
        elif o["op"] == "newest" and inside:
            out.add(max(inside, key=lambda p: (size[p], p)))
    return out


def write(s, root: Path):
    shutil.rmtree(root, ignore_errors=True)
    for d in range(3):
        (root / f"d{d}").mkdir(parents=True)
    for f, (v, p) in s["files"].items():
        (root / f).write_text(content(v, p))
    for m, k in s["mods"].items():
        (root / f"{m}.py").write_text(f"K = {k}\n")
    body = "\n    ".join(SRC[o["op"]].format(**o) for o in s["ops"])
    (root / "prog.py").write_text("import glob, importlib, os, subprocess, tempfile\n\nM = 9973\n\n\ndef main(cfg, ctx):\n"
                                  f"    acc = 1\n    {body}\n    return {{'v': acc}}\n")


def execute(tree: Path, out: Path):
    job = {"state": "gen", "task": "main", "replicate": 0, "seed": 0, "fn": "prog:main", "config": {}, "roots": {},
           "harness_dir": sandbox.STATE, "out_dir": sandbox.OUT + "/artifacts", "cwd": sandbox.STATE}
    r = sandbox.run(job, [(str(tree), sandbox.STATE, "ro")], "/usr/bin/python3.12", out, {}, 120)
    # an uncaught OSError of a "read" operation is the expected failure -1 of the complete program
    v = r["outputs"].get("v") if r["status"] == "ok" else -1
    return v, sandbox.flagged(r["trace"]), r


def one(args):
    i, seed, work = args
    rng = random.Random(f"{seed}/{i}")
    w = work / f"p{i}"
    s0 = base(rng)
    s1, touched = edit(rng, s0)
    write(s0, w / "base")
    write(s1, w / "full")
    v0, _, r0 = execute(w / "base", w / "o0")
    v1, _, r1 = execute(w / "full", w / "o1")
    kept = _rel(r0["trace"].reads, sandbox.STATE)
    ent = package.scan(w / "full")
    new = {"prog.py"} | touched | {f for f in s1["files"] if s1["files"][f] != s0["files"].get(f)}
    drop = {f for f, e in ent.items() if e[0] == "f"} - kept - new
    row = {"i": i, "expected_base": expected(s0), "base": v0, "expected": expected(s1), "full": v1,
           "dropped": sorted(drop), "reads_dropped": sorted(reads_of(s1) & drop), "ops": [o["op"] for o in s1["ops"]]}
    for mode in ("shadow", "bare"):
        shutil.rmtree(w / mode, ignore_errors=True)
        dirs = {f"d{d}" for d in range(3)}
        package.build(w / "full", w / mode, set(f for f, e in ent.items() if e[0] == "f") - drop, mode, ent, link=False,
                      dirs_seen=dirs)
        v, fl, r = execute(w / mode, w / ("o_" + mode))
        row[mode] = v
        row[mode + "_status"] = r["status"]
        row[mode + "_flags"] = fl
    subprocess.run(["chmod", "-R", "u+rw", str(w)])
    shutil.rmtree(w)
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("n", type=int)
    ap.add_argument("seed", type=int)
    ap.add_argument("out")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    work = HDD / "generated" / str(a.seed)
    with ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(one, [(i, a.seed, work) for i in range(a.n)]))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("".join(json.dumps(r) + "\n" for r in rows))
    ok = [r for r in rows if r["full"] == r["expected"] and r["base"] == r["expected_base"]]
    print("oracle agrees", len(ok), "/", len(rows))
    for m in ("shadow", "bare"):
        print(m, "unflagged wrong", sum(r[m] != r["expected"] and not r[m + "_flags"] for r in rows),
              "of these completed", sum(r[m] != r["expected"] and not r[m + "_flags"] and r[m + "_status"] == "ok" for r in rows),
              "flagged", sum(bool(r[m + "_flags"]) for r in rows))
    print("flag == predicted", sum(bool(r["shadow_flags"]) == bool(r["reads_dropped"]) for r in rows), "/", len(rows))
