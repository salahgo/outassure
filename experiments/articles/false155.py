"""The false certificates of the fourth test (D155), explained by the parts of the output that differ, and all steps that call sessionInfo().  -> results/articles/false.json

usage: false155.py      Needs the recorded step runs of study155.py (not part of the archive); steps.jsonl tells which steps are concerned.
`session`: no difference is left after the lists of loaded packages printed by sessionInfo() have been removed from the output of all runs of the step.
`calls`: steps that mention sessionInfo, whether a read was refused before, whether the output differs, and which rules certify the step.
`checked`: per script, printed lines of the reference in certified steps, those of them on which the eight reference executions disagree, and the lines in certified steps in which all lines are stable and equal (criterion of D152), also before the first refusal.
"""
import json

import kinds155 as K
import study155 as T


def main():
    ix, inst, A = T.articles()
    art, res, calls, checked = {a["id"]: a for a in A}, [], [], []
    fl = {(r["article"], r["script"]): r["certified"] for r in map(json.loads, open(T.RES / "flowr.jsonl"))}
    for r in map(json.loads, open(T.RES / "steps.jsonl")):
        for i, x in enumerate(T.step_run(T.Art(ix, art[r["article"]], inst), r["script"], "guarded")[0], 1):
            if "sessionInfo" in x.names:
                calls.append({"article": r["article"], "script": r["script"], "step": i, "steps": len(r["certified"]), "after_refusal": bool(r["refused_steps"]) and i > min(r["refused_steps"]), "differs": i in r["differs"],
                              "frozen": r["certified"][i - 1] == "1", "strict": r["strict"][i - 1] == "1", "flowr": fl[r["article"], r["script"]][i - 1] == "1"})
        C = [T.step_run(T.Art(ix, art[r["article"]], inst), r["script"], "complete", k)[0] for k in range(T.S.REPS + T.S.MORE)]
        first, x = min(r["refused_steps"], default=len(C[0]) + 1), {"certified": 0, "unstable": 0, "checked": 0, "checked_before": 0}
        for i, c in enumerate(r["certified"], 1):
            if c == "1":
                L = [s[i - 1].out for s in C]
                n = len(L[0])
                u = n if len({len(y) for y in L}) > 1 else sum(len({y[j] for y in L}) > 1 for j in range(n))
                x["certified"] += n
                x["unstable"] += u
                if not u and i not in r["differs"]:
                    x["checked"] += n
                    x["checked_before"] += n * (i < first)
        checked.append({"article": r["article"], "script": r["script"], "lines": len([y for s in C[0] for y in s.out]), **x})
        for q in r.get("false_steps") or []:
            P, i = T.Art(ix, art[r["article"]], inst), q["step"] - 1
            g = T.step_run(P, r["script"], "guarded")[0][i]
            ref = [T.step_run(P, r["script"], "complete", k)[0][i] for k in range(T.S.REPS + T.S.MORE)]
            d = K.differ([x.out for x in ref], g.out)
            assert d or bool(g.error) != bool(ref[0].error)
            res.append({"article": r["article"], "script": r["script"], "step": q["step"], "steps": len(r["certified"]), "names": sorted(g.names)[:12], "lines": [len(ref[0].out), len(g.out)], "errors": [bool(ref[0].error), bool(g.error)],
                        "session": K.differ([K.session(x.out) for x in ref], K.session(g.out)) == [], "differ": (d or [])[:5]})
            print({k: v for k, v in res[-1].items() if k != "differ"})
    (T.RES / "false.json").write_text(json.dumps({"false": res, "calls": calls, "checked": checked}, indent=1))
    print(len(calls), "steps call sessionInfo;", {k: sum(c[k] for c in calls if c["after_refusal"]) for k in ("after_refusal", "differs", "frozen", "strict", "flowr")}, "of those after a refusal")


if __name__ == "__main__":
    main()
