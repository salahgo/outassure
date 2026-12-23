"""TK8: monitoring overhead, paired and interleaved, on the cheap cases (reference version)."""
import json
import statistics as S

from kit import RES, Case

REP = 5
rows = []
for c, ts in {"vader": ["movies"], "louvain": ["karate", "gen_mu04"], "qian": ["fig6_nmda"], "causality": ["fig_ul_gaussian"],
              "omeragic": ["t12"], "peters": ["adult"], "camara": ["analysis", "iaa"], "evalsub": ["sys_nmt"],
              "verma": ["synth"]}.items():
    C = Case(c)
    for t in ts:
        for i in range(REP):
            for tr in (True, False) if i % 2 else (False, True):
                r = C.run_task("ref", t, 0, C.state_tree("ref", None, "full"), C.env_root, C.data_mounts("ref"), {},
                               C.work / "overhead" / t, trace=tr)
                rows.append({"case": c, "task": t, "rep": i, "traced": tr, "wall_s": r["wall_s"], "status": r["status"]})
med = {}
for r in rows:
    med.setdefault((r["case"], r["task"], r["traced"]), []).append(r["wall_s"])
q = {f"{c}/{t}": (S.median(med[c, t, False]), S.median(med[c, t, True])) for c, t, x in med if x}
rat = {k: b / a for k, (a, b) in q.items()}
add = [b - a for a, b in q.values()]
json.dump({"rows": rows, "ratio": rat, "macros": {
    "ovTasks": len(rat), "ovRep": REP, "ovMedian": f"{S.median(rat.values()):.2f}", "ovMax": f"{max(rat.values()):.2f}",
    "ovMin": f"{min(rat.values()):.2f}", "ovAdd": f"{S.median(add):.1f}", "ovAddMax": f"{max(add):.1f}"}},
    open(RES / "overhead.json", "w"), indent=1)
print(rat)
