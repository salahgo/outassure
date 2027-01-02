"""Results on stable installations from the records (protocol D166 with A1).  -> results/stable/summary.json"""
import collections
import json
import os
import re
import statistics as st
from pathlib import Path

R = Path(os.environ.get("STABLE_RESULTS") or Path(__file__).resolve().parents[2] / "results/stable")


IMAGE = {"docopt", "littler"}  # in the second library of the R image, so never absent (D170)


NAME = re.compile(r"^[A-Za-z][A-Za-z0-9.]*[A-Za-z0-9]$")  # other names, such as .renv-sandbox, cannot be packages


def scripts(c):
    """Records of stable.py without questions about packages that the image holds and about names that no package can have."""
    out = []
    for v in read(f"{c}.jsonl"):
        v["open"], v["open_in_snapshot"] = ([n for n in v[k] if n not in IMAGE and NAME.match(n)] for k in ("open", "open_in_snapshot"))
        v["unknown"] = [n for n in v["unknown"] if n not in IMAGE and NAME.match(n)]
        if v["added"] and set(v["added"]) <= IMAGE:
            v.update(added=[], extra=[], outside_declared=[], size=[v["size"][0], v["size"][0], v["size"][2]])
        out.append(v)
    return out


def read(n):
    f = R / n
    return list(map(json.loads, open(f))) if f.exists() else []


def main():
    s = {}
    for c in ("cran", "articles"):
        V = scripts(c)
        if not V:
            continue
        X = {(r["unit"], r["script"], r["kind"]): r["verdict"] for r in read(f"counter_{c}.jsonl")}
        W = {(r["unit"], r["script"]): r for r in read(f"superset_{c}.jsonl") if (r["unit"], r["script"]) in {(v["unit"], v["script"]) for v in V if v["added"]}}
        k = lambda v: (v["unit"], v["script"])  # noqa: E731
        listed = [v for v in V if v["listed"]]
        stable0 = [v for v in V if not v["listed"] and not v["open"]]  # no absent name was looked up
        outside = [v for v in V if not v["listed"] and v["open"] and not v["open_in_snapshot"]]  # only names that the library of the study does not hold (D168)
        added = [v for v in V if not v["listed"] and v["added"]]
        harmed = [v for v in V if v["default"] != "ok" or v["default_differs"]]
        opened = [v for v in V if v["listed"] or v["open"]]
        inside = [v for v in added if not v["outside_declared"] and v["final"] == "ok" and v["final_differs"] is not None]
        ex = lambda v, kind: X.get((*k(v), kind), "not examined")  # noqa: E731
        q = lambda x, p: sorted(x)[min(len(x) - 1, int(p * len(x)))] if x else None  # noqa: E731
        plus = [v["size"][1] - v["size"][0] for v in added]
        full = [v["size"][2] - v["size"][0] for v in added]
        s[c] = {"scripts": len(V), "stable by default": len(stable0), "only names outside the library": [len(outside), sum(v["default"] != "ok" or bool(v["default_differs"]) for v in outside)], "stable by default, error": sum(v["default"] != "ok" for v in stable0), "stable by default, output differs": dict(collections.Counter(ex(v, "complete") for v in stable0 if v["default_differs"])),
                "stable by default, not comparable": sum(v["default"] == "ok" and v["default_differs"] is None for v in stable0), "library listed": len(listed), "open question": len(opened),
                "added": len(added), "larger than complete": sum(v["size"][1] > v["size"][2] for v in added), "as large as complete": sum(v["size"][1] == v["size"][2] for v in added), "rounds": [st.median(len(v["rounds"]) for v in added), max(len(v["rounds"]) for v in added)], "asked and installed": [st.median(len(v["added"]) for v in added), max(len(v["added"]) for v in added)],
                "packages added": [st.median(plus), q(plus, .9), max(plus)], "packages suggested": [st.median(full), q(full, .9), max(full)], "with undeclared": len([v for v in added if v["outside_declared"]]),
                "ended stable": sum(len([n for n in v["rounds"][-1]["asked"] if n in v["open_in_snapshot"] and n not in v["extra"]]) == 0 for v in added), "still asks for names outside the snapshot": sum(bool(v["unknown"]) for v in added),
                "comparable with complete": len(inside), "equal to complete": sum(v["final_differs"] == 0 for v in inside), "complete, differing": dict(collections.Counter(ex(v, "complete") for v in inside if v["final_differs"])),
                "union": len(W), "union adds nothing": sum(w["union"] == w["stable"] for w in W.values()), "union equal": sum(w["differ"] == 0 for w in W.values()), "union not comparable": sum(w["differ"] is None for w in W.values()), "union, differing": dict(collections.Counter(X.get((*n, "union"), "not examined") for n, w in W.items() if w["differ"])),
                "asked for an absent name": sum(bool(v["open"]) for v in V), "harmed, asked for an absent name": sum(bool(v["open"]) for v in harmed), "added, no name outside the library left": sum(not v["unknown"] for v in added),
                "stable by default, equal": sum(v["default"] == "ok" and v["default_differs"] == 0 for v in stable0), "default harmed": len(harmed), "default fails": sum(v["default"] != "ok" for v in harmed), "ends normally with other output": sum(v["default"] == "ok" for v in harmed), "stable and altered": len([v for v in stable0 if v["default_differs"]]), "harmed with an open question": sum(v in opened for v in harmed), "open and harmed": sum(v in harmed for v in opened), "harmed, then as complete": [sum(v["final_differs"] == 0 for v in inside if v in harmed), sum(v in harmed for v in inside)],
                "asked most": collections.Counter(p for v in added for p in v["added"]).most_common(10), "sizes": [[v["size"][1] - v["size"][0], v["size"][2] - v["size"][0]] for v in added]}
    (R / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps({c: {a: b for a, b in x.items() if a != "sizes"} for c, x in s.items()}, indent=1))


if __name__ == "__main__":
    main()
