"""Puts the repetition of D165 A7 (arm main7) into the records of the census.  usage: amend7.py merge | confirm | cells

merge      main.jsonl.gz -> preA7/; the records of the repeated packages replace the old ones
confirm    after `census.py --arm confirm` with the list that merge writes (workdir confirm7.txt, arm confirm7 with six controls): the same for confirm.jsonl.gz
cells      new silent units without a cell -> workdir cells_main7.jsonl"""
import gzip
import json
import subprocess
import sys

import analyse as a
import census as C

OLD, W = a.RES / "preA7", C.W
OLD.mkdir(exist_ok=True)
key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731


def replace(arm, new):
    src = OLD / f"{arm}.jsonl.gz"
    if not src.exists():
        src.write_bytes((a.RES / f"{arm}.jsonl.gz").read_bytes())
    a.collect(new)
    N = {p["package"]: p for p in a.packages(new)}
    bad = [p for p, r in N.items() if r.get("killed") or r["status"] != "ok"]
    old = {p["package"]: p for p in a.packages(f"preA7/{arm}")}
    keep = {p: r for p, r in N.items() if not (r.get("killed") and not old.get(p, {}).get("killed"))}
    with gzip.open(a.RES / f"{arm}.jsonl.gz", "wt") as g:
        for p in [*old, *(q for q in keep if q not in old)]:
            g.write(json.dumps(keep.get(p, old.get(p))) + "\n")
    print(arm, "repeated", len(N), "replaced", len(keep), "not loadable or killed", bad[:10])
    return set(N)


step = sys.argv[1]
if step == "merge":
    before = {key(u): u for u in a.units("main" if not (OLD / "main.jsonl.gz").exists() else "preA7/main")}
    S = replace("main", "main7")
    now = {key(u): u for u in a.units("main")}
    c = {}
    for k in before.keys() | now.keys():
        x, y = (d[k]["result"] if k in d else "no unit" for d in (before, now))
        if x != y:
            c[x, y] = c.get((x, y), 0) + 1
            if "silent content" in (x, y):
                print(x, "->", y, *k, now.get(k, before.get(k)).get("purpose"), now.get(k, before.get(k)).get("how"), str(now.get(k, before.get(k)).get("detail"))[:70].replace("\n", " "))
    print("units before", len(before), "now", len(now), "changed", c)
    (W / "confirm7.txt").write_text(",".join(sorted({p for (p, _, _), u in now.items() if p in S and u["result"] == "silent content"})))
elif step == "confirm":
    replace("confirm", "confirm7")
elif step == "cells":
    have = {(c["package"], c["functions"][0], c["optional"]) for c in map(json.loads, open(W / "cells_main.jsonl")) if c["group"] == "silent"}
    new = {key(u) for u in a.units("main") if u["result"] == "silent content"} - have
    r = subprocess.run([sys.executable, str(C.HERE / "cells.py"), "main"], capture_output=True, text=True, check=True)
    out = [x for x in r.stdout.splitlines() for c in [json.loads(x)] if c["group"] == "silent" and (c["package"], c["functions"][0], c["optional"]) in new]
    (W / "cells_main7.jsonl").write_text("".join(x + "\n" for x in out))
    print(len(new), "units", len(out), "cells")
