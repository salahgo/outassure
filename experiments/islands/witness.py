"""Which premise failed in each false certificate of the three tests?  (D149)  -> results/audit149/causes.json

For the first false step of every script the frozen analysis is repeated on the recorded run.  `read`: the changed location was in the taint, but the step was not seen to read it.  `change`: it was missing from the taint.
"""
import frozen_test1
import frozen_test2
from audit149 import G, M, OUT, X, events, inst, ix
from island_study import *  # noqa: F401,F403

mods = {"B": frozen_test1, "C": frozen_test2, "D": islands}
rows = []
for r in json.loads((OUT / "witness.json").read_text()):
    P = cran.Pkg(ix, r["package"], inst)
    st, _ = events(P, r["topic"], mods[r["sample"]])
    fin, _, _ = run(P, r["topic"], "guarded")
    absent = P.all - P.hard
    w = r["wrong"][0]
    i = w["step"] - 1
    s = st[i]
    before = [q for q in st[:i] if q.refused]
    err = w["monitored_error"] or ""
    if fin[i].reads_files and not s.reads_files:
        kind, why = "read", "the step accesses the temporary directory; the frozen version did not count this access, although writable files were tainted after step " + str(before[0].index)
        assert before
    elif "no applicable method for 'tidy'" in err or "tidy(" in err:
        reg = sorted(p for p in absent if ("tidy", "lm") in M[p]["methods"])
        assert reg and "tidy" not in s.names
        kind, why = "read", f"calls the generic tidy inside {r['package']}; its methods are registered by missing {reg}, the step does not name the generic"
    elif r["package"] == "wcde":
        assert "filter" in s.names and "filter" in M["dplyr"]["exports"] and "dplyr" not in M["tidyverse"]["attaches"]
        kind, why = "change", "filter would have been provided by dplyr, attached by the start-up code of tidyverse; it was not in the frame"
    else:
        reg = sorted(p for p in absent if ("print", "tbl") in M[p]["methods"])
        assert reg and "tbl" not in s.classes and "print" in G
        kind, why = "read", f"prints an object of class tbl, whose method is registered by missing {reg}; the class was not observed"
    rows.append({"sample": r["sample"], "package": r["package"], "topic": r["topic"], "step": i + 1, "missed": kind, "witness": why})
    print(rows[-1])
(OUT / "causes.json").write_text(json.dumps(rows, indent=1))
