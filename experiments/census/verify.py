"""Recompute everything about the census and the stable installations from the records and compare with the stored files.  usage: verify.py     exit status 0 iff all agree.  Needs no container."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parents[1]
R, M = ROOT / "results/census", ROOT / "paper"
STEPS = [("analyse.py", "units", "main"), ("analyse.py", "summary", "main"), *(("validate.py", x) for x in ("planted", "confirm", "absent", "repeat", "static")), ("final.py",), ("halves.py",), ("popular.py",), ("secondary.py",), ("match.py",), ("crossed.py", "judge"), ("review.py",), ("variants.py",), ("ordinary_summary.py",), ("batch_summary.py",), ("stable_summary.py",), ("macros.py",), ("figures.py",)]
FILES = [ROOT / "results/stable/batch.json"] + [R / f for f in ("units_main.json", "summary_main.json", "final.json", "halves.json", "popular.json", "secondary.json", "match.json", "crossed.json", "review.json", "variants.json", "ordinary.json", *(f"validation_{x}.json" for x in ("planted", "confirm", "absent", "repeat", "static")))] + [ROOT / "results/stable/summary.json"] + sorted(M.glob("*numbers.tex")) + sorted(M.glob("tab_*.tex")) + sorted((M / "figures").glob("*.*"))

bad = []
with tempfile.TemporaryDirectory() as td:
    keep = {f: shutil.copy(f, Path(td) / f"{i}") for i, f in enumerate(FILES)}
    try:
        for s in STEPS:
            p = subprocess.run([sys.executable, str(H / s[0]), *s[1:]], cwd=H, capture_output=True, text=True)
            if p.returncode:
                sys.exit(f"FAILED {s}\n{p.stderr[-1500:]}")
        bad = [str(f.relative_to(ROOT)) for f, k in keep.items() if f.read_bytes() != Path(k).read_bytes()]
    finally:
        for f, k in keep.items():
            shutil.copy(k, f)
print(len(FILES), "files recomputed;", "all identical" if not bad else "DIFFERENT: " + ", ".join(bad))
sys.exit(bool(bad))
