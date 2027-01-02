"""What ordinary checks see (D173, M1).  -> results/census/ordinary.json"""
import collections
import json

import analyse as a
from match import changed

read = lambda f: list(map(json.loads, open(f)))  # noqa: E731
SEE = ["exit status", "message naming the package", "other new message", "printed lines", "nothing", "not comparable"]


def page(e):
    """First channel by which a run of the whole help page differs between the two libraries."""
    if any(s != 0 for s in e["status"][:3]):
        return "not comparable"
    if e["status"][3] != 0:
        return "exit status"
    if e["named"]:
        return "message naming the package"
    if e["new_messages"]:
        return "other new message"
    p = e.get("printed")
    return "not comparable" if p is None else "printed lines" if p else "nothing"


def tests():
    """(package, optional) -> mode -> what the package's own tests see"""
    out = {}
    for t in read(a.RES / "ordinary_tests.jsonl"):
        k = (t["package"], t["optional"])
        if not t["files"]:
            out[k] = {"cran": "no tests", "developer": "no tests"}
            continue
        r = {(x["mode"], x["library"]): x["files"] for x in t["runs"]}
        out[k] = {}
        for m in ("cran", "developer"):
            full, again, less = (r[m, n] for n in ("complete", "complete again", "reduced"))
            st = lambda x: {f: v["status"] != 0 for f, v in x.items()}  # noqa: E731
            sk = lambda x: {f: (v["testthat"] or [0, 0, 0, 0])[2] for f, v in x.items()}  # noqa: E731
            if any(st(less)[f] and not st(full)[f] and not st(again)[f] for f in full):
                out[k][m] = "failure"
            elif all(st(full).values()):
                out[k][m] = "fails in both"
            elif any(sk(less)[f] > max(sk(full)[f], sk(again)[f]) for f in full):
                out[k][m] = "skips more tests"
            else:
                out[k][m] = "nothing"
    return out


if __name__ == "__main__":
    U = json.loads((a.RES / "match.json").read_text())["units"]
    T = {(u["package"], u["function"], u["optional"]): u for u in U}
    E = read(a.RES / "ordinary_examples.jsonl")
    main = [k for k, u in T.items() if changed(u)]
    see = {(e["package"], f, e["optional"]): page(e) for e in E for f, _ in e["units"]}
    group = {(e["package"], f, e["optional"]): g for e in E for f, g in e["units"]}
    cnt = lambda K: {"units": len(K), **{s: sum(see.get(k) == s for k in K) for s in SEE}}  # noqa: E731
    out = {"examples": {"main": cnt(main), "main, own": cnt([k for k in main if T[k]["first_party"]]), "main, inherited": cnt([k for k in main if not T[k]["first_party"]]),
                        "strict, other notation": cnt([k for k, u in T.items() if u["strict"] and not changed(u)]), "refuted": cnt([k for k, g in group.items() if g == "refuted"]), "no difference": cnt([k for k, g in group.items() if g == "same"])}}
    tt = tests()
    P = sorted({(k[0], k[2]) for k in main})
    out["tests"] = {"pairs": len(P), "packages": len({p for p, _ in P}), **{m: dict(collections.Counter(tt[p][m] if p in tt else "missing" for p in P)) for m in ("cran", "developer")}}
    unseen = [k for k in main if see.get(k) == "nothing"]
    out["nothing in examples"] = {"units": len(unseen), "packages": len({k[0] for k in unseen})}
    ok = {"failure"}
    sil = [k for k in main if see.get(k) in ("nothing", "printed lines", "other new message") and tt.get((k[0], k[2]), {}).get("cran") not in ok]
    out["no failure and no message naming it"] = {"units": len(sil), "packages": len({k[0] for k in sil})}
    none = [k for k in main if see.get(k) == "nothing" and tt.get((k[0], k[2]), {}).get("cran") not in ok and tt.get((k[0], k[2]), {}).get("developer") not in ok]
    out["nothing anywhere"] = {"units": len(none), "packages": len({k[0] for k in none})}
    k_ = lambda fp: dict(collections.Counter(tt[k[0], k[2]]["cran"] for k in unseen if T[k]["first_party"] == fp))  # noqa: E731
    out["tests where the help page shows nothing"] = {"own": k_(True), "inherited": k_(False)}
    rm = {(x["package"], f, x["optional"]): x for x in read(a.RES / "ordinary_removed.jsonl") for f, _ in x["units"]}
    out["a line on standard error disappears"] = sorted([*k, rm[k]["removed"][0]] for k in unseen if rm[k]["removed"])
    out["like a complete run"] = sum(rm[k]["like_a_complete_run"] for k in unseen)
    out["by unit"] = [[*k, see.get(k), tt.get((k[0], k[2]))] for k in sorted(main)]
    out["seconds"] = [round(sum(e["seconds"][0] for e in E)), round(sum(e["seconds"][3] for e in E))]
    (a.RES / "ordinary.json").write_text(json.dumps(out, indent=0))
    print(json.dumps({k: v for k, v in out.items() if k != "by unit"}, indent=0))
    for x in out["by unit"]:
        print(*x[:4], x[4])
