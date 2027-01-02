"""Final verdict per unit from all layers of evidence (protocol D165 with A1 and A2).  -> results/census/final.json

confirmed     silent content difference that persists against six controls, that the library without the package shows as well (all.equal, whole or by component), and that is not announced elsewhere
elsewhere     as confirmed, but a line at loading or at an earlier expression names the package
refuted       the repetition finds no difference, or the difference does not persist
undecided     no verdict is possible (no complete run, unstable without a stable component that differs, stopped earlier, fewer than six controls, no result of the search for earlier messages)
returned      the second program saw the difference in the value that the named function returned, not only in the expression (D168); the strict count needs it
"""
import collections
import json
import re

import analyse as a

key = lambda u: (u["package"], u["function"], u["optional"])  # noqa: E731
D = a.RES / "raw"


def load(name):
    return json.loads((a.RES / name).read_text())


def content(u):
    """What kind of thing differs, from the description of the difference.  The type of the value is known only where the description says it."""
    d, p = u["detail"], u["path"]
    if u["kind"] == "number" and re.search(r"(time|timing|elapsed|date)", p, re.I):
        return "clock"
    if re.search(r"@srs|projargs|\$crs", p) or "+proj=" in d or "GEOGCRS" in d or "PROJCRS" in d:
        return "coordinates"
    if u["kind"] in ("number", "sign"):
        return "numbers" if u["kind"] == "sign" or "logical" in d or (u["rel"] or 0) > 1e-3 else "small numbers"
    if re.search(r"\b(glm|glmerMod|lmerMod|hommc|htest)\b", d):
        return "model"
    m = re.match(r"empty instead of \d+ values: +(\S+)", d)
    if re.search(r"strings", d) or "character" in d or m and not re.fullmatch(r"[-+\d.eE]+", m[1]):
        return "text"
    if u["kind"] in ("lost", "kind") and re.search(r"numeric|integer|matrix|numbers|values become|NA replaced", d) or m:
        return "numbers"
    return "other object"


def strict(x):
    """A confirmed result whose difference lies in the value that the named function returned, in both programs, and is not a measured time."""
    return x["purpose"] == "result" and x["final"] == "confirmed" and x["own_value"] and x["returned"] and x["content"] != "clock"


def main():
    DEC = json.loads((D / "declared.json").read_text())
    A = {key(u): u for u in load("validation_absent.json")["units"]}
    N = {key(u): u for u in a.units("confirm")}
    part, returned = collections.defaultdict(list), set()
    cell = {c["cell"]: c for c in map(json.loads, open(D / "cells.jsonl"))}
    for line in open(D / "judged2.tsv", errors="replace", newline="\n"):
        k, i, n, paths, of = (line.rstrip("\n").split("\t") + [""] * 5)[:5]
        c = cell[k]
        part[c["package"], c["functions"][0], c["optional"]].append((int(n), paths))
        if c["functions"][0] in of.split("|"):
            returned.add((c["package"], c["functions"][0], c["optional"]))
    for line in open(D / "judged.tsv", errors="replace", newline="\n"):
        k, i, level, v = (line.rstrip("\n").split("\t") + [""] * 4)[:4]
        if v == "content" and k in cell and level == cell[k]["functions"][0]:
            returned.add((cell[k]["package"], level, cell[k]["optional"]))
    E = collections.defaultdict(list)
    for x in load("validation_elsewhere.json"):
        E[key(x)].append(x)
    unknown = {k for k, v in E.items() if any(x["lines"] is None for x in v) and not any(x["lines"] for x in v)}
    out = []
    for u in a.units("main"):
        r = {k: u.get(k) for k in ("package", "function", "optional", "asker", "first_party", "purpose", "kind", "class", "rel", "path", "detail", "topic", "i", "guard", "how", "code", "place")}
        if u["result"] != "silent content":
            continue
        n, v, p = N.get(key(u)), A.get(key(u), {}).get("verdict", "undecided: no cell"), part.get(key(u), [])
        persists = n is not None and n["result"] == "silent content"
        if n is not None and persists:  # the description that holds against six controls
            r.update({k: n.get(k) for k in ("purpose", "kind", "class", "rel", "path", "detail", "topic", "i", "code", "place")})
        if v.startswith("undecided: unstable"):
            v = "content" if any(k for k, _ in p) else v
            r["by_component"] = [q for k, q in p if k][:1]
        els = [x["text"] for x in E.get(key(u), []) if x["lines"]]
        r["repetition"], r["persists"], r["elsewhere"] = v, persists, els[:1]
        r["final"] = "refuted" if n is not None and not persists and n["result"] != "not tested" or v in ("same", "dress", "printed only", "error") else "undecided" if n is None or n["result"] == "not tested" or v.startswith("undecided") or key(u) in unknown else "announced elsewhere" if els or v == "content (announced)" else "confirmed"
        r["returned"] = key(u) in returned
        r["own_value"], r["content"], r["declared"] = r["place"] == u["function"], content(r), u["optional"] in DEC.get(u["package"], ())
        out.append(r)
    (a.RES / "final.json").write_text("[\n" + ",\n".join(json.dumps(x) for x in out) + "\n]\n")
    ran = {p["package"] for p in a.packages("main") if sum(p["examples"].get(k, 0) for k in ("ok", "error", "time limit")) > 0}
    for fp in (True, False):
        t = [x for x in out if x["first_party"] == fp]
        print("first party" if fp else "inherited", collections.Counter((x["purpose"], x["final"]) for x in t))
        c = [x for x in t if x["purpose"] == "result" and x["final"] == "confirmed"]
        pk = {x["package"] for x in c}
        st = [x for x in c if strict(x)]
        print("  strict:", len(st), "units", len({(x['package'], x['function']) for x in st}), "functions", len({x["package"] for x in st}), "packages", a.interval(len({x["package"] for x in st}), len(ran)), collections.Counter(x["content"] for x in st), "declared", sum(x["declared"] for x in st))
        print("  packages by content", {k: len({x["package"] for x in st if x["content"] == k}) for k in {x["content"] for x in st}}, "without sp/sf", len({x["package"] for x in st if (x["asker"], x["optional"]) != ("sp", "sf")}), "all contents", collections.Counter(x["content"] for x in c))
        print("  confirmed results:", len(c), "units", len({(x['package'], x['function']) for x in c}), "functions", len(pk), "packages", a.interval(len(pk), len(ran)), collections.Counter(x["kind"] for x in c))


if __name__ == "__main__":
    main()
