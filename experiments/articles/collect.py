"""Replication material of all articles of the frame (D155).  -> results/articles/collected.jsonl

Downloads what is missing (one request at a time, at most one every four seconds), unpacks the material and lists its R files.  Resumable.
"""
import json
import re
import shutil
import sys
import tarfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "jss")]
import enrol as E  # noqa: E402

W, RES = E.workdir("articles"), E.ROOT / "results/articles"
FRAME = E.ROOT / "results/jss/frame.jsonl"


def collect(a):
    """Unpacked material in W/articles/ID/state; status and R files (paths relative to it)."""
    if not any(re.search(r"replication", f[0], re.I) for f in a["files"]):
        return {"status": "no replication material"}
    d = W / "articles" / a["id"]
    shutil.rmtree(d / "state", ignore_errors=True)
    (d / "state").mkdir(parents=True)
    for i, (lab, url) in enumerate(a["files"]):
        if lab == "Paper" or "package" in lab.lower() or "software" in lab.lower():
            continue
        g = url.rsplit("/", 1)[1]
        raw = E.W / "cases" / a["id"] / "dl" / g
        n = Path(E.fetch(f"https://www.jstatsoft.org/index.php/jss/article/download/{a['id']}/{g}", raw) or f"file{i}").name
        n = re.sub(r"^\d+-[^-]*-\d+-\d+-\d+-\d+-", "", n)
        if zipfile.is_zipfile(raw):
            with zipfile.ZipFile(raw) as z:
                z.extractall(d / "state")
        elif tarfile.is_tarfile(raw):
            with tarfile.open(raw) as z:
                z.extractall(d / "state", filter="data")
        else:
            shutil.copy(raw, d / "state" / n)
    for p in list((d / "state").rglob("*")):
        if p.name in ("__MACOSX", ".DS_Store"):
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    f = [p for p in (d / "state").rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in f)
    r = sorted(p.relative_to(d / "state").as_posix() for p in f if p.suffix.lower() == ".r" and p.stat().st_size <= 2_000_000)
    return {"status": "material over 1 GB" if size > 1 << 30 else "ok" if r else "no R file", "mb": round(size / 1e6, 1), "r_files": r}


if __name__ == "__main__":
    RES.mkdir(parents=True, exist_ok=True)
    out = RES / "collected.jsonl"
    done = {json.loads(l)["id"] for l in open(out)} if out.exists() else set()
    for a in map(json.loads, open(FRAME)):
        if a["id"] in done:
            continue
        t0 = time.time()
        try:
            r = collect(a)
        except Exception as e:  # repeated in the next run
            print("EXC", a["id"], repr(e)[:300], flush=True)
            continue
        with open(out, "a") as f:
            f.write(json.dumps({"id": a["id"], "date": a["date"], **r}) + "\n")
        print(a["id"], r["status"], r.get("mb"), len(r.get("r_files", [])), round(time.time() - t0, 1), flush=True)
    print("DONE")
