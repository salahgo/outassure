"""How many confirmed silent results remain for somebody who already has the most required packages?  Retrospective, not in the protocol (D165 A9).

usage: popular.py rank       needs the workdir (meta/hard.json) -> results/census/raw/popular.json: the 1,000 packages that most others require, directly or not
       popular.py            -> results/census/popular.json: strict units and packages whose optional package is not among the first N and what they require"""
import collections
import json
import sys

import analyse as a
from final import strict

F = a.RES / "raw/popular.json"
if sys.argv[1:] == ["rank"]:
    import absent as B
    n = collections.Counter({o: len(B.gone(o)) - 1 for o in B.H})
    (a.RES / "raw/reverse.json").write_text(json.dumps({p: k for p, k in sorted(n.items())}))  # how many packages require it, directly or not
    F.write_text(json.dumps([[p, k, sorted(q for q in B.H if p in B.gone(q) and q != p)] for p, k in sorted(n.items(), key=lambda x: (-x[1], x[0]))[:1000]]))
R = json.loads(F.read_text())
U = [x for x in json.loads((a.RES / "final.json").read_text()) if strict(x)]
out = {}
for n in (0, 100, 200, 500, 1000):
    have = {p for p, _, _ in R[:n]} | {q for _, _, req in R[:n] for q in req}
    v = {}
    for name, sel in (("own", [x for x in U if x["first_party"]]), ("inherited", [x for x in U if not x["first_party"]]), ("both", U)):
        left = [x for x in sel if x["optional"] not in have]
        v[name] = [len(left), len({x["package"] for x in left})]
    out[n] = v
(a.RES / "popular.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out), "sf at rank", next((i + 1 for i, r in enumerate(R) if r[0] == "sf"), None))
