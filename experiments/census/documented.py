"""Does the help page of a function with a confirmed silent difference of a result name the optional package?  Needs the library of the census.  -> results/census/documented.json"""
import json
import subprocess

import analyse as a
import census as C
from final import strict

F = [x for x in json.loads((a.RES / "final.json").read_text()) if strict(x)]
t = "".join("\t".join(x["function"].split("::")) + f"\t{x['optional']}\n" for x in F)
r = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "-u", C.cran.user(), "-e", "HOME=/tmp", "-v", f"{C.W}/lib:/tk/all:ro", "-v", f"{C.HERE}:/c:ro", C.cran.IMG, "Rscript", "--vanilla", "/c/documented.R", "/tk/all"], input=t, capture_output=True, text=True, check=True)
P = {tuple(v[:3]): v[3] for v in (x.split("\t") for x in r.stdout.splitlines())}
out = [{"package": x["package"], "function": x["function"], "optional": x["optional"], "first_party": x["first_party"], "page": P[*x["function"].split("::"), x["optional"]]} for x in F]
(a.RES / "documented.json").write_text(json.dumps(out))
print(len(out), {k: sum(d["first_party"] and d["page"] == k for d in out) for k in ("named", "not named", "no page")})
