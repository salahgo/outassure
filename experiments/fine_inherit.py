"""TK11 (D141): inheritance at function level on the continuation pairs of the first corpus.

Decisions come from the archived runtime traces (function, configuration key, file, distribution) of the handover version; ground truth is
the complete container execution of both versions, the same as for file-level inheritance.  usage: fine_inherit.py
"""
import collections
import json
import sys

from kit import CASES, RES, ROOT, Case, differing

sys.path.insert(0, str(ROOT / "experiments/runners"))
from analyse import runs, unstable  # noqa: E402
from outassure.impact import DigestCache, analyse, probe_env, task_footprints  # noqa: E402
from outassure.runner import RunStore  # noqa: E402

STORE = RunStore(ROOT / "results/store")


def main():
    out = {}
    for c in CASES:
        p = RES / "continue" / f"{c}.jsonl"
        if not p.exists():
            continue
        rows = [r for r in map(json.loads, open(p)) if r["mode"] == "shadow" and r["full_status"] == "ok"]
        if not rows:
            continue
        C, U = Case(c), unstable(c)
        F = {(r["sid"], r["task"]): r for r in runs(c).values() if r["mode"] == "full" and r["rep"] == 0 and "alt" not in r["image"]}
        env = probe_env(C.python) if C.python else {}
        dig, st, fp = DigestCache(RES.parent / "work/takeover_env/_fine.sqlite"), {}, {}
        S = lambda s: st.setdefault(s, C.state(s))  # noqa: E731
        by = collections.defaultdict(list)
        for r in rows:
            by[r["handover"], r["version"]].append(r["task"])
        n, wrong, saved, total = collections.Counter(), [], 0.0, 0.0
        for (h, k), ts in by.items():
            a, b = S(h), S(k)
            a.python = b.python = C.python
            if h not in fp:
                fp[h] = task_footprints(STORE, a.name, a.spec)
            sel = {}
            for m in ("fine", "file_dyn"):
                sel[m] = set(analyse(m, a, fp[h], env, b, env, dig).selected)
            for t in ts:
                w = F[k, t]["wall_s"]
                total += w
                n["tasks"] += 1
                old = F.get((h, t))
                if old is None or old["status"] != "ok":
                    n["new"] += 1
                    continue
                for m in ("fine", "file_dyn"):
                    if t not in sel[m]:
                        n[m] += 1
                        if m == "fine":
                            saved += w
                        d = differing(old["outputs"], F[k, t]["outputs"]) - U[t]
                        if d:
                            wrong.append([m, c, h, k, t, sorted(d)[:4]])
        out[c] = {**n, "saved_s": saved, "total_s": total, "wrong": wrong}
        print(c, dict(n), round(saved / total, 3), "wrong", len(wrong), wrong[:1], flush=True)
    (RES / "fine_inherit.json").write_text(json.dumps(out, indent=1))


main()
