"""Silent results by the rules of the protocol as written, before confirmation, in the half of the census that had been read when the rules were amended (D165 A1) and in the other.  -> results/census/halves.json"""
import json

import analyse as a

o = (a.RES / "raw/order.txt").read_text().split()[:-400]
second = set(o[10179:])
ran = {p["package"] for p in a.packages("main") if sum(p["examples"].get(k, 0) for k in ("ok", "error", "time limit")) > 0}
U = [u for u in a.units("main", amended=False) if u["result"] == "silent content" and u["purpose"] == "result"]
own, inh = {u["package"] for u in U if u["first_party"]}, {u["package"] for u in U if not u["first_party"]}
r = {"first": [len(own - second), len(ran - second)], "second": [len(own & second), len(ran & second)], "protocol": [len(own), len(inh)]}
U = [u for u in a.units("main") if u["result"] == "silent content" and u["purpose"] == "result"]  # by the amended rules, as A1 promised for the second half
for fp, lab in ((True, "amended own"), (False, "amended inherited")):
    g = {u["package"] for u in U if u["first_party"] == fp}
    r[lab] = [[len(g - second), len(ran - second)], [len(g & second), len(ran & second)]]
(a.RES / "halves.json").write_text(json.dumps(r))
print(r)
