"""Syntactic scan of the guards in all packages (static.R) in 12 containers.  -> workdir census/static/out*.tsv"""
import random
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

import census as C

S = C.W / "static"
shutil.rmtree(S, ignore_errors=True)
S.mkdir(parents=True)
P = sorted(d.name for d in (C.W / "lib").iterdir() if (d / "DESCRIPTION").exists())
random.Random(165).shuffle(P)


def part(i):
    (S / f"list{i:02d}").write_text("\n".join(P[i::12]) + "\n")
    subprocess.run(["docker", "run", "--rm", "--network", "none", "-u", C.cran.user(), "--memory", "8g", "-v", f"{C.W}/lib:/lib_r:ro", "-v", f"{S}:/o", "-v", f"{C.HERE}:/c:ro", C.cran.IMG, "Rscript", "--vanilla", "/c/static.R", "/lib_r", f"/o/list{i:02d}", f"/o/out{i:02d}.tsv"], check=True, capture_output=True)


with ThreadPoolExecutor(12) as ex:
    list(ex.map(part, [i for i in range(12) if P[i::12]]))
print("scanned", len(P))
