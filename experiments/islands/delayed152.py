"""A script whose output changes because the step runner looks up a delayed value (D152).  -> results/audit152/delayed.json"""
import json
import subprocess
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[2]
CODE = 'n <- 0\ndelayedAssign("z", { n <<- n + 1; 1 })\nf <- function(a) if (FALSE) z\nf(1)\nprint(n)\n'
out = {"script": CODE}
with tempfile.TemporaryDirectory() as d:
    Path(d, "script.R").write_text(CODE)
    Path(d).chmod(0o777)
    for k, r in (("inspected", R / "src/outassure/runner.R"), ("uninspected", Path(__file__).with_name("bare_runner.R")), ("ordinary", None)):
        cmd = "Rscript --vanilla script.R" if r is None else "Rscript --vanilla /r.R script.R /x && grep '^out' steps.txt | cut -f2"
        v = [] if r is None else ["-v", f"{r}:/r.R:ro"]
        out[k] = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{d}:/x", *v, "-w", "/x", "outassure/r:1", "sh", "-c", cmd + "; rm -f steps.txt"], capture_output=True, text=True).stdout.split("\n")[:-1]
(R / "results/audit152/delayed.json").write_text(json.dumps(out, indent=1))
print(out)
